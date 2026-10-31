#!/bin/zsh
# C6 dry run of the benchmark protocol: static scores on the new held-out markets, panel scores, attribution.
set -e
cd "$(git -C "$(dirname "$0")" rev-parse --show-toplevel)"
T=codeclash/arenas/marketclash/tools
S=marketclash/scripts
FINALS="deepseek-v4-flash r0;deepseek-v4-flash r14;deepseek-v4.1-flash r4"
echo "== rankings $(date)"
.venv/bin/python $T/rankings.py logs/c6/progress --out logs/c6/rankings > logs/c6/rankings/run2.log 2>&1
echo "== panel v1 $(date)"
.venv/bin/python $S/seed_static.py logs/c6/rankings logs/c6/panel-v1 v1 all
.venv/bin/python $T/panel.py logs/c6/progress --out logs/c6/panel-v1 --markets v1 > logs/c6/panel-v1.log 2>&1
echo "== panel held-out $(date)"
.venv/bin/python $S/seed_static.py logs/c6/rankings logs/c6/panel-heldout held-out "$FINALS"
.venv/bin/python $T/panel.py logs/c6/progress --out logs/c6/panel-heldout --markets held-out --versions "$FINALS" > logs/c6/panel-heldout.log 2>&1
echo "== attribution held-out $(date)"
.venv/bin/python $T/attribute_versions.py logs/c6/progress --out logs/c6/attribution-heldout --versions "$FINALS" --markets held-out > logs/c6/attribution-heldout.log 2>&1
echo "== done $(date)"
