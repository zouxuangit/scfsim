"""Plot the key paired simulation contrasts from archived CSVs."""
import argparse
import csv
from pathlib import Path

import matplotlib.pyplot as plt
import numpy as np


def lookup(path, *keys):
    with path.open(encoding="utf-8", newline="") as table:
        return {tuple(row[column] for column in keys): row for row in csv.DictReader(table)}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("results", type=Path)
    args = parser.parse_args()
    path = args.results
    stats = lookup(path / "paired_contrasts.csv", "contrast", "metric", "threshold")
    arms = lookup(path / "scenario_summary.csv", "mode", "scenario")

    plt.rcParams.update({
        "font.size": 10, "axes.spines.top": False, "axes.spines.right": False,
        "axes.titleweight": "bold", "savefig.dpi": 240,
    })
    fig, axes = plt.subplots(2, 2, figsize=(11.2, 7.5), layout="constrained")
    colors = {"gap1": "#085A71", "gap0": "#AD4E23"}
    labels = {"gap1": "Pay on delivery", "gap0": "Symmetric terms"}
    for ax, gap, letter in zip(axes[0], ("gap1", "gap0"), ("A", "B")):
        values = [float(arms["matched", f"{gap}_{scenario}"]["mean_final_default_share"]) * 100
                  for scenario in ("traditional", "depth2", "depth3", "bundle")]
        positions = np.arange(4)
        bars = ax.bar(positions, values, color=[colors[gap]] * 3 + ["#6D7681"], width=0.63)
        ax.bar_label(bars, fmt="%.1f%%", padding=3, fontsize=9)
        ax.set_xticks(positions, ["Tier 1", "Tier 2", "Tier 3", "Bundle"])
        ax.set_ylim(0, 64)
        ax.set_ylabel("Mean final default share (%)")
        ax.set_title(f"{letter}   {labels[gap]}", loc="left")
        ax.grid(axis="y", alpha=0.2)
        ax.set_axisbelow(True)
    ax = axes[1, 0]
    thresholds = (0.20, 0.25, 0.30)
    for gap, shift in (( "gap1", -0.24), ("gap0", 0.24)):
        rows = [stats[f"{gap}_bundle_reduction", "systemic_event", str(t)] for t in thresholds]
        position = np.array(thresholds) * 100 + shift
        mid = np.array([float(r["estimate"]) for r in rows]) * 100
        lo = np.array([float(r["ci95_low"]) for r in rows]) * 100
        hi = np.array([float(r["ci95_high"]) for r in rows]) * 100
        ax.errorbar(position, mid, yerr=np.vstack((mid-lo, hi-mid)), fmt="o-",
                    color=colors[gap], capsize=3, label=labels[gap])
    ax.set_title("C   Systemic-event threshold sensitivity", loc="left")
    ax.set_xlabel("Event threshold (% defaulted, strictly greater than)")
    ax.set_ylabel("Frequency reduction (percentage points)")
    ax.set_xticks([20, 25, 30])
    ax.legend(loc="upper left", frameon=False)
    ax.grid(axis="y", alpha=0.2)
    ax = axes[1, 1]
    channels = ("counterparty", "supply", "demand", "credit_crunch")
    for contrast, label, shift, color in (
        ("first_order", "Channel alone", -0.13, colors["gap1"]),
        ("marginal", "Contribution in full model", 0.13, colors["gap0"]),
    ):
        rows = [stats[f"{channel}_{contrast}", "nonforced_default_count", ""]
                for channel in channels]
        mid = np.array([float(r["estimate"]) for r in rows])
        lo = np.array([float(r["ci95_low"]) for r in rows])
        hi = np.array([float(r["ci95_high"]) for r in rows])
        ax.errorbar(np.arange(len(channels)) + shift, mid, yerr=np.vstack((mid-lo, hi-mid)),
                    fmt="o", color=color, capsize=3, label=label)
    ax.set_title("D   Matched channel ablations", loc="left")
    ax.set_xticks(np.arange(len(channels)), ["Counterparty", "Supply", "Demand", "Credit crunch"])
    ax.set_ylabel("Increase in non-forced defaults (firms)")
    ax.set_ylim(-0.5, 15.0)
    ax.grid(axis="y", alpha=0.2)
    ax.legend(loc="upper right", frameon=False)
    fig.suptitle("SCFSim supplementary experiments with common shocks", x=0.01, ha="left",
                 fontsize=15, fontweight="bold")
    for ext in ("pdf", "png"):
        fig.savefig(path / f"paired_sensitivity.{ext}", bbox_inches="tight")


if __name__ == "__main__":
    main()
