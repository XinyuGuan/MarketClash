#!/bin/zsh
# Wait until both models' pinned endpoints answer, then launch C7 (DEVLOG 042).
cd "$(git -C "$(dirname "$0")" rev-parse --show-toplevel)" || exit 1
: "${OPENROUTER_API_KEY:?OPENROUTER_API_KEY must be set}"
CFG=configs/pvp/MarketClash__deepseek-v4-flash__deepseek-v4.1-flash__r15__s50__v2.yaml
OUT=logs/c7

probe() {
  curl -s -o /dev/null -w "%{http_code}" https://openrouter.ai/api/v1/chat/completions \
    -H "Authorization: Bearer $OPENROUTER_API_KEY" -H "Content-Type: application/json" \
    -d "{\"model\":\"$1\",\"max_tokens\":1,\"messages\":[{\"role\":\"user\",\"content\":\"hi\"}],\"provider\":{\"only\":[\"deepinfra/fp8\"],\"allow_fallbacks\":false}}"
}
credits() {
  curl -s -H "Authorization: Bearer $OPENROUTER_API_KEY" https://openrouter.ai/api/v1/credits \
    | python3 -I -c 'import json,sys; d=json.load(sys.stdin)["data"]; print("total %.4f used %.4f" % (d["total_credits"], d["total_usage"]))'
}

deadline=$(date -j -f "%Y-%m-%d %H:%M" "$1" +%s) || exit 1  # e.g. "2026-10-28 22:00"
while true; do
  a=$(probe deepseek/deepseek-v4-flash); b=$(probe deepseek/deepseek-v4.1-flash)
  echo "$(date '+%F %T') probe: v4-flash $a, v4.1-flash $b"
  # One success is enough: the agent retries a failed call up to 90 times (codeclash/agents/minisweagent.py).
  [ "$a" = 200 ] && [ "$b" = 200 ] && break
  if [ "$(date +%s)" -gt "$deadline" ]; then echo "$(date '+%F %T') deadline $1 reached, not launching"; exit 1; fi
  sleep 300
done

if [ -n "$(git status --porcelain)" ]; then echo "tree not clean, not launching:"; git status --short; exit 2; fi
if [ -e "$OUT" ]; then echo "$OUT exists, not launching"; exit 3; fi
mkdir -p $OUT
{
  echo "started: $(date -u +%Y-%m-%dT%H:%M:%SZ)"
  echo "commit: $(git rev-parse HEAD)"
  echo "config: $CFG"
  echo "config sha256: $(shasum -a 256 $CFG | cut -d' ' -f1)"
  echo "docker image: $(docker image inspect codeclash/marketclash --format '{{.Id}} created {{.Created}}')"
  echo "openrouter credits before: $(credits)"
  echo "note: second launch of C7, after the first was aborted (DEVLOG 042)"
} | tee $OUT/run_manifest.txt
uv run codeclash run $CFG -o $OUT > $OUT/console.log 2>&1
echo "exit code: $?" >> $OUT/run_manifest.txt
echo "finished: $(date -u +%Y-%m-%dT%H:%M:%SZ)" >> $OUT/run_manifest.txt
echo "openrouter credits after: $(credits)" >> $OUT/run_manifest.txt
tail -3 $OUT/run_manifest.txt
