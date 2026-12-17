"""Independent ledger expectations and deterministic coupled-channel checks."""
import argparse
from pathlib import Path

import pytest

from custom_network import mapped_network, stressed_config
from run_supplement import MatchedSimulation, write_csv
from scfsim import Simulation, SimulationConfig, network_from_edges
from scfsim.invariants import check_invariants

LOAN = "loan_against_receivables"
PURCHASE = "receivables_purchase"


def funding_case(instrument):
    graph = network_from_edges(
        [("S", "A", 0.80), ("Other", "A", 0.20),
         ("S", "B", 0.20), ("Other", "B", 0.80),
         ("A", "Core", 0.80), ("B", "Core", 0.20)],
        core="Core", banks=2,
    )
    cfg = SimulationConfig(strict=True, seed=11)
    cfg.scenario.visibility_depth = 2
    cfg.scenario.fraud_prob = 0.0
    cfg.bank.instrument = instrument
    cfg.channels.credit_crunch = False
    cfg.firm.receivable_recovery = 0.25
    cfg.shock.seed_time = 1
    cfg.shock.seed_firms = ("A",)
    sim = Simulation(cfg, network=graph)
    for firm in sim.firms.values():
        firm.receivables_due.clear()
    seller = sim.firms["S"]
    seller.receivables_due[2] = 100.0
    seller.cash = -30.0
    sim._t = 1
    return sim, seller, sim.banks[seller.bank]


def compare_ledger(instrument, fail_seller=False):
    sim, seller, bank = funding_case(instrument)
    rows = []

    def check(period, metric, expected, actual):
        actual = float(actual)
        assert actual == pytest.approx(expected, abs=1e-10), metric
        rows.append(dict(
            contract=instrument, seller_also_defaults=int(fail_seller),
            period=period, metric=metric, expected=expected, actual=actual,
        ))

    # Independent arithmetic: advance=.8 x .75 x 100, price=.6,
    # cash gap=30, sold face=30/.6=50, loan interest=30 x .02=.6.
    sim._request_financing(seller)
    check(1, "payment to supplier at financing", 30, seller.cum_financing)
    check(1, "supplier cash after funding", 0, seller.cash)
    check(1, "supplier retained face", 100 if instrument == LOAN else 50,
          seller.receivables_outstanding())
    check(1, "buyer claims held at bank", 0 if instrument == LOAN else 50,
          sum(bank.purchased.get("S", {}).values()))
    check(1, "loan principal outstanding", 30 if instrument == LOAN else 0,
          bank.outstanding.get("S", 0))
    check(1, "loan interest scheduled", 0.6 if instrument == LOAN else 0,
          seller.interest_book.get(2, 0))
    check(1, "bank cost basis outstanding", 0 if instrument == LOAN else 30,
          bank.purchased_cost_outstanding)

    sim._seed_defaults(1)
    assert sim.seeded == ["A"]
    if fail_seller:
        sim._resolve_default(seller, 1)
    # Independent arithmetic: graph rates give .8 x .25 + .2 x 1 = .4;
    # an A=20/B=80 invoice allocation would instead give .85.
    check(2, "graph-weighted collection rate", 0.4, sim._collection_rate(seller, 2))
    bank_collections = []

    if instrument == PURCHASE:
        # Observe settlement's bank-side rate call with the face still held
        # in this isolated case, then inspect the recorded write-off and cost.
        collection_rate = sim._collection_rate

        def observe_collections(firm, t):
            rate = collection_rate(firm, t)
            if firm is seller and not bank_collections:
                bank_collections.append(50.0 * rate)
            return rate

        sim._collection_rate = observe_collections
    sim._settle(2)
    check(2, "supplier final cash", 0 if fail_seller else (9.4 if instrument == LOAN else 20),
          seller.cash)
    check(2, "bank collection of purchased face", 0 if instrument == LOAN else 20,
          sum(bank_collections))
    check(2, "bank final net write-off",
          (18 if fail_seller else 0) if instrument == LOAN else 10, bank.losses)
    check(2, "loan exposure remaining", 0, bank.outstanding.get("S", 0.0))
    check(2, "bank cost basis remaining", 0, bank.purchased_cost_outstanding)
    check(2, "receivables remaining", 0, seller.receivables_outstanding())
    check_invariants(sim.firms, sim.banks, sim.cfg, 2, sim.core)
    return rows


@pytest.mark.parametrize("instrument", [LOAN, PURCHASE])
@pytest.mark.parametrize("fail_seller", [False, True])
def test_manual_dual_buyer_ledger(instrument, fail_seller):
    compare_ledger(instrument, fail_seller)


@pytest.mark.parametrize("instrument", [LOAN, PURCHASE])
def test_two_funding_requests_cannot_reuse_pledged_or_sold_face(instrument):
    sim, seller, bank = funding_case(instrument)
    sim._request_financing(seller)
    seller.cash = -100.0
    sim._request_financing(seller)
    assert seller.cum_financing == pytest.approx(60.0)
    assert bank.cum_credit == pytest.approx(60.0)
    if instrument == LOAN:
        assert bank.outstanding["S"] == pytest.approx(60.0)
    else:
        assert sum(bank.purchased["S"].values()) == pytest.approx(100.0)
        assert seller.receivables_outstanding() == pytest.approx(0.0)
    sim._request_financing(seller)
    assert bank.cum_credit == pytest.approx(60.0)
    check_invariants(sim.firms, sim.banks, sim.cfg, 1, sim.core)


def coupled_case(supply):
    cfg = stressed_config(8)
    cfg.seed = cfg.network.seed = 42
    cfg.strict = True
    cfg.firm.initial_cash_ratio = 1.0
    cfg.shock.demand_sigma = cfg.shock.liquidity_shock_prob = 0.0
    cfg.channels.supply = supply
    sim = MatchedSimulation(cfg, mapped_network(), trace=True)
    for t in range(3):
        sim._step(t)
    assert sim.seeded == ["Delta Steel"]
    supplier = sim.firms["Kappa Ore"]
    prior_cash = supplier.cash
    expected_due = supplier.receivables_due[3]
    assert expected_due > 0
    for t in range(3, cfg.n_periods):
        sim._step(t)
    observations = {(r["period"], r["firm"]): r for r in sim.trace_rows}
    alpha = observations[3, "Alpha Castings"]
    upstream = observations[3, "Epsilon Alloys"]
    kappa = observations[3, "Kappa Ore"]
    assert alpha["order_book"] > 0
    assert alpha["supply_capacity_at_order"] == pytest.approx(0.4 if supply else 1.0)
    assert alpha["delivered"] == pytest.approx(alpha["order_book"] * (0.4 if supply else 1.0))
    assert kappa["cash_after_settlement"] - prior_cash == pytest.approx(expected_due * (0.15 + 0.50) / 1.50)
    assert sim.supplier_buyer_default_shortfall > 0
    return [
        dict(supply_channel=int(supply), **row) for row in
        (alpha, upstream, kappa)
    ]


def test_coupled_checks_activate_multiple_mechanisms():
    enabled = coupled_case(True)
    disabled = coupled_case(False)
    # The fully coupled case cuts Alpha's shipments and consequently
    # reduces order flow to another supplier (Epsilon), while the
    # settlement assertion above checks Delta's separate receivables effect.
    assert enabled[1]["order_book"] < disabled[1]["order_book"]


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("out", type=Path)
    args = parser.parse_args()
    args.out.mkdir(parents=True, exist_ok=True)
    write_csv(args.out / "dual_buyer_ledger.csv", [
        row for instrument in (LOAN, PURCHASE) for fail in (False, True)
        for row in compare_ledger(instrument, fail)
    ])
    write_csv(args.out / "coupled_deterministic_case.csv",
              coupled_case(True) + coupled_case(False))


if __name__ == "__main__":
    main()
