# Proof — stations 1 and 2, both builds

Every line below was produced by running the app in this repo, not written by
hand. Node v22.24.0, Linux, 13 December 2026. The full transcript is
`proofs/s1-s2-proof.txt`; regenerate it with:

```bash
bash scripts/proof-s1-s2.sh
```

The script starts its own server on port 3200 with a throwaway database, so it
does not touch the data in your browser. `x-lab-build: vuln|fixed` chooses which
build answers each request, which is why the control and the attack can sit two
lines apart in one terminal.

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

## The other seven stations

They are built and they are proved, by `npm test`, which runs every control and
every attack against both builds and prints one line each. On this checkout:

```
59/59 passed
```

The stations with the largest findings — s5 (BOLA, BFLA, tenant break) and s7
(SQL injection, SSRF, path traversal) — have their proof pairs written out as
commands in `tasks/s5.md` and `tasks/s7.md`. They are not reproduced here
because the brief was the first two features; the automated run covers them, and
`npm test` is the check that they still hold after any change.
