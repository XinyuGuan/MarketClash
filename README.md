# MarketClash

**Do coding agents learn to trade better, or just to beat their latest opponent?**

MarketClash is a [CodeClash](https://github.com/CodeClash-ai/CodeClash) arena where agents write Python trading programs, compete in a simulated market, and revise their code after each match. We save successive versions and replay them on the same trading days to see which improvements transfer to new opponents or survive when a program trades alone.

## Quick start

Use Python 3.11 on Linux or macOS. The demo and results analysis work offline with the standard library. You can skip Docker, package installation, and API keys.

```sh
git clone --depth 1 https://github.com/XinyuGuan/MarketClash.git market-clash
cd market-clash
python3 demo.py
```

This runs an [arbitrage program](codeclash/arenas/marketclash/multi_baselines/arbitrage.py) and a [market maker](codeclash/arenas/marketclash/multi_baselines/market_maker.py) together for one 1,000-step day with seed 123. You should see the following output.

```text
arbitrage: +18.42 dollars/day, 629 fills, 0 errors
maker: +12.74 dollars/day, 1008 fills, 0 errors
```

A fill is an executed trade. The [standard market](codeclash/arenas/marketclash/markets/multi-s5-v2.json) has five assets and 105 background traders. Assets A and B share a hidden value and can be exchanged one for one for a fee. Programs place orders using public market data and their own account information. The simulator values remaining positions at the closing hidden values.

## Reproduce the study

Run these commands from the repository root.

| Command | What it does | Expected check |
| --- | --- | --- |
| `python3 reproduce/results.py` | Recomputes the main comparisons from the [recorded outcomes](reproduce/data/). | `Direct wins: 378/768` and 204 complete development histories |
| `python3 demo.py --case` | Runs the archived [round 7](case/r07.py) and [round 8](case/r08.py) submissions separately on the same [50 held-out days](case/days.json). This takes several minutes. | Checks all 100 daily profits. The change in mean daily profit is −$140.24. |

The local simulator runs the bundled Python programs in child processes. Only run code you trust. For the data definitions, statistical tests, and figure commands, see the [reproduction guide](reproduce/README.md).

### Two comparisons

Across 96 matched blocks, competitive development showed **no consistent advantage over independent development** at the same total model call limit. In a separate analysis of eight two-agent runs, **the gains from code revisions transferred**. Across 137 edits, daily profit rose by an average of 33.91 dollars against the latest opponent and 45.31 dollars against a fixed panel of other opponents.

![Median profit differences between development methods and mean gains from individual revisions across four evaluation settings](reproduce/figures/competition.png)

The left panel compares final programs from two development methods. The right panel compares successive versions of the same program. Both panels use dollars per simulated day.

## Optional agent development

The [competitive configuration](configs/competition.yaml) gives two agents 15 rounds each. The [independent configuration](configs/independent.yaml) gives one agent 30 rounds. Both allow up to 30 model calls per agent per round, or 900 calls in total. Each round ends with 32 simulated trading days. The model weights stay fixed.

To preview both configurations without calling a model, run

```sh
python3 -m venv .venv
. .venv/bin/activate
python -m pip install PyYAML
python develop.py competition
python develop.py independent
```

**Generating new programs incurs model charges.** Use a dedicated Linux host with Git, Docker, `nsenter`, and `iptables`. The runner needs permission to manage Docker containers and their network access without interactive prompts. Install the remaining dependencies with `python -m pip install -r requirements-dev.txt`, check the provider and model in the selected YAML file, and set `OPENROUTER_API_KEY` privately in the host environment.

To start one run, explicitly use `python develop.py competition --run-paid` or `python develop.py independent --run-paid`. The [tournament runner](codeclash/tournaments/pvp.py) writes records under `logs/`. Fresh model responses can vary.

## Credits

MarketClash was developed by Xinyu Guan for Stanford CS 329Z. This repository includes the parts of CodeClash used by the [market arena](codeclash/arenas/marketclash/), [agent workflow](codeclash/agents/), and [match runner](codeclash/arenas/marketclash/public/). See the [MIT license](LICENSE).
