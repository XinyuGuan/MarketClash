#!/bin/zsh
# Short repeats of the C6-C11 pairing (DEVLOG 064): 5 rounds of 50 agent steps, in parallel lanes.
# Usage: run_short_repeats.sh "c12:v1 c15:v1 c18:v2 c21:v2" "c13:v1 c16:v1 c19:v2 c22:v2" ...
# Each argument is a lane whose runs play one after another; the lanes play side by side. Scoring
# starts only after every lane has finished, one run at a time, so that it does not load the CPU
# while bots play under wall-clock limits. Scoring follows run_queue.sh without the panel and the
# attribution, and adds H_v1 as heldout_v1.sh does.
cd "$(git -C "$(dirname "$0")" rev-parse --show-toplevel)" || exit 1
: "${OPENROUTER_API_KEY:?OPENROUTER_API_KEY must be set}"
T=codeclash/arenas/marketclash/tools
PY=.venv/bin/python
WAIT_LIMIT=$((6 * 3600))  # stop a lane if an endpoint stays down this long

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
config() {
  case $1 in
    v1) echo configs/pvp/MarketClash__deepseek-v4-flash__deepseek-v4.1-flash__r5__s50__steps50.yaml ;;
    v2) echo configs/pvp/MarketClash__deepseek-v4-flash__deepseek-v4.1-flash__r5__s50__steps50__v2.yaml ;;
    *) return 1 ;;
  esac
}

play() {  # play one run and inspect it; returns non-zero to stop its lane
  local name=$1 market=$2 OUT=logs/$1 CFG start a b code TOUR
  CFG=$(config $market) || { step "unknown market $market"; return 1; }
  step "$name ($market): waiting for both endpoints"
  start=$(date +%s)
  while true; do
    a=$(probe deepseek/deepseek-v4-flash); b=$(probe deepseek/deepseek-v4.1-flash)
    [ "$a" = 200 ] && [ "$b" = 200 ] && break  # one success is enough: agents retry a call 90 times
    step "$name probe: v4-flash $a, v4.1-flash $b"
    if (( $(date +%s) - start > WAIT_LIMIT )); then step "$name: endpoints down for 6 h, stopping the lane"; return 4; fi
    sleep 300
  done
  if [ -n "$(git status --porcelain)" ]; then step "$name: tree not clean, stopping the lane"; return 2; fi
  if [ -e "$OUT" ]; then step "$OUT exists, stopping the lane"; return 3; fi
  mkdir -p $OUT
  {
    echo "started: $(date -u +%Y-%m-%dT%H:%M:%SZ)"
    echo "commit: $(git rev-parse HEAD)"
    echo "config: $CFG"
    echo "config sha256: $(shasum -a 256 $CFG | cut -d' ' -f1)"
    echo "docker image: $(docker image inspect codeclash/marketclash --format '{{.Id}} created {{.Created}}')"
    echo "openrouter credits before: $(credits)"
    echo "note: short repeat of the C6-C11 pairing in $market, played in parallel lanes (DEVLOG 064)"
  } > $OUT/run_manifest.txt
  step "$name: playing"
  uv run codeclash run $CFG -o $OUT > $OUT/console.log 2>&1
  code=$?
  echo "exit code: $code" >> $OUT/run_manifest.txt
  echo "finished: $(date -u +%Y-%m-%dT%H:%M:%SZ)" >> $OUT/run_manifest.txt
  echo "openrouter credits after: $(credits)" >> $OUT/run_manifest.txt
  if [ $code -ne 0 ]; then step "$name exited with $code, stopping the lane"; return 5; fi
  TOUR=$(ls -d $OUT/PvpTournament.* | head -1)
  if ! $PY $T/inspect_tournament.py $TOUR --out $OUT/inspect.md > $OUT/inspect.txt 2>&1; then
    step "$name failed inspection, stopping the lane (see $OUT/inspect.md)"; return 6
  fi
  touch $OUT/played.ok
  step "$name: played"
}

lane() {
  local spec
  for spec in ${=1}; do
    play ${spec%%:*} ${spec##*:} || return
  done
}

score() {  # the protocol's static outcomes in the training market, H and H_v1
  local name=$1 market=$2 OUT=logs/$1 TOUR FINALS
  TOUR=$(ls -d $OUT/PvpTournament.* | head -1)
  step "$name: scoring"
  $PY $T/progress.py $TOUR --out $OUT/progress > $OUT/progress.log 2>&1 || return 1
  $PY $T/rankings.py $OUT/progress --out $OUT/rankings > $OUT/rankings.log 2>&1 || return 1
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
  $PY $T/outcomes.py $OUT/rankings --train $market --out $OUT/outcomes.json > $OUT/outcomes.log 2>&1 || return 1
  $PY $T/rankings.py $OUT/progress --markets held-out-v1 --out $OUT/rankings-heldout-v1 \
    > $OUT/rankings-heldout-v1.log 2>&1 || return 1
  $PY $T/outcomes.py $OUT/rankings $OUT/rankings-heldout-v1 --train $market --held-out held-out-v1 \
    --out $OUT/outcomes-heldout-v1.json > $OUT/outcomes-heldout-v1.log 2>&1 || return 1
  step "$name: scored"
}

for l in "$@"; do lane "$l" & done
wait
step "all lanes finished"
for l in "$@"; do
  for spec in ${=l}; do
    name=${spec%%:*}
    if [ -e logs/$name/played.ok ]; then score $name ${spec##*:} || step "$name: scoring failed"; fi
  done
done
step "queue finished"
