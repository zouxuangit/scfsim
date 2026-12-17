"""Export the revised manuscript's Table 5 from archived summary CSVs."""

import argparse
import csv
from decimal import Decimal, ROUND_HALF_UP
from pathlib import Path

SCENARIOS = ("gap1_traditional", "gap1_bundle", "gap0_traditional", "gap0_bundle")
ARM_HEADERS = (
    "On delivery: traditional",
    "On delivery: bundle",
    "Symmetric terms: traditional",
    "Symmetric terms: bundle",
)
PATHS = 200


def read_index(path, key_fields):
    with path.open(encoding="utf-8", newline="") as source:
        rows = list(csv.DictReader(source))
    index = {tuple(row[field] for field in key_fields): row for row in rows}
    if len(index) != len(rows):
        raise ValueError(f"Duplicate keys in {path}")
    return index


def rounded(value, places=2, scale=1):
    number = Decimal(value) * scale
    return format(number.quantize(Decimal(1).scaleb(-places), ROUND_HALF_UP), "f")


def write_table(path, rows):
    with path.open("w", encoding="utf-8", newline="") as target:
        csv.writer(target, lineterminator="\n").writerows(rows)


def export_tables(results, output):
    summary = read_index(results / "scenario_summary.csv", ("mode", "scenario"))
    contrast = read_index(results / "paired_contrasts.csv", ("contrast", "metric", "threshold"))
    arms = [summary["matched", scenario] for scenario in SCENARIOS]

    body = [("Metric", *ARM_HEADERS)]
    for title, field, places, scale, suffix in (
        ("Mean final supplier default share", "mean_final_default_share", 2, 100, "%"),
        ("Mean non-forced defaults, firms", "mean_nonforced_defaults", 2, 1, ""),
        ("Systemic-event frequency", "event_gt_025", 1, 100, "%"),
    ):
        body.append((title, *(rounded(row[field], places, scale) + suffix for row in arms)))

    reduced = [("Metric", "On delivery: reduction [95% interval], pp",
                "Symmetric terms: reduction [95% interval], pp")]
    selected = []
    for title, metric, threshold in (
        ("Mean final default share", "final_default_share", ""),
        ("Systemic-event frequency", "systemic_event", "0.25"),
    ):
        comparisons = [contrast[f"{gap}_bundle_reduction", metric, threshold]
                       for gap in ("gap1", "gap0")]
        selected.extend(comparisons)
        numbers = []
        for row in comparisons:
            estimate, lo, hi = (
                rounded(row[key], 2, 100) for key in ("estimate", "ci95_low", "ci95_high")
            )
            numbers.append(f"{estimate} [{lo}, {hi}]")
        reduced.append((title, *numbers))

    if any(int(row["n"]) != PATHS for row in arms + selected):
        raise ValueError(f"Table 5 requires {PATHS} matched paths per scenario")

    output.mkdir(parents=True, exist_ok=True)
    write_table(output / "table5_scenarios.csv", body)
    write_table(output / "table5_paired_reductions.csv", reduced)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("results", type=Path, help="Directory containing the two summary CSVs")
    parser.add_argument("output", type=Path, help="Directory for the exported manuscript tables")
    args = parser.parse_args()
    export_tables(args.results, args.output)


if __name__ == "__main__":
    main()
