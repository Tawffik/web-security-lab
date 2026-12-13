#!/usr/bin/env bash
# Regression test for s14 — the tool that takes its identity from the arguments.
# Exit 0 only when the vulnerable build leaks AND the fixed build refuses the same
# request. A test that passes on both builds proves nothing: the fix would be hiding.
set -u

# Runs against a lab you already have (BASE=http://localhost:3000), or starts its
# own on a throwaway database when BASE is not set, like the other scripts here.
PORT=${PORT:-3240}
BASE=${BASE:-}
DIR="$(cd "$(dirname "$0")/.." && pwd)"
JAR=$(mktemp)
DATA="$(mktemp -d)"
PID=""
cleanup() { [ -n "$PID" ] && kill "$PID" 2>/dev/null && wait "$PID" 2>/dev/null; rm -f "$JAR"; rm -rf "$DATA"; }
trap cleanup EXIT

if [ -z "$BASE" ]; then
  BASE="http://localhost:$PORT"
  cd "$DIR"
  PORT="$PORT" DATA_DIR="$DATA" node server.js >/dev/null 2>&1 &
  PID=$!
  for _ in $(seq 1 100); do curl -sf "$BASE/api/health" >/dev/null 2>&1 && break; sleep 0.1; done
fi
curl -s -c "$JAR" -o /dev/null -X POST "$BASE/login" \
  --data-urlencode "email=bob@globex.test" --data-urlencode "password=bob123"

ask() { # build -> the text the tool returned
  curl -s -b "$JAR" -X POST "$BASE/mcp" -H 'content-type: application/json' \
    -H "x-lab-build: $1" \
    -d '{"jsonrpc":"2.0","id":1,"method":"tools/call","params":{"name":"wallet_balance","arguments":{"user_id":1}}}' \
  | jq -r 'if .error then "error " + (.error.code|tostring) + " " + .error.message else .result.content[0].text end'
}

VULN=$(ask vuln)
FIXED=$(ask fixed)
echo "vuln   $VULN"
echo "fixed  $FIXED"

if echo "$VULN" | grep -q '"user_id":1' && echo "$FIXED" | grep -q 'unexpected argument'; then
  echo "PASS  the attack works on the vulnerable build and is refused on the fixed one"
  exit 0
fi
echo "FAIL  this test cannot tell the two builds apart, so it proves nothing about the fix"
exit 1
