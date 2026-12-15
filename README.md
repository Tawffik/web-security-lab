# Security Lab — one app, fourteen features, two or three builds each

## CI has not executed since 7 December 2026

Every workflow run in this repository since 2026-12-07T14:24:15Z has been created and then died before a runner picked it up: the jobs report 0 steps, no runner is assigned, and the run's log archive is a 22-byte empty zip. The last run anywhere in this account that actually executed a step is Tawffik/bounty-targets run 47841464557 at 2026-12-07T14:24:15Z, which ran 25 steps on a hosted runner; the next run from the same push, one second later, has an empty archive. The Actions billing endpoint returns 403 for the automation token, so the cause cannot be read from here: an account owner has to check Settings, Billing, Actions. Until that is fixed, a green checkmark in this repository does not mean the code ran.

Cause, measured on 13 December: private repositories drew no runner while a public repository on the same account ran ten steps in the same minute. https://github.com/Tawffik/BugBountyCI/actions/runs/49160189137 (0 steps, no runner) beside https://github.com/Tawffik/hunter-runner-public/actions/runs/49160308861 (ten steps, success). It is the private-repository allowance, not the workflow and not the token.


> **Deliberately vulnerable. Never expose it.** Every station ships a build with
> a real bug in it, on purpose, so the attack can be run against it. Do not put
> this on a network, a shared host or a public URL, and do not deploy it. It is
> meant to run on your own machine and nowhere else.

This is the app the series builds. It is a small shop called NileShop, and it
grows one feature per episode. Every feature ships **twice**: a **vulnerable**
build and a **fixed** build, and you pick which one answers, so an episode can
run the attack and then the fix against the same code, on the same data, one
after the other. Eight of them also ship a **naive** build, the patch a
competent developer writes first, which the episode's attack survives. A second,
deliberately vulnerable app (`target/`, TicketBox) stands in for "an application
that is not his" for the transfer episode.

Nothing here talks to the internet. No accounts, no keys, no analytics, no
telemetry. It runs on your machine and stores its data in a file next to it.

### One patch on top of the recorded build

The build of record is `BUILD` (read it, do not retype it), and
`GET /lab/build` returns it with the `LAB_MODE` the server was started under and
whether the safety patch below is in effect, so a program can compare rather than
trust. `scripts/check-build-stamp.js` fails if the stamp is not a real commit in
this history.

Episodes published before 15 December 2026 carry a chip reading `bd155a05`. That
is not a commit in this history and never was, so it is a label, not a reference;
the videos are not rewritten. From the commit that added `BUILD` the chip is the
stamp, and every consumer agrees on one identity.

This repository is that build plus one safety patch, and nothing else in code:
`server.js` binds `127.0.0.1` unless you ask it not to. The recorded build called
`server.listen(PORT)` with no host, which puts a deliberately vulnerable app on
every interface of whatever machine runs it.

```diff
 const PORT = Number(process.env.PORT || 3000);
+const HOST = process.env.LAB_HOST || '127.0.0.1';
-server.listen(PORT, () => {
+server.listen(PORT, HOST, () => {
```

That is the whole difference. To listen on every interface on purpose,
`LAB_HOST=0.0.0.0 npm start`, on a machine you control and nowhere else.
Everything else here is the recorded build; the documentation has moved on since
it was frozen, and the next freeze picks the documentation up.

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

`npm start` binds `127.0.0.1`, so the lab is reachable from this machine and not
from the network. The one patch on top of the recorded build is what makes that
the default; see above.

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

Every feature can answer as `vuln` or `fixed`, and s1, s2, s3, s5, s7, s8, s10
and s14 can also answer as `naive` — the first patch, the one that looks right in review and
is walked past by the attack. That is the "the fix that fails" beat, as a build
instead of a live edit. Three ways to choose, in order of precedence:

1. **The lab panel** — <http://localhost:3000/lab>. Flip one feature, reload the
   page, run the same request. The setting is saved in `lab.config.json`.
2. **One request** — send the header `x-lab-build: fixed` (or `vuln`, or
   `naive`). This is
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
   LAB_MODE=naive PORT=3002 DATA_DIR=data/naive npm start   # the first patches
   ```
   Each server gets its own data directory, so the two do not interfere.

To start over with a clean database: `npm run reset`.

---

## 3. Run the proof pairs

```bash
npm test
```

That starts its own server on port 3100 with a throwaway database, starts the
target app on 4100, then runs every control and every attack against both builds
and prints a PASS/FAIL line for each, then the total it ran. If a line fails,
the build is broken; the test names the feature and the expectation.

There are also shell versions, written as the commands you would type on camera:

```bash
bash scripts/proof-s1-s2.sh     # stations 1 and 2
bash scripts/proof-s10-s13.sh   # stations 10 to 13, plus the target app
bash scripts/proof-naive.sh     # the fix that fails, on the eight stations that have one
bash scripts/proof-s14.sh       # the agent tool surface (MCP)
bash scripts/regression-s14.sh  # exit 0 only if vuln leaks and fixed refuses
```

Their output is saved in `proofs/`, and `PROOF.md` explains what each line
proves.

---

## 4. The features

The order is the order the series adds them. Stations 1 to 9 are the original
nine; 10 to 14 are the later classes the plan's mapping puts after them. Each one is a file in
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
| s10 | File upload | Filename traversal, and an uploaded .html served as a page | [tasks/s10.md](tasks/s10.md) |
| s11 | WebSocket | No Origin check on the handshake, no owner on the channel | [tasks/s11.md](tasks/s11.md) |
| s12 | GraphQL | Any object by id, and the client picks the fields (password_hash) | [tasks/s12.md](tasks/s12.md) |
| s13 | JWT | `alg: none`, a missing signature accepted, exp never read | [tasks/s13.md](tasks/s13.md) |
| s14 | Agent tool surface (MCP) | A tool that takes its identity from its arguments | [tasks/s14.md](tasks/s14.md) |

Each task file is the viewer's copy of the exercise: what to break, the control
that must pass first, the proof pair, and the fix.

### The fix that fails

Eight stations have a third build. It is not a joke build: it is the patch that
was actually shipped, reproduced exactly, so the episode can show the attack
surviving it and then show the check that holds.

| Station | The first patch | Why the attack survives |
|---|---|---|
| s1 | refuse destinations that look like a URL | `//evil.example` is not a URL to that check |
| s2 | clamp the quantity on the server | the price is still the field the client sends |
| s3 | check the role for every method | the gate still reads the raw path, not the routed one |
| s5 | ownership check on the page in the report | the API behind the page still serves the row |
| s7 | escape the quotes | it escapes the double quote, the string is single-quoted |
| s8 | strip `<script>` tags | `<img onerror>` never needed a script tag |
| s10 | allowlist the extension | the client's file name is still the path |
| s14 | drop the `user_id` parameter from the tool's schema | the schema is documentation for the model, not validation of the request |

`bash scripts/proof-naive.sh` prints each one, attack and fix side by side.

### The third-party target

`npm run target` starts **TicketBox** on <http://127.0.0.1:4000>: a small
support-ticket app with three of the same classes in a different shape. It is
original code written for this lab, it is deliberately vulnerable, it binds to
`127.0.0.1` only, and it is not a copy of or a client for any real product or
host. The exercise is in [tasks/transfer.md](tasks/transfer.md); the fixes are in
that task sheet as diffs, not in the target's source, because the point is to
hunt an app that is not yours.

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
src/features/s1..s14.js one feature per file, both builds in it.
src/mitigations.js     the edge control layer the pipeline turns on and off.
mitigations.json       the rules it writes. Empty by default.
target/server.js       TicketBox, the deliberately vulnerable third-party app.
                       A separate program: it does not import from src/.
public/app.js          the client-side JavaScript (station 2 reads this file).
tasks/                 one exercise per feature.
test/run-tests.js      the proof pairs for stations 1 to 9, automated.
test/checks-extra.js   stations 10 to 13 and the target app.
test/ws-client.js      a WebSocket client, hand-rolled, for station 11.
test/pipeline/         the per-finding regression test the pipeline runs.
findings/              one module per finding: metadata, control, attack, evidence.
patches/               the before/after hunks and the assumption that changed.
reports/               the artefact of each pipeline run.
scripts/               the shell proofs, and the pipeline itself.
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

## 6. The patch pipeline

The lab has both builds. The pipeline is what turns a finding into the sequence a
real team runs: triage it, score it, stop it, fix it, test it, verify it, and
check nothing else broke.

```bash
bash scripts/patch-pipeline.sh --finding s5-bola-order-read
bash scripts/patch-pipeline.sh --finding s10-upload-class
```

It starts its own lab on port 3400 with a throwaway database, runs seven stages,
writes one artefact to `reports/`, and **exits non-zero if any stage fails**.

| Stage | What it does |
|---|---|
| 1 Triage | the finding's class, CWE and OWASP, then every piece of evidence checked against the real responses. A missing piece means "not actionable yet". |
| 2 Severity | CVSS v3.1 base score computed from the vector, then exposure factors measured by request: reachable without a session, signed-in user, another tenant's data, compensating control. One line, with the arithmetic shown. |
| 3 Mitigation | a control in `mitigations.json` — role restriction, dropped route, disabled feature, or a request-filter rule. Demonstrated, then reverted: the bug is still in the code when this stage ends. |
| 4 Patch | the real fix, as a diff, checked against the code so the patch file cannot drift, then applied and the server restarted. |
| 5 Test | `test/pipeline/run-finding.js` against `vuln`, `naive` and `fixed`. It must fail on the first two and pass on the third, so a patch that only hides one vector cannot satisfy it. |
| 6 Verify | the original request and its control, re-run against the patched build: wrong user gets nothing, right user still works. |
| 7 Regression | the whole suite, all fourteen stations. |

The difference the pipeline makes mechanical:

- **A mitigation stops the attack and leaves the bug in place.** It is reversible,
  it is not a fix, and the run reverts it before the patch stage so that the
  verification is about the code and not the rule.
- **A patch removes the bug.** It has a diff, an assumption that changed, and a
  test that fails without it.

Two findings are wired end to end, chosen for contrast:

| Finding | Station | Mitigation shape | Why this pair |
|---|---|---|---|
| `s5-bola-order-read` | s5 authorization | a **route restriction** (the API is admins-only for an hour) | the control is a policy, and the patch is one condition in a WHERE clause |
| `s10-upload-class` | s10 file upload | a **content rule** (no markup extensions, no path separators in a name) | the control is at the edge, and the patch changes what the server stores and serves |

`mitigations.json` is empty by default. A lab with a permanent WAF would hide the
bugs it exists to teach, so the pipeline writes a rule, proves it, and takes it
away again.

After a successful run the station stays on its fixed build — that is what
"patched" means here — and the lab panel puts it back to vulnerable in one
click.

## 7. What is built and what is not

Built and running: fourteen features, each with a vulnerable and a fixed build,
eight with a naive build as well, the lab panel, the fake inbox, the seed, the
third-party target (three sinks that carry, one that does not), and the
automated proof pairs (`npm test`).

Not built yet, and named here so it is not mistaken for done:

- **No CSRF lab, no OAuth lab, no rate limiting, no CSP/security headers lab.**
  CSRF is named in the plan's mapping under station 8; the app has no
  cross-site form flow of its own, and a SameSite cookie makes the demo flat.
- **No deserialization, SSTI, request smuggling, cache deception, NoSQL, command
  injection, XXE.** They are in the plan's class list but not in this build. The
  shapes are close to s7 and s10; each would be a new station file.
- **The MCP station is the JSON-RPC `tools/call` path only.** No resources, no
  prompts, no SSE, no streamable HTTP, and no LLM inside the app: the model is
  outside, and the station is about what the tool trusts when it is called.
- **The pipeline is wired on two findings, not fourteen.** s5 and s10 are end to
  end; the other eleven have no finding module yet, so `--finding` will not find
  them. Each new one is a `findings/<id>.js` module plus a `patches/<station>/`
  folder, and the pipeline needs no changes.
- **A naive build only where the beat exists.** On the other six stations,
  asking for `naive` gives you the vulnerable build; there is no in-between
  patch worth staging for them.
- **No real mail, no real OAuth, no external anything.** By design: nothing
  leaves the machine.
- **Sessions live in memory.** Restarting logs everyone out, deliberately, so the
  state stays visible.
- **One process per app.** The lab and the target are separate programs on
  separate ports, and neither is a production server.

---

### Known defect: the wallet tool's amount is cents in and pounds out

Found on 13 December while shooting the station 14 take, and not fixed because
eight lanes hold this tree and a unit change plus a test change is a
redistribution.

`src/features/s14.js` line 159 reads `amount` from the tool's arguments and
lines 163 and 164 subtract it straight from `balance_cents`, so the request is
in cents. Line 166 answers with `amount: money(amount)`, and `money` at line 119
divides by 100, so the response is in pounds. `wallet_balance` also answers in
pounds, from `money(row.balance_cents)`.

Measured on a fresh seed, bob's wallet at 120000 cents:

| amount sent | response amount | balance before | balance after | arithmetic |
|---|---|---|---|---|
| 100 | 1 | 1200 | 1199 | 120000 - 100 = 119900 |
| 10000 | 100 | 1200 | 1100 | 120000 - 10000 = 110000 |
| 30000 | 300 | 1200 | 900 | 120000 - 30000 = 90000 |

No single request makes the three numbers agree in one unit, because the
balance tool can only answer in pounds. The suite already blesses cents on the
way in: `test/checks-extra.js` line 311 sends `amount: 1000` and line 313
asserts `afterMove === beforeMove - 10`. So the field that disagrees is the
response's, and the fix belongs in a commit that changes line 166 and the check
that reads it together.

## 8. If something goes wrong

- `Error: Cannot find module 'node:sqlite'` — your Node is older than 22.5.
  Upgrade Node; there is no package to install.
- `ExperimentalWarning: SQLite is an experimental feature` — expected on Node
  22. It is a warning, not an error.
- `EADDRINUSE` — something already has port 3000. `PORT=3005 npm start`.
- Login says the code is wrong — read the code from
  <http://localhost:3000/lab/outbox>, and use the newest one.
- The lab panel will not change a build — check you did not start with
  `npm run vuln` or `npm run fixed`; those set `LAB_MODE` and override the panel.
- The WebSocket demo does nothing — the `Origin` check in the fixed build only
  accepts `localhost` and `127.0.0.1` on the port the server was started with.
- Uploads land in `data/<run>/uploads`. `npm run reset` clears them with the
  rest of the data.
