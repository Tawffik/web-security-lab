# Security Lab — one app, nine features, two builds each

This is the app the series builds. It is a small shop called NileShop, and it
grows one feature per episode. Every feature ships **twice**: a **vulnerable**
build and a **fixed** build. You pick which one answers, so an episode can run
the attack and then the fix against the same code, on the same data, one after
the other.

Nothing here talks to the internet. No accounts, no keys, no analytics, no
telemetry. It runs on your machine and stores its data in a file next to it.

---

## 1. Run it

You need **Node.js 22.5 or newer** (that is where the built-in SQLite landed).
Check with:

```bash
node --version
```

Then, from this folder:

```bash
npm start
```

Open <http://localhost:3000>. That is the whole setup: no `npm install`, no
build step, no database server, no Docker.

The first time it runs it creates `data/default/lab.sqlite` and fills it with
the seed: two tenants, two users, two orders.

### The two accounts

| Who | Email | Password | Tenant | Role | Owns |
|---|---|---|---|---|---|
| Alice | `alice@acme.test` | `alice123` | acme (1) | admin | order **1001** |
| Bob | `bob@globex.test` | `bob123` | globex (2) | user | order **2001** |

Alice has MFA switched on. Bob does not, so any episode that is not about
sign-in can log in with one request.

These passwords are for this lab only. The database lives on your disk and
nothing else ever sees it.

### Where "email" goes

Nowhere. Reset tokens and login codes are written to a **fake inbox** at
<http://localhost:3000/lab/outbox>. That is the stand-in for the user's mailbox,
and it is the reason the lab needs no mail account.

---

## 2. Choose the build

Every feature can answer as `vuln` or `fixed`. Three ways to choose, in order of
precedence:

1. **The lab panel** — <http://localhost:3000/lab>. Flip one feature, reload the
   page, run the same request. The setting is saved in `lab.config.json`.
2. **One request** — send the header `x-lab-build: fixed` (or `vuln`). This is
   how the proof pairs are run in a single terminal:
   ```bash
   curl -i 'http://localhost:3000/go?next=https://evil.example' -H 'x-lab-build: vuln'
   curl -i 'http://localhost:3000/go?next=https://evil.example' -H 'x-lab-build: fixed'
   ```
3. **Two servers, side by side** — for a recording where both builds are on
   screen at once:
   ```bash
   npm run vuln     # http://localhost:3000, every feature vulnerable
   npm run fixed    # http://localhost:3001, every feature fixed
   ```
   Each server gets its own data directory, so the two do not interfere.

To start over with a clean database: `npm run reset`.

---

## 3. Run the proof pairs

```bash
npm test
```

That starts its own server on port 3100 with a throwaway database, then runs
every control and every attack against both builds and prints a PASS/FAIL line
for each. On a clean checkout it prints `59/59 passed`. If a line fails, the
build is broken; the test names the feature and the expectation.

There is also a shell version for the first two features, written as the
commands you would type on camera:

```bash
bash scripts/proof-s1-s2.sh
```

Its output is saved in `proofs/s1-s2-proof.txt`, and `PROOF.md` explains what
each line proves.

---

## 4. The nine features

The order is the order the series adds them. Each one is a file in
`src/features/`, and each one carries its vulnerable and fixed branch next to
each other, with a comment naming the missing check.

| # | Feature | What the episode breaks | Task |
|---|---|---|---|
| s1 | Browser and URL handling | Open redirect, and three URL-parser tricks that beat a naive check | [tasks/s1.md](tasks/s1.md) |
| s2 | JavaScript and client-side | Validation that only exists in the browser: quantity, price | [tasks/s2.md](tasks/s2.md) |
| s3 | HTTP and routing | A routing header that skips the gate; one-request cache poisoning | [tasks/s3.md](tasks/s3.md) |
| s4 | Authentication | An MFA step the server never requires; a reset token that never dies | [tasks/s4.md](tasks/s4.md) |
| s5 | Authorization | BOLA, BFLA, and a tenant report with no tenant filter | [tasks/s5.md](tasks/s5.md) |
| s6 | Business logic | Negative quantity, a skipped payment step, mass assignment | [tasks/s6.md](tasks/s6.md) |
| s7 | API and database | SQL injection, SSRF to an internal service, path traversal | [tasks/s7.md](tasks/s7.md) |
| s8 | Client-side security | Stored XSS, prototype pollution | [tasks/s8.md](tasks/s8.md) |
| s9 | Hunting workflow | What recon finds: robots.txt, a backup, a version header | [tasks/s9.md](tasks/s9.md) |

Each task file is the viewer's copy of the exercise: what to break, the control
that must pass first, the proof pair, and the fix.

---

## 5. How the code is laid out

```
server.js              the whole server: read the request, find the session,
                       hand it to a route. About 200 lines, top to bottom.
src/router.js          method + path matching. Forty lines, no framework.
src/lab.js             which build answers: vuln or fixed, per feature.
src/db.js              the schema and the seed, as plain SQL.
src/util.js            hashing, cookies, HTML escaping, body reading.
src/http.js            response helpers and the one page layout.
src/features/s1..s9.js one feature per file, both builds in it.
public/app.js          the client-side JavaScript (station 2 reads this file).
tasks/                 one exercise per feature.
test/run-tests.js      every proof pair, automated.
scripts/               the shell proof for s1 and s2.
```

Three rules hold everywhere:

- **No magic.** No ORM, no middleware chain, no decorators, no hidden router.
  If a request does something, you can read the line that does it.
- **The check is named.** Every vulnerable branch has a comment saying which
  check is missing, and the fixed branch sits directly below it. The diff
  between the two is the lesson.
- **The data is small enough to hold in your head.** Two tenants, two users,
  three products, two orders. Every attack in the series is proved on those.

---

## 6. What is built and what is not

Built and running: all nine features, each with a vulnerable and a fixed build,
the lab panel, the fake inbox, the seed, and the automated proof pairs
(`npm test` → 59/59).

Not built yet, and named here so it is not mistaken for done:

- **No file upload.** Station 7's episode mentions one; the app has the download
  side (path traversal) and not the upload side.
- **No WebSocket, no GraphQL, no JWT.** They belong to stations 3, 4 and 7 in
  the plan's mapping but this build does not carry them; the sessions are plain
  cookies and the tokens are plain random codes.
- **No real mail, no real OAuth, no external anything.** By design.
- **No persistence of sessions across restarts.** Restarting the server logs
  everyone out; that is deliberate, so the state stays visible.
- **One process, one port.** Nothing here is a production server and none of it
  should be exposed beyond localhost.

---

## 7. If something goes wrong

- `Error: Cannot find module 'node:sqlite'` — your Node is older than 22.5.
  Upgrade Node; there is no package to install.
- `ExperimentalWarning: SQLite is an experimental feature` — expected on Node
  22. It is a warning, not an error.
- `EADDRINUSE` — something already has port 3000. `PORT=3005 npm start`.
- Login says the code is wrong — read the code from
  <http://localhost:3000/lab/outbox>, and use the newest one.
- The lab panel will not change a build — check you did not start with
  `npm run vuln` or `npm run fixed`; those set `LAB_MODE` and override the panel.
