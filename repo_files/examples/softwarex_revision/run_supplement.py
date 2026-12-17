"""Re-run the original paths and evaluate reviewer requests with common shocks."""
from __future__ import annotations

import argparse
from collections import defaultdict
from concurrent.futures import ProcessPoolExecutor
from copy import deepcopy
import csv
import hashlib
import json
from pathlib import Path
from statistics import mean

import numpy as np

from blockchain_switch import scenario_configs
from custom_network import EDGES, mapped_network, stressed_config
from scfsim import ChannelConfig, Simulation, ScenarioConfig

CHANNELS = ("counterparty", "supply", "demand", "credit_crunch")
THRESHOLDS = (0.20, 0.25, 0.30)
BASE_SEED = 42
N_BOOT = 10000


def stream(seed, channel):
    return np.random.default_rng(np.random.SeedSequence([seed, channel]))


def specs():
    """Each row describes one scenario. Starting states and noise use the same path ID."""
    cases = {}
    for delay in (0, 1):
        root = f"gap{1 - delay}"
        trad, bundle = scenario_configs(delay)
        cases[f"{root}_traditional"] = (trad, "generated", 1.0)
        cases[f"{root}_bundle"] = (bundle, "generated", 1.0)
        for depth in (2, 3):
            cfg = deepcopy(trad)
            cfg.scenario.visibility_depth = depth
            cases[f"{root}_depth{depth}"] = (cfg, "generated", 1.0)
        for kind, origin in (("traditional", trad), ("bundle", bundle)):
            purchase = deepcopy(origin)
            purchase.bank.instrument = "receivables_purchase"
            cases[f"{root}_{kind}_purchase"] = (purchase, "generated", 1.0)
            for label in ("tier3", "time5", "half_opening", "unseeded", "half_opening_unseeded"):
                cfg = deepcopy(origin)
                if label == "tier3":
                    cfg.shock.seed_tier = 3
                if label == "time5":
                    cfg.shock.seed_time = 5
                if label.endswith("unseeded"):
                    cfg.shock.seed_defaults = 0
                cases[f"{root}_{kind}_{label}"] = (
                    cfg, "generated", 0.5 if label.startswith("half_opening") else 1.0,
                )

    trad, bundle = scenario_configs(0)
    for label, active in [
        ("no_channels", ()),
        *[(f"only_{c}", (c,)) for c in CHANNELS],
        *[(f"without_{c}", tuple(k for k in CHANNELS if k != c)) for c in CHANNELS],
        ("supply_and_counterparty", ("supply", "counterparty")),
    ]:
        cfg = deepcopy(trad)
        cfg.channels = ChannelConfig(**{c: c in active for c in CHANNELS})
        cases[label] = (cfg, "generated", 1.0)

    for label, origin in (("pricing_traditional", trad), ("pricing_bundle", bundle)):
        cfg = deepcopy(origin)
        cfg.bank.pricing_slope = 0.4
        cases[label] = (cfg, "generated", 1.0)
    for label, blockchain in (("import_traditional", False), ("import_bundle", True)):
        cfg = stressed_config()
        cfg.scenario = ScenarioConfig(blockchain=blockchain)
        cases[label] = (cfg, "mapped", 1.0)
    return cases


def network_key(sim):
    nodes = [(name, data["kind"], data["tier"], data.get("bank"))
             for name, data in sorted(sim.g.nodes(data=True))]
    edges = [(seller, buyer, data["share"])
             for seller, buyer, data in sorted(sim.g.edges(data=True))]
    return hashlib.sha256(json.dumps([nodes, edges]).encode()).hexdigest()


class LegacyAudit(Simulation):
    """Record each original draw at the entity and period that actually used it."""
    def __init__(self, cfg):
        super().__init__(cfg)
        self.demand = {}
        self.liquidity = {}

    def _draw_demand(self, t, sigma):
        value = super()._draw_demand(t, sigma)
        self.demand[t] = value
        return value

    def _draw_liquidity(self, t, name):
        value = super()._draw_liquidity(t, name)
        self.liquidity[t, name] = value
        return value


class MatchedSimulation(Simulation):
    """Observe settlement, lending and transmission while holding shocks fixed."""
    def __init__(self, cfg, network=None, opening_scale=1.0, trace=False):
        super().__init__(cfg, network=network)
        firms = sorted(set(self.firms) - {self.core})
        self.firm_index = {name: i for i, name in enumerate(firms)}
        demand = stream(cfg.seed, 1).standard_normal(cfg.n_periods)
        self.demand = demand * cfg.shock.demand_sigma
        self.liquidity = stream(cfg.seed, 2).random((cfg.n_periods, len(firms)))
        self.shock_digest = hashlib.sha256(
            json.dumps(firms).encode() + self.demand.astype("<f8").tobytes()
            + self.liquidity.astype("<f8").tobytes()
        ).hexdigest()
        self.candidate_names = tuple(cfg.shock.seed_firms)
        if not self.candidate_names and cfg.shock.seed_defaults:
            tier = cfg.shock.seed_tier
            eligible = [name for name in firms if self.firms[name].tier == tier]
            ranks = stream(cfg.seed, 10 + tier).permutation(len(eligible))
            selected = ranks[:cfg.shock.seed_defaults]
            self.candidate_names = tuple(eligible[i] for i in selected)
            cfg.shock.seed_firms = self.candidate_names
        for name in firms:
            state = self.firms[name]
            for due in state.receivables_due:
                state.receivables_due[due] *= opening_scale

        self.supplier_retained_due = 0.0
        self.supplier_buyer_default_shortfall = 0.0
        self.defaulted_seller_due_discarded = 0.0
        self.bank_sold_due = 0.0
        self.bank_purchased_face_shortfall = 0.0
        self.financing_requests = 0
        self.underfunded_requests = 0
        self.cash_shortfall_before_financing = 0.0
        self.principal_weighted_coupon = 0.0
        self.trace = trace
        self.trace_rows = []

    def _draw_demand(self, t, sigma):
        return float(self.demand[t])

    def _draw_liquidity(self, t, name):
        return float(self.liquidity[t, self.firm_index[name]])

    def _settle(self, t):
        for name, firm in self.firms.items():
            due = firm.receivables_due.get(t, 0.0)
            if name == self.core or not due:
                continue
            if firm.defaulted:
                self.defaulted_seller_due_discarded += due
                continue
            self.supplier_retained_due += due
            self.supplier_buyer_default_shortfall += due * (1.0 - self._collection_rate(firm, t))
        for bank in self.banks.values():
            for seller, tranches in bank.purchased.items():
                face = tranches.get(t, 0.0)
                if face:
                    self.bank_sold_due += face
                    self.bank_purchased_face_shortfall += face * (
                        1.0 - self._collection_rate(self.firms[seller], t)
                    )
        super()._settle(t)

    def _request_financing(self, firm):
        need = -firm.cash
        bank = self.banks[firm.bank]
        bc = self.cfg.bank
        coupon = (bank.loan_rate(bc.interest_rate, bc.pricing_slope)
                  if self.cfg.channels.credit_crunch else bc.interest_rate)
        old_financing = firm.cum_financing
        super()._request_financing(firm)
        drawn = firm.cum_financing - old_financing
        self.financing_requests += 1
        self.underfunded_requests += drawn + 1e-10 < need
        self.cash_shortfall_before_financing += need
        if bc.instrument == "loan_against_receivables":
            self.principal_weighted_coupon += coupon * drawn

    def _produce_and_finance(self, t, orders):
        if not self.trace:
            return super()._produce_and_finance(t, orders)
        opening = {n: (f.cash, f.supply_capacity, f.defaulted) for n, f in self.firms.items()}
        financing = {n: f.cum_financing for n, f in self.firms.items()}
        super()._produce_and_finance(t, orders)
        for name in self.firm_index:
            firm = self.firms[name]
            cash, capacity, was_defaulted = opening[name]
            self.trace_rows.append({
                "period": t, "firm": name, "tier": firm.tier,
                "cash_after_settlement": cash, "supply_capacity_at_order": capacity,
                "order_book": self._books[name], "delivered": orders[name],
                "cash_at_end_of_production": firm.cash,
                "financing_drawn": firm.cum_financing - financing[name],
                "defaulted_at_open": int(was_defaulted),
                "endogenous_default_in_production": int(firm.defaulted and not was_defaulted),
            })


def observed_row(label, sim, result, mode):
    summary = result.summary
    row = {
        "mode": mode, "scenario": label, "path_id": result.config.seed,
        "network_sha256": network_key(sim),
        "shock_sha256": getattr(sim, "shock_digest", ""),
        "n_firms": summary["n_firms"],
        "default_count": len(result.defaulted_firms),
        "final_default_share": summary["final_default_share"],
        "legacy_table_cascade": summary["cascade_size"],
        "nonforced_default_count": len(result.defaulted_firms - result.seeded_firms),
        "forced_count": len(result.seeded_firms),
        "forced_names": "|".join(sorted(result.seeded_firms)),
        "nominated_names": "|".join(sorted(getattr(sim, "candidate_names", ()))),
        "defaulted_names": "|".join(sorted(result.defaulted_firms)),
        "default_share_t10": result.default_share[10],
        "default_share_t36": result.default_share[36],
        "bank_net_writeoff": summary["total_bank_losses"],
        "credit_disbursed": summary["total_credit_extended"],
        "banks_failed": summary["banks_failed"],
        "tier1_default_share": summary["default_share_by_tier"].get(1, ""),
        "tier2_default_share": summary["default_share_by_tier"].get(2, ""),
        "tier3_default_share": summary["default_share_by_tier"].get(3, ""),
    }
    for key in ("supplier_retained_due", "supplier_buyer_default_shortfall",
                "defaulted_seller_due_discarded", "bank_sold_due",
                "bank_purchased_face_shortfall", "financing_requests",
                "underfunded_requests", "cash_shortfall_before_financing",
                "principal_weighted_coupon"):
        row[key] = getattr(sim, key, "")
    return row


def configured_sim(origin, seed, network, scale, trace=False):
    cfg = deepcopy(origin)
    cfg.seed = cfg.network.seed = seed
    graph = mapped_network() if network == "mapped" else None
    return MatchedSimulation(cfg, network=graph, opening_scale=scale, trace=trace)


def path(seed):
    rows, audit = [], []
    for label, (origin, network, scale) in specs().items():
        sim = configured_sim(origin, seed, network, scale)
        rows.append(observed_row(label, sim, sim.run(), "matched"))
    for delay in (0, 1):
        outcomes = []
        for label, origin in zip(("traditional", "bundle"), scenario_configs(delay)):
            origin.seed = origin.network.seed = seed
            sim = LegacyAudit(origin)
            result = sim.run()
            row = observed_row(f"gap{1-delay}_{label}", sim, result, "original")
            outcomes.append((sim, row))
            rows.append(row)
        (a, ar), (b, br) = outcomes
        shared = a.liquidity.keys() & b.liquidity.keys()
        audit.append({
            "path_id": seed, "payables_delay": delay,
            "same_topology": ar["network_sha256"] == br["network_sha256"],
            "same_forced_set": ar["forced_names"] == br["forced_names"],
            "different_demand_periods": sum(a.demand[t] != b.demand[t] for t in a.demand),
            "same_firm_periods_observed": len(shared),
            "different_liquidity_draws": sum(a.liquidity[k] != b.liquidity[k] for k in shared),
            "different_liquidity_events": sum(
                (a.liquidity[k] < a.cfg.shock.liquidity_shock_prob)
                != (b.liquidity[k] < b.cfg.shock.liquidity_shock_prob)
                for k in shared
            ),
        })
    return rows, audit


def write_csv(path, rows):
    if not rows:
        raise ValueError(f"No results for {path}")
    with path.open("w", encoding="utf-8", newline="") as file:
        writer = csv.DictWriter(file, fieldnames=list(rows[0]))
        writer.writeheader()
        writer.writerows(rows)


def grouped_runs(rows):
    groups = defaultdict(list)
    for row in rows:
        groups[row["mode"], row["scenario"]].append(row)
    for group in groups.values():
        group.sort(key=lambda row: row["path_id"])
    return groups


def series(group, field):
    return np.array([row[field] for row in group], dtype=float)


def ratio_of_sums(group, numerator, denominator):
    bottom = sum(row[denominator] for row in group)
    return sum(row[numerator] for row in group) / bottom if bottom else None


def summaries(groups):
    result = []
    for (mode, name), group in groups.items():
        defaults = series(group, "final_default_share")
        row = {
            "mode": mode, "scenario": name, "n": len(group),
            "mean_final_default_share": defaults.mean(),
            "mean_legacy_table_cascade": series(group, "legacy_table_cascade").mean(),
            "mean_nonforced_defaults": series(group, "nonforced_default_count").mean(),
            "mean_forced_count": series(group, "forced_count").mean(),
            "share_with_all_nominated_forced": mean(
                r["forced_names"] == r["nominated_names"] for r in group
            ) if mode == "matched" else "",
            "event_gt_020": (defaults > 0.20).mean(),
            "event_gt_025": (defaults > 0.25).mean(),
            "event_gt_030": (defaults > 0.30).mean(),
            "mean_credit_disbursed": series(group, "credit_disbursed").mean(),
            "mean_bank_net_writeoff": series(group, "bank_net_writeoff").mean(),
            "pooled_net_writeoff_per_disbursed": ratio_of_sums(group, "bank_net_writeoff", "credit_disbursed"),
            "mean_supplier_buyer_default_shortfall": "",
            "mean_bank_purchased_face_shortfall": "",
            "pooled_underfunded_request_fraction": "",
            "draw_weighted_loan_coupon": "",
            "tier1_mean_default_share": series(group, "tier1_default_share").mean(),
            "tier2_mean_default_share": series(group, "tier2_default_share").mean(),
            "tier3_mean_default_share": series(group, "tier3_default_share").mean(),
        }
        if mode == "matched":
            row.update(
                mean_supplier_buyer_default_shortfall=series(group, "supplier_buyer_default_shortfall").mean(),
                mean_bank_purchased_face_shortfall=series(group, "bank_purchased_face_shortfall").mean(),
                pooled_underfunded_request_fraction=ratio_of_sums(group, "underfunded_requests", "financing_requests"),
                draw_weighted_loan_coupon=(
                    ratio_of_sums(group, "principal_weighted_coupon", "credit_disbursed")
                    if not name.endswith("_purchase") else ""
                ),
            )
        result.append(row)
    return result


def difference_row(label, field, values, indices, threshold=None, a_only="", b_only=""):
    boot = values[indices].mean(axis=1)
    lo, hi = np.quantile(boot, (0.025, 0.975))
    return dict(contrast=label, metric=field, threshold=threshold, n=len(values),
                estimate=values.mean(), ci95_low=lo, ci95_high=hi,
                first_only_events=a_only, second_only_events=b_only)


def contrasts(groups):
    n = len(groups["matched", "gap1_traditional"])
    indices = stream(19073, 0).integers(n, size=(N_BOOT, n))
    result = []

    def compare(label, first, second, metric):
        a = groups["matched", first]
        b = groups["matched", second]
        assert all((x["path_id"], x["network_sha256"], x["shock_sha256"])
                   == (y["path_id"], y["network_sha256"], y["shock_sha256"])
                   for x, y in zip(a, b, strict=True)), label
        x, y = series(a, metric), series(b, metric)
        result.append(difference_row(label, metric, x - y, indices))
        if metric == "final_default_share":
            for threshold in THRESHOLDS:
                p, q = x > threshold, y > threshold
                result.append(difference_row(
                    label, "systemic_event", p.astype(int) - q.astype(int), indices,
                    threshold, int((p & ~q).sum()), int((q & ~p).sum()),
                ))

    for gap in (0, 1):
        root = f"gap{gap}"
        trad, bundle = f"{root}_traditional", f"{root}_bundle"
        for label, a, b in [
            ("bundle_reduction", trad, bundle),
            ("depth2_reduction", trad, f"{root}_depth2"),
            ("depth3_reduction", trad, f"{root}_depth3"),
            ("verification_bundle_given_depth3_reduction", f"{root}_depth3", bundle),
            *[(f"{tag}_bundle_reduction", f"{trad}_{tag}", f"{bundle}_{tag}")
              for tag in ("tier3", "time5", "half_opening", "unseeded", "half_opening_unseeded", "purchase")],
        ]:
            compare(f"{root}_{label}", a, b, "final_default_share")
        compare(f"{root}_base_at_aligned_postshock_window", trad, bundle, "default_share_t36")
        for label in (trad, bundle):
            compare(f"{label}_net_seed_effect", label, f"{label}_unseeded", "default_count")
            compare(f"{label}_opening_pipeline_effect_unseeded", f"{label}_half_opening_unseeded",
                    f"{label}_unseeded", "final_default_share")
    full = "gap1_traditional"
    z = "no_channels"
    for c in CHANNELS:
        compare(f"{c}_first_order", f"only_{c}", z, "nonforced_default_count")
        compare(f"{c}_marginal", full, f"without_{c}", "nonforced_default_count")
    compare("all_channels_effect", full, z, "nonforced_default_count")
    compare("supply_with_counterparty", "supply_and_counterparty", "only_counterparty",
            "nonforced_default_count")
    count = lambda case: series(groups["matched", case], "nonforced_default_count")
    interaction = (count(full) - count(z)) - sum(
        count(f"only_{c}") - count(z) for c in CHANNELS
    )
    result.append(difference_row("net_channel_interaction", "nonforced_default_count",
                                 interaction, indices))
    for case in ("traditional", "bundle"):
        compare(f"pricing_increment_{case}", f"pricing_{case}", f"gap1_{case}",
                "final_default_share")
    compare("import_bundle_reduction", "import_traditional", "import_bundle", "final_default_share")
    return result


def representative_trace(groups):
    """Use the smallest path ID with a positive full-versus-no-supply contrast."""
    rows = []
    first, second = "gap1_traditional", "without_supply"
    for a, b in zip(groups["matched", first], groups["matched", second], strict=True):
        if a["default_count"] > b["default_count"]:
            for label in (first, second, "only_supply", "no_channels"):
                origin, network, scale = specs()[label]
                sim = configured_sim(origin, a["path_id"], network, scale, trace=True)
                result = sim.run()
                for row in sim.trace_rows:
                    rows.append({
                        "path_id": a["path_id"], "scenario": label,
                        "scheduled_seed": int(row["firm"] in result.seeded_firms),
                        "default_time_final": sim.firms[row["firm"]].default_time, **row,
                    })
            break
    return rows


def write_configs(out):
    directory = out / "configs"
    directory.mkdir(exist_ok=True)
    for label, (cfg, network, scale) in specs().items():
        data = dict(network_source=network, opening_receivables_fraction=scale,
                    simulation_config=json.loads(cfg.to_json()))
        (directory / f"{label}.json").write_text(json.dumps(data, indent=2) + "\n", encoding="utf-8")
    write_csv(out / "imported_edges.csv",
              [dict(supplier=a, buyer=b, buyer_input_share=w) for a, b, w in EDGES])
    write_csv(out / "imported_nodes.csv", [
        dict(name=name, kind=data["kind"], tier=data["tier"], house_bank=data.get("bank"))
        for name, data in mapped_network().nodes(data=True)
    ])


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--runs", type=int, default=200)
    parser.add_argument("--jobs", type=int, default=1)
    parser.add_argument("--out", type=Path, required=True)
    args = parser.parse_args()
    args.out.mkdir(parents=True, exist_ok=True)
    rows, audits = [], []
    seeds = range(BASE_SEED, BASE_SEED + args.runs)
    with ProcessPoolExecutor(max_workers=args.jobs) as pool:
        for i, (path_rows, path_audit) in enumerate(pool.map(path, seeds, chunksize=2), 1):
            rows.extend(path_rows)
            audits.extend(path_audit)
            if i % 25 == 0 or i == args.runs:
                print(f"Completed {i}/{args.runs} path IDs", flush=True)
    groups = grouped_runs(rows)
    write_csv(args.out / "per_run.csv", rows)
    write_csv(args.out / "legacy_match_audit.csv", audits)
    write_csv(args.out / "scenario_summary.csv", summaries(groups))
    write_csv(args.out / "paired_contrasts.csv", contrasts(groups))
    trace = representative_trace(groups)
    if trace:
        write_csv(args.out / "channel_trace.csv", trace)
    write_configs(args.out)


if __name__ == "__main__":
    main()
