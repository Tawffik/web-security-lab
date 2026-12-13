# Proof — every station, both builds

Every line below was produced by running the app in this repo, not written by
hand. Node v22.24.0, Linux, 13 December 2026.

Two transcripts, two scripts, each one starting its own server on a throwaway
database so it never touches the data in your browser:

| Stations | Script | Transcript |
|---|---|---|
| 1 and 2 | `bash scripts/proof-s1-s2.sh` | `proofs/s1-s2-proof.txt` |
| 10 to 13, plus the target | `bash scripts/proof-s10-s13.sh` | `proofs/s10-s13-proof.txt` |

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

=== target attack: next=//evil.example leaves the site
302 Location: //evil.example
```

## Everything else

Every station's control and attack is also asserted by `npm test`, which runs the
whole set against both builds on a throwaway database, plus the target app on
its own port. On this checkout:

```
87/87 passed
```

That is the check that the earlier episodes still hold after any change: if a
line fails, the build is broken, and the line names the station.
