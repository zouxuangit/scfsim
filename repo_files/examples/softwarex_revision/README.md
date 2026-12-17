# SoftwareX experiment scripts

See the [reproduction entry point](../../docs/SOFTWAREX_REVISION.md).
This directory versions the experiment scripts, random-draw patch and the
two dependency locks. The capsule in the repository's docs directory holds the original source and all
experiment configurations, results, figures, and test logs.

To use the scripts independently, extract the capsule and follow its README.
The matched simulator imports the original example configurations from the
pinned source via `PYTHONPATH`. `export_manuscript_table5.py` uses only the
standard library and reads `scenario_summary.csv` and `paired_contrasts.csv`.
