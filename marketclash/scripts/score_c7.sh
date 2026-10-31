#!/bin/zsh
# Score C7 under benchmark protocol 1.0: progress evaluation, rankings, panel, attribution, outcomes.
set -e
cd "$(git -C "$(dirname "$0")" rev-parse --show-toplevel)"
T=codeclash/arenas/marketclash/tools
S=marketclash/scripts
TOUR=logs/c7/PvpTournament.MarketClash.r15.s50.p2.deepseek-v4-flash.deepseek-v4.1-flash.261028194208
FINALS="deepseek-v4-flash r0;deepseek-v4-flash r15;deepseek-v4.1-flash r2"
echo "== progress $(date)"
.venv/bin/python $T/progress.py $TOUR --out logs/c7/progress > logs/c7/progress.log 2>&1
echo "== rankings $(date)"
.venv/bin/python $T/rankings.py logs/c7/progress --out logs/c7/rankings > logs/c7/rankings.log 2>&1
echo "== panel $(date)"
.venv/bin/python $S/seed_static.py logs/c7/rankings logs/c7/panel v2,held-out "$FINALS"
.venv/bin/python $T/panel.py logs/c7/progress --out logs/c7/panel --markets v2,held-out --versions "$FINALS" > logs/c7/panel.log 2>&1
echo "== attribution $(date)"
.venv/bin/python $T/attribute_versions.py logs/c7/progress --out logs/c7/attribution --versions "$FINALS" --markets v2,held-out > logs/c7/attribution.log 2>&1
echo "== outcomes $(date)"
.venv/bin/python $T/outcomes.py logs/c7/rankings --panel logs/c7/panel --train v2 --out logs/c7/outcomes.json > logs/c7/outcomes.log 2>&1
echo "== done $(date)"
