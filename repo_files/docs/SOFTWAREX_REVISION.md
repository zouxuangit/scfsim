# SoftwareX manuscript revision and reproduction

The original SCFSim release used here is **v0.17.0**, commit
[`c9707b339a8fccf6811763a49a212397f3d0d832`](https://github.com/zouxuangit/scfsim/commit/c9707b339a8fccf6811763a49a212397f3d0d832),
archived at [10.5281/zenodo.22147257](https://doi.org/10.5281/zenodo.22147257).
The [original release log](REPRODUCTION.md) documents the original examples.

Download the [reproduction capsule](SCFSim_SoftwareX_Revision_Capsule.zip)
from this repository's `docs/` directory. The
[SHA-256 checksum](SCFSim_SoftwareX_Revision_Capsule.sha256) is adjacent to it.
The capsule contains the immutable base source, complete configurations,
source provenance, dependency locks, original and revised output files,
path-level data, comparison logs, test fixtures, and the new Figure 2.
The capsule README gives installation and exact run commands. The experiment
code is also available [in the repository](../examples/softwarex_revision/).

## Original outputs and revised results

The public release examples reproduce the original Table 5 and Figure 2.
Those examples use one sequential random stream per path. After scenarios
diverge, they can use different random draws for the same period and firm.

The revised comparison uses 200 paired paths. It fixes each period's demand
innovation and each firm-period's liquidity draw and nominates seed firms
before simulating. A nominated firm which has already failed remains an
endogenous default. The experiment runner works on a separate copy built
from the pinned source and uses two overridable random-draw methods. The
financial and clearing rules in that copy follow v0.17.0.

## Revised Table 5 and Figure 2

From the root of the extracted capsule, the following command formats the two
panels of revised Table 5 from the archived data. It uses the Python standard
library.

```sh
python3 experiments/export_manuscript_table5.py results/supplement table5
```

| Manuscript row | Archived data field |
|---|---|
| Mean final supplier default share | `scenario_summary.csv`, `mean_final_default_share` |
| Mean non-forced defaults | `scenario_summary.csv`, `mean_nonforced_defaults` |
| Systemic-event frequency | `scenario_summary.csv`, `event_gt_025` |
| Paired differences and 95% intervals | `paired_contrasts.csv`, `estimate`, `ci95_low`, and `ci95_high` |

The scenario panel uses `mode=matched` and the traditional and bundled
arms for `gap1` (payment on delivery) and `gap0` (symmetric terms).
The event contrast uses the `systemic_event` metric at threshold `0.25`.
Paired reductions are in percentage points. The systemic event is a
final share of strictly more than 25% of non-core suppliers defaulting.
The technical tables in the archive also distinguish non-forced defaults
from the effect of the matched intervention.

With an environment installed as described in the capsule README, regenerate
all four panels of revised Figure 2:

```sh
MPLBACKEND=Agg python3 experiments/plot_supplement.py results/supplement
```

This writes `paired_sensitivity.pdf` and `paired_sensitivity.png` under
`results/supplement/`. The same directory contains the imported network's
edge and node CSVs and the hand-calculated comparison of both financing
instruments in the two-buyer case.

## Archived technical tables

The capsule includes the six formatted companion tables in
`results/manuscript_tables/SCFSim_Supplementary_Tables_Arial.docx`.
They cover the software comparison, the worked two-buyer ledger,
initialisation and seed placement, financing and ownership-specific
shortfalls, event thresholds, and the two reproduction environments.
The same archive includes the machine-readable result files and test logs.

## Verification across environments

The reruns used Linux x86-64 with CPython 3.12.16, NumPy 2.4.4, NetworkX
3.6.1, and Matplotlib 3.10.8, and independently with CPython 3.11.18,
NumPy 2.2.6, NetworkX 3.4.2, and Matplotlib 3.9.4. The original printed
data and all 125 paired contrasts agreed exactly. Discrete fields in all
10,000 path records matched, and the largest observed numeric difference
was 1.14e-13 in cumulative funding. The tested absolute tolerance was
1e-10. The full 180-test original suite and seven supplementary tests passed
in both environments. See `second_environment/comparison.log` in the capsule.

The [scope record](SOFTWAREX_REVIEW_RECORD.md) documents the verification
evidence and the status of the historical review references.
