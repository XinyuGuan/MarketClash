# Pipeline Scripts

The scripts that launched and scored the tournaments, as they were run. The only changes from the
copies that ran are the paths: each script now starts from the repository root, and reads
`OPENROUTER_API_KEY` from the environment instead of sourcing a shell profile.

| Script | What it ran | DEVLOG |
|---|---|---|
| `relaunch_c7.sh` | waits until both pinned endpoints answer, then launches C7 | 042 |
| `score_c7.sh` | scores C7 under benchmark protocol 1.0 | 044 |
| `dry_run_c6.sh` | the protocol's dry run on C6 | 041 |
| `run_queue.sh` | plays and scores C8–C11 one after another | 046 |
| `heldout_v1.sh` | generates H_v1 and scores C6–C11 in it | 051–053 |
| `run_short_repeats.sh` | plays C12–C23 in three parallel lanes, then scores them in H and H_v1 | 064 |
| `seed_static.py` | copies static runs from `rankings.py` into `panel.py`'s results, which panel.py would otherwise rerun | 041 |

Run them from anywhere in the repository, on power, under `caffeinate` on macOS, for example:

    caffeinate -is marketclash/scripts/run_queue.sh c8:v1 c9:v2 c10:v1 c11:v2 >> logs/repeats.log 2>&1

`run_queue.sh` and `relaunch_c7.sh` make a one-token request to each model to check its endpoint and
read the key's credits before and after each run. They need a clean working tree and stop if
`logs/cN` exists. The scoring steps run agent-written code only inside the arena's image, with
`--network none`. The full sequence is in the report, `marketclash/doc/report/report.md`,
section 4.
