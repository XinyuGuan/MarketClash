# ABIDES reference runs

These scripts run ABIDES's standard RMSC04 background market and score it with MarketClash's
validation statistics, giving a reference point from an established simulator. ABIDES is used as an
external program and nothing from it is copied into MarketClash.

## Setup

ABIDES runs in its own environment, outside this repository, with the dependency versions it pins:

```bash
mkdir -p ../third_party && cd ../third_party
git clone https://github.com/jpmorganchase/abides-jpmc-public.git && git -C abides-jpmc-public checkout f9cbe51
conda create -y -p ./abides-env -c conda-forge --override-channels python=3.9 numpy=1.22 pandas=1.2.4 \
    scipy=1.10 tqdm psutil coloredlogs "cython<3" networkx joblib pyyaml
./abides-env/bin/python -m pip install --no-build-isolation pomegranate==0.14.4
./abides-env/bin/python -m pip install --no-deps -e abides-jpmc-public/abides-core -e abides-jpmc-public/abides-markets
```

ABIDES pins pomegranate 0.14.5, which is no longer on PyPI. We install 0.14.4, the nearest release.
It is used only for the order-size mixture.

## Run

```bash
# In ABIDES's environment: one JSON file per 30-minute session.
../third_party/abides-env/bin/python -I codeclash/arenas/marketclash/tools/abides_reference/run_rmsc04.py \
    --sessions 200 --out logs/abides/rmsc04
# In MarketClash's environment: the same statistics as tools/validate_market.py.
python codeclash/arenas/marketclash/tools/abides_reference/score_abides.py logs/abides/rmsc04 --out logs/abides/rmsc04-score
# In ABIDES's environment: MarketClash's strategies (tools/zoo.py) as one extra ABIDES agent.
../third_party/abides-env/bin/python -I codeclash/arenas/marketclash/tools/abides_reference/run_rmsc04_strategies.py \
    --sessions 200 --out logs/abides/strategies
# In MarketClash's environment: checks A2-A4.
python codeclash/arenas/marketclash/tools/abides_reference/score_abides_strategies.py logs/abides/strategies
```

## Mapping

- **Time:** a 30-minute session (09:30–10:00, RMSC04's default) becomes MarketClash's 1,000 steps of
  1.8 s. Prices and the fundamental are sampled at the end of each step.
- **Prices:** cents play the role of ticks.
- **Configuration:** `build_config`'s defaults; only the seed changes, from 20,000,000.
- **Checks:** `score_abides.py` covers A1, A6, A7 and the Tier B and C statistics, and
  `score_abides_strategies.py` covers A2–A4.
  - An added agent changes ABIDES's latency model, so a seed is not the same day across strategies.
    A4 is therefore compared unpaired.
  - A5 needs paired runs with and without a metaorder, so it is not measured.
- **Results:** [`marketclash/results/abides-rmsc04.md`](../../../../../marketclash/results/abides-rmsc04.md).
