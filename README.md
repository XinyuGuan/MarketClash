# MarketClash

**A competitive arena for evaluating LLM coding agents in a synthetic equity market.**

MarketClash is built on [CodeClash](https://github.com/CodeClash-ai/CodeClash). Coding agents iteratively
write and improve trading bots; each round, the bots trade synthetic assets in limit order books
alongside a population of background traders, and are scored by profit. The evaluation is objective
(PnL computed by the simulator, no LLM judge), and because the assets are synthetic, models cannot rely on
memorized market history.

> **Status: v1 (meaningful competition).** The arena runs end to end with real models; all checkpoint
> criteria pass, and a first 15-round tournament and its progress evaluation are in `marketclash/results/`.
> The default market is not calibrated yet. See the [release notes](marketclash/RELEASE_NOTES.md).

## Multi-asset markets

The default single-asset markets remain available. Opt-in `multi-pair-v2` and `multi-basket-v2`
add interchangeable assets and an ETF basket, fixed-fee conversions, per-symbol position limits,
and audited clearing. They use calibrated flow-learning dealers; reference strategies are kept
outside the coding agents' image. The development configuration uses 200 simulated days per round.
See the [v2 validation and reproducibility record](experiments/2026-11-18-multi-asset-v2/README.md).
The original multi-v1 markets and their archived image remain available for historical replay.

## How it works

A tournament has several rounds, each with two phases:

1. **Edit phase**: each agent edits its codebase (`trader.py`) after reading the previous round's logs.
2. **Competition phase**: the bots trade over several simulated trading days.

The market:

- continuous double auction with price-time priority; limit orders, market orders, cancellations and
  self-trade prevention; integer prices in ticks (1 tick = $0.01);
- a hidden fundamental value that mean-reverts with Poisson-arriving jumps; its long-run level is
  redrawn every day;
- background traders: zero-intelligence noise traders, market makers, momentum traders, fundamental
  traders (noisy view of the value) and informed traders (exact view);
- discrete time: at each step every participant decides from the same snapshot, and actions are applied
  in a seeded random order, so wall-clock speed gives no advantage.

A bot is a Python file that defines one function:

```python
def on_step(obs: dict) -> list[dict]:
    # obs: order book (best bid/ask, top 5 levels), last trades, position, cash, open orders, fills, limits
    return [{"type": "limit", "side": "buy", "price": obs["best_bid"], "qty": 1}]
```

A day's score is the bot's PnL (cash plus inventory valued at the closing fundamental value); the round
score is the mean daily PnL. The runner also reports PnL standard deviation, Sharpe ratio, maximum
drawdown, final inventory, and order, fill and error counts. Each bot runs in its own sandboxed process.

## Quick start

Prerequisites: Python 3.11+, [uv](https://docs.astral.sh/uv/), Docker (tested with colima on macOS) and Git.

```bash
git clone https://github.com/XinyuGuan/MarketClash.git
cd MarketClash
uv sync --extra dev

# Unit tests (no Docker needed)
uv run pytest tests/arenas/test_marketclash*.py

# Full tournament with dummy players (run from the repository root; builds the Docker image)
uv run codeclash run configs/test/marketclash.yaml
```

The market runner can also be used directly, without CodeClash or Docker:

```bash
cd codeclash/arenas/marketclash/runtime
python run_market.py --agent me=trader.py --agent rival=trader.py --sims 2 --output /tmp/mc/results.json
```

To compare bots over many paired days with confidence intervals, or to regenerate the
[v1 checkpoint report](marketclash/results/checkpoint.md) (about 15 minutes on 8 cores):

```bash
python codeclash/arenas/marketclash/tools/evaluate.py --days 200 \
    --agent naive=codeclash/arenas/marketclash/baselines/naive_mm.py \
    --agent inventory=codeclash/arenas/marketclash/baselines/inventory_mm.py
python codeclash/arenas/marketclash/tools/checkpoint.py --days 200
```

To run real models, copy `.env.example` to `.env` and add API keys (see the CodeClash documentation).
After changing the runtime, remove the cached image with `docker rmi codeclash/marketclash`.

## Repository layout

| Path | Content |
|---|---|
| [`experiments/`](experiments/README.md) | Experiment index: frozen settings, commands, reports, figures and downloadable raw-data archives |
| `codeclash/arenas/marketclash/` | The arena: CodeClash wrapper (`marketclash.py`) and Dockerfile |
| `codeclash/arenas/marketclash/runtime/` | Market engine, bot sandbox, runner, starter bot; becomes the agents' `/workspace` |
| `codeclash/arenas/marketclash/baselines/` | Reference strategies and exploit probes (not visible to agents) |
| `codeclash/arenas/marketclash/tools/` | Paired multi-day evaluation (`evaluate.py`), v1 checkpoint experiments (`checkpoint.py`), tournament log checks (`inspect_tournament.py`), progress evaluation (`progress.py`), head-to-head analysis (`matchup.py`), stylized facts and calibration (`stylized_facts.py`, `calibrate_market.py`), market facts (`market_facts.py`), market diagnostics (`diagnose_market.py`), market validation scorecards (`validate_market.py`) |
| `marketclash/results/` | Generated evaluation reports |
| `configs/test/marketclash.yaml` | Smoke-test tournament config |
| `tests/arenas/test_marketclash*.py` | Unit tests for the arena and the engine |
| `docs/reference/arenas/marketclash.md` | Arena reference page |
| `marketclash/DEVLOG.md` | Development log: every change, its verification and open issues |
| `marketclash/RELEASE_NOTES.md` | Release notes |
| `marketclash/doc/` | Market design, validation protocols and research assessments |
| [`docs/meeting/`](docs/meeting/README.md) | Meeting and feedback originals, dated summaries and source records |

Everything else is upstream CodeClash (other arenas, agents, tournaments, analysis tools).

## Project documents

- Proposal `cs329z_proposal_v2.pdf`: the original PDF is not present in this checkout; its feedback is
  preserved in the meeting archive below.
- [Meeting and feedback archive](docs/meeting/README.md): dated source records and summaries, including
  office hours, John's proposal feedback, and the ABIDES PR discussion.
- [Engine survey summary](marketclash/doc/engine-survey.md): open-source market simulators compared, and
  why MarketClash keeps its own engine.
- [Environment readiness review, 2026-11-28](marketclash/doc/environment-readiness-2026-11-28.md): market
  architectures, John's ABIDES PR comments, and the evidence for proceeding to agent research.
- [v1 checkpoint](marketclash/doc/v1-checkpoint.md): testable criteria for "agents compete in a meaningful
  manner".
- [Background trader models](marketclash/doc/background-models.md): how ABIDES, PAMS and PyMarketSim build
  their background markets.
- [Validation review summary](marketclash/doc/validation-review.md): what we took from the reviews of how to
  validate the market.
- [Market validation protocol](marketclash/doc/validation-protocol.md): the tiered checks each market version
  must pass, fixed in advance.

## Relationship to CodeClash

This repository started from CodeClash at commit `f0694c6`. Upstream is tracked as the `upstream` remote:

```bash
git fetch upstream && git merge upstream/main
```

MarketClash only adds files, apart from registering the arena in `codeclash/arenas/__init__.py` and
adding its page to `mkdocs.yml`. For everything about CodeClash itself (other arenas, agents, ladders,
the viewer), see the [CodeClash README](https://github.com/CodeClash-ai/CodeClash) and
[docs](https://docs.codeclash.ai/).

## License and citation

MIT, as upstream CodeClash (see `LICENSE`). If you use this work, please also cite CodeClash:

```bibtex
@misc{yang2025codeclashbenchmarkinggoalorientedsoftware,
    title={CodeClash: Benchmarking Goal-Oriented Software Engineering},
    author={John Yang and Kilian Lieret and Joyce Yang and Carlos E. Jimenez and Ofir Press and Ludwig Schmidt and Diyi Yang},
    year={2025},
    eprint={2511.00839},
    archivePrefix={arXiv},
    primaryClass={cs.SE},
    url={https://arxiv.org/abs/2511.00839},
}
```
