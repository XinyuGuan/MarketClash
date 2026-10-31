#!/bin/zsh
# Repeat tournaments of the C6/C7 pairing, one after another (DEVLOG 046).
# Usage: repeat_queue.sh c8:v1 c9:v2 ...  Each: wait for both endpoints, play, inspect, score.
cd "$(git -C "$(dirname "$0")" rev-parse --show-toplevel)" || exit 1
: "${OPENROUTER_API_KEY:?OPENROUTER_API_KEY must be set}"
T=codeclash/arenas/marketclash/tools
S=marketclash/scripts
PY=.venv/bin/python
WAIT_LIMIT=$((6 * 3600))  # stop the queue if an endpoint stays down this long

probe() {
  curl -s -o /dev/null -w "%{http_code}" https://openrouter.ai/api/v1/chat/completions \
    -H "Authorization: Bearer $OPENROUTER_API_KEY" -H "Content-Type: application/json" \
    -d "{\"model\":\"$1\",\"max_tokens\":1,\"messages\":[{\"role\":\"user\",\"content\":\"hi\"}],\"provider\":{\"only\":[\"deepinfra/fp8\"],\"allow_fallbacks\":false}}"
}
credits() {
  curl -s -H "Authorization: Bearer $OPENROUTER_API_KEY" https://openrouter.ai/api/v1/credits \
    | python3 -I -c 'import json,sys; d=json.load(sys.stdin)["data"]; print("total %.4f used %.4f" % (d["total_credits"], d["total_usage"]))'
}
step() { echo "$(date '+%F %T') $*"; }

for spec in "$@"; do
  name=${spec%%:*}; market=${spec##*:}
  case $market in
    v1) CFG=configs/pvp/MarketClash__deepseek-v4-flash__deepseek-v4.1-flash__r15__s50.yaml ;;
    v2) CFG=configs/pvp/MarketClash__deepseek-v4-flash__deepseek-v4.1-flash__r15__s50__v2.yaml ;;
    *) step "unknown market $market"; exit 1 ;;
  esac
  OUT=logs/$name

  step "$name ($market): waiting for both endpoints"
  start=$(date +%s)
  while true; do
    a=$(probe deepseek/deepseek-v4-flash); b=$(probe deepseek/deepseek-v4.1-flash)
    [ "$a" = 200 ] && [ "$b" = 200 ] && break  # one success is enough: agents retry a call 90 times
    step "probe: v4-flash $a, v4.1-flash $b"
    if (( $(date +%s) - start > WAIT_LIMIT )); then step "endpoints down for 6 h, stopping the queue"; exit 4; fi
    sleep 300
  done

  if [ -n "$(git status --porcelain)" ]; then step "tree not clean, stopping:"; git status --short; exit 2; fi
  if [ -e "$OUT" ]; then step "$OUT exists, stopping"; exit 3; fi
  mkdir -p $OUT
  {
    echo "started: $(date -u +%Y-%m-%dT%H:%M:%SZ)"
    echo "commit: $(git rev-parse HEAD)"
    echo "config: $CFG"
    echo "config sha256: $(shasum -a 256 $CFG | cut -d' ' -f1)"
    echo "docker image: $(docker image inspect codeclash/marketclash --format '{{.Id}} created {{.Created}}')"
    echo "openrouter credits before: $(credits)"
    echo "note: repeat of the C6/C7 pairing in $market (DEVLOG 046)"
  } > $OUT/run_manifest.txt
  step "$name: playing"
  uv run codeclash run $CFG -o $OUT > $OUT/console.log 2>&1
  code=$?
  echo "exit code: $code" >> $OUT/run_manifest.txt
  echo "finished: $(date -u +%Y-%m-%dT%H:%M:%SZ)" >> $OUT/run_manifest.txt
  echo "openrouter credits after: $(credits)" >> $OUT/run_manifest.txt
  if [ $code -ne 0 ]; then step "$name exited with $code, stopping"; exit 5; fi

  TOUR=$(ls -d $OUT/PvpTournament.* | head -1)
  if ! $PY $T/inspect_tournament.py $TOUR --out $OUT/inspect.md > $OUT/inspect.txt 2>&1; then
    step "$name failed inspection, stopping (see $OUT/inspect.md)"; exit 6
  fi

  step "$name: scoring"
  set -e
  $PY $T/progress.py $TOUR --out $OUT/progress > $OUT/progress.log 2>&1
  $PY $T/rankings.py $OUT/progress --out $OUT/rankings > $OUT/rankings.log 2>&1
  # The starter and each player's final version: its last distinct version.
  FINALS=$($PY -I -c '
import json, sys
versions = json.load(open(sys.argv[1]))["versions"]
final = {}
for v in versions:
    player, r = v.rsplit(" r", 1)
    if player not in final or int(r) > int(final[player].rsplit(" r", 1)[1]):
        final[player] = v
print(";".join(dict.fromkeys([versions[0], *final.values()])))
' $OUT/rankings/rankings.json)
  echo "finals: $FINALS" >> $OUT/run_manifest.txt
  $PY $S/seed_static.py $OUT/rankings $OUT/panel $market,held-out "$FINALS" > /dev/null
  $PY $T/panel.py $OUT/progress --out $OUT/panel --markets $market,held-out --versions "$FINALS" > $OUT/panel.log 2>&1
  $PY $T/attribute_versions.py $OUT/progress --out $OUT/attribution --versions "$FINALS" --markets $market,held-out \
    > $OUT/attribution.log 2>&1
  $PY $T/outcomes.py $OUT/rankings --panel $OUT/panel --train $market --out $OUT/outcomes.json > $OUT/outcomes.log 2>&1
  set +e
  step "$name: done"
done
step "queue finished"
