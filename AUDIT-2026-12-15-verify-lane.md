# Audit: web-security-lab, 2026-12-15, verify lane

Node v22.24.0. Clone at `0db5381`. No change to the app: it is the build the
episodes quote, so everything below that would move it is a decision, not a
commit.

## 1. What is this repo for, and who consumes its output

One small shop app, fourteen features, each shipped as a vulnerable and a fixed
build (eight with a naive one), so an episode can run the attack and then the fix
against the same code and the same data.

**Consumers, three, and they want different things:**

1. `Tawffik/finding-checker` starts it per arm with `LAB_MODE` forced and scores
   a learner's finding against it.
2. `gate/` (live-gate) takes a `--lab` checkout and decides whether a finished
   episode may be called finished.
3. The episodes themselves, which quote a build chip.

## 2. What should it produce, and does it today

A runnable lab where every station's attack works on the vulnerable build and is
refused on the fixed one, proved by its own suite. It does:

```
$ node test/run-tests.js | tail -1
146/146 passed
```

The proof transcripts reproduce byte for byte:

```
$ bash scripts/proof-s1-s2.sh > /tmp/s1s2.out 2>&1
$ diff proofs/s1-s2-proof.txt /tmp/s1s2.out | wc -l
0
```

## 3. Defects, with the command that shows each

### 3.1 There is no `/lab/instance` route, and a consumer depends on it

`finding-checker` refuses a finding recorded against another learner's instance
by reading `GET /lab/instance`. The route exists only in
`finding-checker/patches/0001-instance-secret.patch`, which is unapplied here:

```
$ grep -n "lab/instance" server.js
$ node -e "require('http').get('http://127.0.0.1:3000/lab/instance', r => console.log(r.statusCode))"
404
```

**Not fixed:** adding the route moves the frozen build. See the report. Until
then, the anti-collusion property in the checker is off unless someone applies
the patch, which is exactly what its new refusal now says out loud.

### 3.2 The build chip names a commit that does not exist

The README says the episodes show a build chip reading `bd155a05`, and that this
repository is that build plus one safety patch (`LAB_HOST`).

```
$ git cat-file -t bd155a05
fatal: Not a valid object name bd155a05
```

The same is true of `688efd3`, the commit `finding-checker` pins. Only `0db5381`
exists, so neither the episode's chip nor the checker's pin can be resolved
against this history, and nothing in the repo says which commit the app actually
is.

**Not fixed:** which commit is of record is a decision. See 6 for the change that
makes it checkable.

### 3.3 One exit code for "you called me wrong" and "this box cannot check"

`gate/gate.py` returns `3` for a missing `--lab`, for no episodes found, and for
unusable OCR data. The README documents `3` as *bad invocation* and `2` as
*INCOMPLETE - a check could not run at all*. Missing tessdata is the second, and
it is reported as the first:

```
$ python3 gate/gate.py --lab .
the OCR data is not usable: no tessdata directory with ara.traineddata; pass --tessdata or set TESSDATA_PREFIX
...
$ echo $?
3
```

A lane switching on the exit code goes and fixes its arguments, when the fact is
that no check ran and the episode is unverified. The code's own comment says this
is deliberate ("a missing input, not an episode verdict"), which is the point:
the intent is right and the code it returns says something else.

**Not fixed:** the exit contract is read by whatever drives the gate, which is
outside this repo. One-line change, decision needed.

### 3.4 `lab.config.json` is both committed source and runtime state

`src/lab.js` reads and writes `lab.config.json` in the repo root, and the file is
tracked. Any use of the `/lab` panel dirties the working tree, and a checkout
that looks modified may only be a panel click. Cosmetic, but it makes "is this
tree the build?" harder to answer, which is the same question 3.2 fails.

**Not fixed:** moving the state under `data/` changes panel behaviour.

## 4. The verdict boundary

- **Verdict:** `node test/run-tests.js` (the `npm test` script) - its exit code,
  plus the `PASS`/`FAIL` line per check.
- **Record:** those lines, the four transcripts in `proofs/`, and `PROOF.md`,
  which is the document a reader actually reads.
- **Consumer:** a person reading `PROOF.md`, and the CI badge.
- **Does the consumer open the record?** `PROOF.md`'s transcripts are honest -
  they reproduce byte for byte (section 2) - but nothing re-runs that comparison,
  and CI has not executed since 2026-12-07, so today the badge is not a consumer
  at all: it reports a green check over a run that never happened. The README
  says so in its first section, which is the right thing to do and does not fix
  it. Cheapest check: the `diff` in section 2 as one CI step, plus whatever
  restores CI (an account-owner action, not a code change).

## 5. Is the handoff checked

| Handoff | Shape | Checked? |
|---|---|---|
| `finding-checker` -> this lab | `LAB_MODE` forced in the environment, one process per arm | yes on the lab side: the environment wins over the `x-lab-build` header (`src/lab.js`) |
| this lab -> `finding-checker` | `/api/health`, `/lab/outbox` | yes, the checker polls health and reads the outbox for the MFA code |
| this lab -> `finding-checker` | `/lab/instance` | **missing here**, so the consumer's refusal cannot fire (3.1) |
| this lab -> `gate/` | a `--lab` checkout | checked only for the directory existing, not for the build it is (3.2) |
| this lab -> the episodes | the build chip | **unverifiable**: the chip is in no commit |
| this lab -> `PROOF.md` | four scripts and their transcripts | reproducible, not re-checked by anything |

What would silently break: a station whose fixed build stops refusing the attack
while its test keeps passing, because the test only ever ran the arm it was
written for. The suite covers both builds per station (`control [vuln]`,
`attack [fixed]`), so this is well covered; the gap that is not covered is the
one above - the lab cannot say which build it is, so every consumer that wants to
pin it is guessing.

## 6. The one change with the largest effect on output quality

Make the build identity machine-readable: a `GET /lab/build` that returns the
commit it is running, whether the `LAB_HOST` safety patch is present, and the
`LAB_MODE` it was started with, plus one test asserting the README's chip matches
it. Two consumers are blocked on exactly this fact today - the checker prints a
pin that is in no history, and the episode chip names a commit nobody can resolve
- and a single route turns "which build answered?" from a claim into a value the
checker can compare and the gate can refuse on.
