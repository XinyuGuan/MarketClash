#!/bin/zsh
# Generate the v1 held-out family, then score C6-C11 in it (DEVLOG 051).
set -u
cd "$(git -C "$(dirname "$0")" rev-parse --show-toplevel)"
T=codeclash/arenas/marketclash/tools
log() { echo "$(date '+%Y-%m-%d %H:%M:%S') $*"; }
log "generating H_v1 from $(git rev-parse --short HEAD)"
uv run python $T/heldout_markets.py --family v1 --candidates 36 --out logs/heldout-v1 > logs/heldout-v1.txt 2>&1 || { log "generation failed"; exit 1; }
log "accepted: $(ls codeclash/arenas/marketclash/markets/heldout-v1/candidate_*.json | wc -l)"
for spec in c6:v1 c7:v2 c8:v1 c9:v2 c10:v1 c11:v2; do
  c=${spec%%:*}; m=${spec##*:}
  log "$c: scoring"
  uv run python $T/rankings.py logs/$c/progress --markets held-out-v1 --out logs/$c/rankings-heldout-v1 > logs/$c/rankings-heldout-v1.log 2>&1 || { log "$c rankings failed"; exit 1; }
  uv run python $T/outcomes.py logs/$c/rankings logs/$c/rankings-heldout-v1 --train $m --held-out held-out-v1 --out logs/$c/outcomes-heldout-v1.json > logs/$c/outcomes-heldout-v1.log 2>&1 || { log "$c outcomes failed"; exit 1; }
  log "$c: done"
done
log "all done"
