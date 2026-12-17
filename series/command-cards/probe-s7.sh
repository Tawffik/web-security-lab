#!/usr/bin/env bash
set -u
echo "commit $(git rev-parse --short HEAD)  tree $(git rev-parse --short HEAD^{tree})"
rm -rf data/probe-s7 && mkdir -p data/probe-s7
LAB_MODE=vuln  PORT=3811 DATA_DIR=data/probe-s7/v node server.js >/tmp/x1.log 2>&1 &
LAB_MODE=naive PORT=3812 DATA_DIR=data/probe-s7/n node server.js >/tmp/x2.log 2>&1 &
LAB_MODE=fixed PORT=3813 DATA_DIR=data/probe-s7/f node server.js >/tmp/x3.log 2>&1 &
sleep 3
run() { label="$1"; term="$2"; printf '%-30s' "$label"
  for p in 3811 3812 3813; do
    r=$(curl -s --max-time 3 -G "http://127.0.0.1:$p/api/products/search" --data-urlencode "q=$term")
    printf ' | rows=%s %s' "$(printf '%s' "$r" | grep -o '"id":' | wc -l)" \
      "$(printf '%s' "$r" | grep -o '"error": "[^"]*"' | head -1)"
  done; echo; }
run lamp            'lamp'
run zzz             'zzz'
run "quote or 1=1"  "' OR 1=1 --"
run 'double quote'  'x" OR "1"="1'
run "lamp quote"    "lamp'"
run "zzz quote"     "zzz'"
run "zzz or"        "zzz' OR '1'='1"
run "zzz or --"     "zzz' OR '1'='1' --"
run "underscore"   'lamp_'
run "percent"      'lamp%'
echo
echo "the statement built, for the quote payload:"
for p in 3811 3812 3813; do printf '%s: ' "$p"
  curl -s --max-time 3 -G "http://127.0.0.1:$p/api/products/search" --data-urlencode "q=lamp'" \
    | sed -n 's/.*"sql": "\(.*\)",$/\1/p' | head -1; echo; done

echo "--- b14: bob and alice logged in, then the two reads the deck shows"
for p in 3811 3812 3813; do
  curl -s -c /tmp/bob$p.txt -o /dev/null -X POST "http://127.0.0.1:$p/login" -d 'email=bob@globex.test&password=bob123'
  curl -s -c /tmp/alice$p.txt -o /dev/null -X POST "http://127.0.0.1:$p/login" -d 'email=alice@acme.test&password=alice123'
done
for p in 3811 3812 3813; do
  printf '%s alice admin: %s  bob admin: %s  bob order 1001: %s\n' "$p" \
    "$(curl -s -b /tmp/alice$p.txt -o /dev/null -w '%{http_code}' "http://127.0.0.1:$p/api/admin/users")" \
    "$(curl -s -b /tmp/bob$p.txt -o /dev/null -w '%{http_code}' "http://127.0.0.1:$p/api/admin/users")" \
    "$(curl -s -b /tmp/bob$p.txt -o /dev/null -w '%{http_code}' "http://127.0.0.1:$p/api/orders/1001")"
done
echo "--- b14: the body each build returns to alice on the admin list"
for p in 3811 3812 3813; do printf '%s: ' "$p"
  curl -s -b /tmp/alice$p.txt "http://127.0.0.1:$p/api/admin/users" | tr -d '\n' | head -c 180; echo; done

kill %1 %2 %3 2>/dev/null; wait 2>/dev/null
