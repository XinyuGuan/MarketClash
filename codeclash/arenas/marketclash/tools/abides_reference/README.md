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
```

## Mapping

- **Time:** a 30-minute session (09:30–10:00, RMSC04's default) becomes MarketClash's 1,000 steps of
  1.8 s. Prices and the fundamental are sampled at the end of each step.
- **Prices:** cents play the role of ticks.
- **Configuration:** `build_config`'s defaults; only the seed changes, from 20,000,000.
- **Statistics:** `score_abides.py` covers A1, A6, A7 and the Tier B and C statistics. The checks
  that need strategies trading in the market (A2–A5) need them as ABIDES agents, and are not part of
  these two scripts.
