# Proof — every station, both builds

Every line below was produced by running the app in this repo, not written by
hand. Node v22.24.0, Linux, 13 December 2026.

Two transcripts, two scripts, each one starting its own server on a throwaway
database so it never touches the data in your browser:

| Stations | Script | Transcript |
|---|---|---|
| 1 and 2 | `bash scripts/proof-s1-s2.sh` | `proofs/s1-s2-proof.txt` |
| 10 to 13, plus the target | `bash scripts/proof-s10-s13.sh` | `proofs/s10-s13-proof.txt` |
| the naive builds | `bash scripts/proof-naive.sh` | `proofs/naive-proof.txt` |
| s14, the MCP station | `bash scripts/proof-s14.sh` | `proofs/s14-proof.txt` |

`x-lab-build: vuln|fixed` chooses which build answers each request, which is why
the control and the attack can sit two lines apart in one terminal.

---

## Station 1 — open redirect

**Control first.** `next=/orders` is the app's own path. It must redirect in
both builds, or the "fix" is just an outage.

```
=== s1 control (vulnerable): next=/orders must stay on this site
HTTP/1.1 302 Found
Location: /orders

=== s1 control (fixed): the same, and it must still work
HTTP/1.1 302 Found
Location: /orders
```

**Then the attack.** One parameter, one click, off the site.

```
=== s1 attack (vulnerable): next=https://evil.example/phish
HTTP/1.1 302 Found
Location: https://evil.example/phish

=== s1 attack (fixed): the same request
HTTP/1.1 400 Bad Request
... <h1>Blocked: that is not a path on this site</h1>
```

**Then the three parser tricks.** A check written as
`if (!next.startsWith('http'))` passes all three.

| `next=` | vulnerable | fixed |
|---|---|---|
| `//evil.example` | `302 Location: //evil.example` | `400` |
| `/\evil.example` | `302 Location: /\evil.example` | `400` |
| `%2F%2Fevil.example` | `302 Location: //evil.example` | `400` |

The fix is `safeNext()` in `src/features/s1.js`: single leading slash, no
backslash, and the value has to resolve to this site's own origin.

---

## Station 2 — validation that only lives in the browser

Sign in as bob (he has no MFA, so it is one request). The form is the same in
both builds; only the server changes.

**Control.** A normal order of two lamps at 120.00 each.

```
=== s2 control (vulnerable): quantity 2 of the 12000 cent lamp
HTTP/1.1 201 Created
{ "order_id": 2002, "quantity": 2, "price_cents_used": 12000, "total_cents": 24000, "build": "vuln" }

=== s2 control (fixed): the same order
HTTP/1.1 201 Created
{ "order_id": 2003, "quantity": 2, "total_cents": 24000, "build": "fixed" }
```

Same status, same total. That is the control passing.

**Attack A.** The browser caps the quantity at 5. curl is not the browser.

```
=== s2 attack A (vulnerable): quantity 500, past the browser's cap of 5
HTTP/1.1 201 Created
{ "order_id": 2004, "quantity": 500, "price_cents_used": 12000, "total_cents": 6000000, "build": "vuln" }

=== s2 attack A (fixed): the same request
HTTP/1.1 400 Bad Request
{ "error": "quantity must be a whole number from 1 to 5" }
```

**Attack B.** The price is a field the client fills in, so the client can fill in
a different one.

```
=== s2 attack B (vulnerable): price_cents 100 for a 12000 cent product
HTTP/1.1 201 Created
{ "order_id": 2005, "quantity": 1, "price_cents_used": 100, "total_cents": 100, "build": "vuln" }

=== s2 attack B (fixed): the same request
HTTP/1.1 201 Created
{ "order_id": 2006, "quantity": 1, "total_cents": 12000, "build": "fixed" }
```

The fixed build still returns `201`, because the order is legitimate; it just
ignores the price the client sent and charges the catalogue price. That is the
difference between a fix and a block.

The fix is the fixed branch of `POST /checkout` in `src/features/s2.js`: the
quantity rule is repeated on the server, and `price_cents` is never read.

---

## Stations 10 to 13, and the target app

Same method, run the same way. Regenerate with:

```bash
bash scripts/proof-s10-s13.sh
```

Full transcript in `proofs/s10-s13-proof.txt`.

### s10 — file upload

```
=== s10 control (vulnerable): a normal png
201 {"stored": ".../uploads/photo.png", "url": "/uploads/photo.png", "claimed_type": "image/png"}
=== s10 control (vulnerable): the uploaded file is served inline
200  Content-Type: image/png

=== s10 attack A (vulnerable): an .html upload, served as a page on this origin
201 {"stored": ".../uploads/evil.html", "claimed_type": "text/html"}
200  Content-Type: text/html
<script>alert(document.cookie)</script>

=== s10 attack A (fixed): the extension is refused
400 {"error": "only .png, .jpg, .jpeg, .pdf are accepted"}

=== s10 attack B (vulnerable): filename ../secret.txt writes outside the upload folder
201 {"stored": ".../secret.txt", "url": "/uploads/../secret.txt"}
file exists at the data root: .../secret.txt

=== s10 attack B (fixed): the same filename
400 {"error": "only .png, .jpg, .jpeg, .pdf are accepted"}
```

### s11 — WebSocket

```
=== s11 control (vulnerable): bob subscribes to orders:2001 with the right Origin
101 {"type":"subscribed","channel":"orders:2001","messages":[{"text":"Order 2001: new"},
     {"text":"Ship to: 48 Harbour Road, Alexandria"}]}

=== s11 attack A (vulnerable): the same socket from https://evil.example
status 101 {"type":"subscribed","channel":"orders:2001", ... same order data ...}

=== s11 attack A (fixed): the handshake is refused
status 403

=== s11 attack B (vulnerable): bob subscribes to alice's channel orders:1001
{"type":"subscribed","channel":"orders:1001","messages":[{"text":"Order 1001: paid"},
 {"text":"Ship to: 12 Nile Street, Cairo"}]}

=== s11 attack B (fixed): the channel has an owner
{"type":"error","message":"not your channel"}
```

### s12 — GraphQL

```
=== s12 control (vulnerable): a normal query
200 {"data":{"product":{"name":"Acme Desk Lamp","price_cents":12000}}}

=== s12 attack A (vulnerable): bob asks for alice (user id 1)
200 {"data":{"user":{"email":"alice@acme.test","password_hash":"scrypt$59a67464...a818626"}}}

=== s12 attack A (fixed): the same query
200 {"data":{"user":null}}

=== s12 attack B (vulnerable): the client asks for its own password hash
200 {"data":{"viewer":{"email":"bob@globex.test","password_hash":"scrypt$5ed511ff...96e224f"}}}

=== s12 attack B (fixed): password_hash is not in the shape
200 {"data":{"viewer":{"email":"bob@globex.test"}}}
```

### s13 — JWT

```
=== s13 control (vulnerable): a real token reads its own subject
200 {"claims":{"sub":2,"email":"bob@globex.test","role":"user","exp":...},
     "user":{"id":2,"email":"bob@globex.test"}}

=== s13 attack A (vulnerable): alg none, sub 1 (alice)
200 {"claims":{"sub":1,"email":"alice@acme.test","role":"admin"},
     "user":{"id":1,"email":"alice@acme.test","role":"admin"}}

=== s13 attack A (fixed): the same forged token
401 {"error": "invalid token"}

=== s13 attack B (vulnerable): the signature removed from a real token
200 {"claims":{"sub":2,...},"user":{"id":2,...}}

=== s13 attack B (fixed): the same token
401 {"error": "invalid token"}
```

### The target app (TicketBox, `npm run target`)

```
=== target control: sam reads his own ticket 1
200 <title>Invoice for March is wrong · TicketBox</title>

=== target attack: ada reads sam's ticket 1
200
Internal note: Refund approved by finance, do not mention in public reply.

=== target attack: the search term is reflected as markup
200
<strong><script>alert(1)</script></strong>

=== target control: invoice id 1 downloads
200 Invoice 1: 420.00, paid.

=== target NEGATIVE: the invoice id is cast to a number, so traversal never lands
400 Invoice id must be a whole number.

=== target attack: next=//evil.example leaves the site
302 Location: //evil.example
```

## The fix that fails (the naive build)

Eight stations ship the first patch as a build of its own, so the beat is an
asset and not a live edit. Each line below is the episode's own attack against
the naive patch, and then against the fixed build.

### s1 — refuse destinations that look like a URL

```
GET /go?next=https://evil.example/phish  [naive]  400        <- looks fixed
GET /go?next=//evil.example              [naive]  302 Location: //evil.example
GET /go?next=//evil.example              [fixed]  400
```

### s2 — clamp the quantity, keep the client's price

```
POST /checkout qty=500 price=12000  [naive]  400, quantity must be a whole number from 1 to 5
POST /checkout qty=2   price=100    [naive]  201, "price_cents_used": 100, "total_cents": 200
POST /checkout qty=2   price=100    [fixed]  201, "total_cents": 24000
```

The quantity abuse is refused, so the patch reads as a fix in review. The
second line is the episode's attack: two lamps for 200 cents, because the price
was never the quantity.

### s3 — every method through the gate, still the wrong path

```
POST /staff                       [naive]  403        <- looks fixed
GET /dashboard X-Original-URL: /staff  [naive]  200, <title>Staff area</title>
GET /dashboard X-Original-URL: /staff  [fixed]  200, <title>Dashboard</title>
```

The method half is fixed and the parsing half is not. The gate asks about
`ctx.path`; the router answers on `routePath`.

### s5 — ownership check on the page, not on the API

```
GET /orders/1001      as bob  [naive]  404
GET /api/orders/1001  as bob  [naive]  200, "user_id": 1, "address": "12 Nile Street, Cairo"
GET /api/orders/1001  as bob  [fixed]  404
```

### s7 — escape the quotes

```
GET /api/products/search?q=' OR 1=1 --  [naive]  200, 3 rows
  sql: SELECT id, name, price_cents FROM products WHERE name LIKE '%' OR 1=1 --%'
GET /api/products/search?q=' OR 1=1 --  [fixed]  200, 0 rows
```

### s8 — strip `<script>` tags

```
GET /products/2  [naive]  <img src=x onerror=alert(document.cookie)>
GET /products/2  [fixed]  &lt;img src=x onerror=alert(document.cookie)&gt;
```

### s10 — allowlist the extension, keep the client's name

```
POST /upload filename=../secret.png  [naive]  201, "stored": ".../secret.png", file exists outside the folder
POST /upload filename=evil.html      [naive]  400, the half that was fixed
POST /upload filename=../secret.png  [fixed]  201, stored as 1bafd59c2841.png
```

The fixed s10 line is worth reading twice: the fix does not refuse the file, it
stores it under a name the client did not choose. The input stops being a path.

## s14 — the agent tool surface (MCP)

`POST /mcp`, JSON-RPC 2.0, two tools (`wallet_balance`, `wallet_transfer`). The
session cookie is the identity the rest of the app uses; the vulnerable build
takes the identity from `params.arguments` instead.

```
tools/list [vuln]                     -> wallet_balance asks for user_id
wallet_balance {user_id: 2} as bob    -> 200, balance 1200   (control)
wallet_balance {user_id: 1} as bob    -> 200, balance 4800   (alice's wallet)
wallet_transfer {from_user_id: 1, ...} -> 200, money moves out of alice's wallet
wallet_balance {user_id: 1} as bob    -> 4300 after the transfer, bob 1700

naive: the parameter is gone from the schema
wallet_balance {user_id: 1} as bob    -> 200, still alice   (the schema is not the check)
wallet_transfer {from_user_id: 1, ...} -> 200, the other tool, untouched by the patch

fixed: identity from the session, unknown arguments refused by name
wallet_balance {user_id: 1} as bob    -> -32602 unexpected argument: user_id
wallet_transfer {from_user_id: 1, ...} -> -32602 unexpected argument: from_user_id
wallet_balance {currency: "EGP"}      -> 200, bob's own wallet
```

`scripts/regression-s14.sh` is the same pair as one command: it exits 0 only
when the vulnerable build returns alice's wallet and the fixed build refuses the
argument, so a build where the fix hides (or where the bug is gone from both)
fails the test instead of passing it. `npm test` runs it against the suite's own
server as check 106.

`GET /api/mcp/calls` is the evidence table: `session_user`, `tool`, `args`,
`read_user`. The finding is the row where those two users differ, which is the
server's own record and not a screenshot. The station was built by the MCP lane
and folded into this build unchanged; its task sheet is `tasks/s14.md`.

## The patch pipeline — mitigation and patch, made mechanical

`bash scripts/patch-pipeline.sh --finding <id>` runs seven stages against its own
lab on port 3400 and writes one artefact per run. Full transcripts:
`proofs/pipeline-s5.txt` and `proofs/pipeline-s10.txt`.

### s5 — authorization (route restriction)

```text
  control    200 [application/json; charset=utf-8] {
  attack     200 [application/json; charset=utf-8] {
  actionable: the control passes, the attack works, and the pair is recorded
  one line: CVSS 6.5 medium (CVSS:3.1/AV:N/AC:L/PR:L/UI:N/S:U/C:H/I:N/A:N); requires a signed-in user, returns another tenant's data, no compensating control -> priority HIGH
  attack     403 [application/json; charset=utf-8] {   <- the request that worked
  control    200 [application/json; charset=utf-8] {   <- the right user
  rest       200 [text/html; charset=utf-8] <!doctype html>   <- the rest of the app
  applied    s5: vuln -> fixed, server restarted
  vuln   FAIL (expected FAIL)
  naive  FAIL (expected FAIL)
  fixed  PASS (expected PASS)
  outcome      wrong user: no data
  right user: works
  suite      exit 0
  97/97 passed
  artefact: reports/2026-12-13T01-19-13-s5-bola-order-read.md
```

The mitigation is a role rule on `/api/orders/`: the attack returns 403 while it is on, alice keeps her access, and bob's own order list still loads. It is reverted before the patch, so what the verify stage proves is the code.

### s10 — file upload (content rule)

```text
  control    200 [image/png] �PNG
  attack     200 [text/html] html: upload 201, served 200; traversal: upload 201, on disk true
  actionable: the control passes, the attack works, and the pair is recorded
  one line: CVSS 5.4 medium (CVSS:3.1/AV:N/AC:L/PR:L/UI:R/S:C/C:L/I:L/A:N); reachable without a session, no cross-tenant data in this response, no compensating control -> priority HIGH
  attack     415 [text/plain; charset=utf-8] html: upload 415, served 415; traversal: upload 415, on disk false   <- the request that worked
  control    200 [image/png] �PNG
  <- the right user
  rest       201 [application/json; charset=utf-8] {   <- the rest of the app
  applied    s10: vuln -> fixed, server restarted
  vuln   FAIL (expected FAIL)
  naive  FAIL (expected FAIL)
  fixed  PASS (expected PASS)
  outcome      wrong user: no data
  right user: works
  suite      exit 0
  97/97 passed
  artefact: reports/2026-12-13T01-19-16-s10-upload-class.md
```

The mitigation is two request-filter rules: no markup extensions, and no path separator in a name. Note the naive column: the .html vector is refused there and the traversal still writes, which is exactly why the regression test runs all three builds.

## Everything else

Every station's control and attack is also asserted by `npm test`, which runs the
whole set against both builds on a throwaway database, plus the target app on
its own port. On this checkout:

```
110/110 passed
```

That is the check that the earlier episodes still hold after any change: if a
line fails, the build is broken, and the line names the station.
