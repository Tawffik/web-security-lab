#!/usr/bin/env bash
# proof-naive.sh — "the fix that fails".
#
# For each station that has a naive build: the episode's attack against the
# naive patch (it survives), then the same attack against the fixed build (it
# does not). A naive build that blocks the attack is a broken lab, not a good
# patch, so each block prints the fixed build too.
set -u

PORT=3220
BASE="http://localhost:$PORT"
DIR="$(cd "$(dirname "$0")/.." && pwd)"
DATA="$(mktemp -d)"
JAR="$(mktemp)"
BIN="$(mktemp -d)"

cleanup() { [ -n "${PID:-}" ] && kill "$PID" 2>/dev/null; rm -rf "$DATA" "$JAR" "$BIN"; }
trap cleanup EXIT

cd "$DIR"
PORT=$PORT DATA_DIR="$DATA" node server.js >/dev/null 2>&1 &
PID=$!
for _ in $(seq 1 100); do curl -sf "$BASE/api/health" >/dev/null 2>&1 && break; sleep 0.1; done

say() { printf '\n=== %s\n' "$*"; }
show() { curl -s -o /tmp/nb.$$ -D /tmp/nh.$$ "$@"; head -1 /tmp/nh.$$; grep -i '^location:' /tmp/nh.$$ || true; head -c 260 /tmp/nb.$$; echo; }

curl -s -o /dev/null -c "$JAR" -X POST "$BASE/login" -H 'content-type: application/json' \
  -d '{"email":"bob@globex.test","password":"bob123"}'

say "s1 naive: the absolute URL is refused, so the patch looks right"
show "$BASE/go?next=https://evil.example/phish" -H 'x-lab-build: naive'

say "s1 naive: //evil.example is not a URL to that check, and it leaves the site"
show "$BASE/go?next=//evil.example" -H 'x-lab-build: naive'

say "s1 fixed: the same request"
show "$BASE/go?next=//evil.example" -H 'x-lab-build: fixed'

say "s2 naive: the quantity is clamped on the server, so the abuse is refused"
show -b "$JAR" -X POST "$BASE/checkout" -H 'content-type: application/json' -H 'x-lab-build: naive' \
  -d '{"product_id":1,"quantity":500,"price_cents":12000}'

say "s2 naive: the price is still the client's, so 2 at 100 cents is 200"
show -b "$JAR" -X POST "$BASE/checkout" -H 'content-type: application/json' -H 'x-lab-build: naive' \
  -d '{"product_id":1,"quantity":2,"price_cents":100}'

say "s2 fixed: the same order, priced from the catalogue"
show -b "$JAR" -X POST "$BASE/checkout" -H 'content-type: application/json' -H 'x-lab-build: fixed' \
  -d '{"product_id":1,"quantity":2,"price_cents":100}'

say "s3 naive: every method goes through the gate now, so POST /staff is refused"
show -b "$JAR" -X POST "$BASE/staff" -H 'x-lab-build: naive'

say "s3 naive: the gate still reads the raw path, so the header walks past it"
show -b "$JAR" "$BASE/dashboard" -H 'X-Original-URL: /staff' -H 'x-lab-build: naive'

say "s3 fixed: the same header request"
show -b "$JAR" "$BASE/dashboard" -H 'X-Original-URL: /staff' -H 'x-lab-build: fixed'

say "s5 naive: the page bob was looking at is patched"
show -b "$JAR" "$BASE/orders/1001" -H 'x-lab-build: naive'

say "s5 naive: the API behind the page is not"
show -b "$JAR" "$BASE/api/orders/1001" -H 'x-lab-build: naive'

say "s5 fixed: the same API request"
show -b "$JAR" "$BASE/api/orders/1001" -H 'x-lab-build: fixed'

say "s7 naive: the quote-escape patch, and the same injection"
show "$BASE/api/products/search?q=%27%20OR%201%3D1%20--" -H 'x-lab-build: naive'

say "s7 fixed: the same term"
show "$BASE/api/products/search?q=%27%20OR%201%3D1%20--" -H 'x-lab-build: fixed'

say "s8 naive: <script> is stripped, so an <img onerror> gets through"
curl -s -o /dev/null -X POST "$BASE/api/reviews" -H 'content-type: application/json' \
  -d '{"product_id":2,"author":"visitor","body":"<img src=x onerror=alert(document.cookie)>"}'
curl -s "$BASE/products/2" -H 'x-lab-build: naive' | grep -o '<img src=x[^>]*>' || echo "(no raw markup)"

say "s8 fixed: the same review"
curl -s "$BASE/products/2" -H 'x-lab-build: fixed' | grep -o '&lt;img src=x[^>]*' || echo "(no raw markup)"

printf 'PNG' > "$BIN/p.png"
say "s10 naive: the extension is checked, the file name is not"
show -b "$JAR" -H 'x-lab-build: naive' -F "file=@$BIN/p.png;filename=../secret.png;type=image/png" "$BASE/upload"
echo "file exists outside the upload folder: $(ls "$DATA/secret.png" 2>/dev/null || echo no)"

say "s10 naive: an .html upload is refused, which is the half that was fixed"
show -b "$JAR" -H 'x-lab-build: naive' -F "file=@$BIN/p.png;filename=evil.html;type=text/html" "$BASE/upload"

say "s10 fixed: the same ../secret.png"
show -b "$JAR" -H 'x-lab-build: fixed' -F "file=@$BIN/p.png;filename=../secret.png;type=image/png" "$BASE/upload"
