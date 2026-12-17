"""Compare the full original and supplementary reruns to the reference capsule."""
from __future__ import annotations

import argparse
import csv
from pathlib import Path

TOL = 1e-10
RUN_KEYS = ("mode", "scenario", "path_id")
DISCRETE = {
    "mode", "scenario", "path_id", "network_sha256", "shock_sha256", "n_firms",
    "default_count", "legacy_table_cascade", "nonforced_default_count", "forced_count",
    "forced_names", "nominated_names", "defaulted_names", "banks_failed",
    "financing_requests", "underfunded_requests",
}


def csv_data(path):
    with path.open(newline="", encoding="utf-8") as file:
        return list(csv.DictReader(file))


def indexed(rows, keys):
    key = lambda row: tuple(row[field] for field in keys)
    result = {key(row): row for row in rows}
    assert len(result) == len(rows), "Duplicate result keys"
    return result


def compare(a, b, fields, exact_names):
    assert a.keys() == b.keys()
    unequal_discrete = []
    by_field = {}
    for key, x in a.items():
        y = b[key]
        assert x.keys() == y.keys()
        for field in fields:
            left, right = x[field], y[field]
            if left == right:
                continue
            if field in exact_names:
                unequal_discrete.append((key, field, left, right))
                continue
            try:
                diff = abs(float(left) - float(right))
            except ValueError:
                unequal_discrete.append((key, field, left, right))
                continue
            by_field[field] = max(by_field.get(field, 0.0), diff)
    return unequal_discrete, by_field


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("reference", type=Path)
    parser.add_argument("rerun", type=Path)
    args = parser.parse_args()
    failed = False
    for section, file, keys, discrete in (
        ("supplement", "per_run.csv", RUN_KEYS, DISCRETE),
        ("supplement", "legacy_match_audit.csv", ("path_id", "payables_delay"), None),
        ("supplement", "scenario_summary.csv", ("mode", "scenario"), {"n"}),
        ("supplement", "paired_contrasts.csv", ("contrast", "metric", "threshold"),
         {"n", "first_only_events", "second_only_events"}),
        ("supplement", "dual_buyer_ledger.csv", ("contract", "seller_also_defaults", "period", "metric"), None),
        ("supplement", "coupled_deterministic_case.csv", ("supply_channel", "period", "firm"), None),
    ):
        a = indexed(csv_data(args.reference / section / file), keys)
        b = indexed(csv_data(args.rerun / section / file), keys)
        fields = list(next(iter(a.values())))
        if file == "legacy_match_audit.csv":
            discrete = set(fields)
        exact = set(keys) | (discrete or set())
        differing, floats = compare(a, b, fields, exact)
        maximum = max(floats.values(), default=0.0)
        print(f"{file}: {len(a)} records, {len(differing)} discrete mismatches, "
              f"largest absolute numeric difference {maximum:.4g}")
        if differing:
            print("Examples of discrete/text differences:", differing[:3])
        if floats:
            print("Nonzero numeric differences by field:", floats)
        failed |= bool(differing) or maximum > TOL
    for file in ("table5.log", "figure2.log"):
        a = (args.reference / "original" / file).read_text(encoding="utf-8")
        b = (args.rerun / "original" / file).read_text(encoding="utf-8")
        print(f"{file}: identical text={a == b}")
        failed |= a != b
    print(f"Tested absolute numeric tolerance {TOL:g}; plot-file metadata not compared.")
    if failed:
        raise SystemExit(1)


if __name__ == "__main__":
    main()
