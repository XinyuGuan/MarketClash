# Reproducing the results

Run `python3 reproduce/results.py` from the repository root with Python 3.11. The script reads archived measurements, prints the comparisons, and uses a fixed bootstrap seed for the conversion analysis. The [simulator demo](../demo.py) also lets you replay a specific code change from the study.

## Optional rank tests and figures

SciPy adds Wilcoxon signed-rank tests to the results output. The plotting scripts use NumPy and Matplotlib. Run the following from the repository root.

```sh
python3 -m venv .venv
. .venv/bin/activate
python -m pip install numpy scipy matplotlib
python reproduce/results.py
python reproduce/figure.py
python reproduce/plot_competition.py
python reproduce/plot_group_size.py
python reproduce/plot_case.py
```

Each plotting command writes a PNG and a PDF to the current directory.

| Output name | Analysis |
| --- | --- |
| `figure1` | Cumulative group tokens and solo profit across development rounds |
| `competition` | Matched development budgets and the gains from edits against different opponents |
| `group-size` | Progress from first to last version, version selection, and A/B conversion by group size |
| `strategy-change` | Agent lambda from twelve-agent run G01 across three deployments. The script also prints the signs of the solo and multiplayer gains from version selection, in that order. |

## Measurement files

Each comparison uses its own sample. Profits are in dollars per simulated day. The budget sweep covers the programs available for the trajectory plot. The 96 matched comparisons pair each competitive run with an independent run at the same total call limit.

| Analysis | Inputs in [data](data/) | Calculation |
| --- | --- | --- |
| Development budget and group size | sweep.csv | 7,413 program versions. Use the 435 final programs, average within run and then across runs. The trajectory figure includes intermediate versions. |
| Competition versus independent development | design.json, games.csv, parallel.csv | Reconstruct 96 matched blocks. Compare mean profits in direct cross-play, against a shared panel and in solo markets. The parallel control uses eight separate matched blocks. |
| Transfer of code revisions | design.json, games.csv, panel.csv | Reconstruct the version grid in both directions for eight runs. Skip identical consecutive submissions. Average effects within each run, then across runs. Round 1 has no past opponent before the initial version. |
| Controlled replay | replays.csv | Compute the effect of an edit with the opponent fixed at the new version. In the suffix, the first digit selects the focal version, the second selects the opponent. 0 denotes old and 1 denotes new. |
| Generalization and retention | histories.csv | 204 histories of 15 rounds. Select on days 1–50 (`val`) and measure on days 51–100 (`test`). Joint selection maximizes the smaller validation gain over the final version in solo and the indicated opponent setting. Use the final if no candidate improves both. |
| Conversion | histories.csv | 193 histories have code and execution indicators at every round. Removal means ever implemented and absent in the final version. Fit slopes on log2 group size inside each of eight matched seed blocks and resample blocks 20,000 times. |

The transfer analysis includes all eight runs. In the transfer grid, the round 1 beta submission in G03 raised an exception across 15 matches. The script also reports transfer estimates excluding that run. Blank conversion fields denote incomplete coverage. The data contain simulation outcomes, assignments and version-level measurements. They support recalculation from recorded outcomes. The package includes executable programs and all held-out seeds for the solo strategy case. Full development workspaces, private model conversations, credentials and bulk order logs are omitted.
