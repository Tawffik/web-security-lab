# Three-episode capture plan: ep7, ep8, ep9

The ep7 plan with two more episodes. **Nothing here is shot.** This is the read that turns
"38 beats" into screens and stills, done row by row for both episodes.

The buckets are the same three ep7's plan uses:

- **A** - an application-produced artifact exists and is capturable (a response, a row, a
  header, a file, a route).
- **B** - comparative: two builds or two stations on screen, and every element has to be
  labelled with which side it belongs to.
- **C** - advice or interpretation with no artifact. Stays a card.

---

## The table

| episode | on screen | target length | still budget |
| --- | --- | --- | --- |
| **ep7** | 21 ambiguous rows, 311.6 s. A 16 rows (254.2 s), A/C 1 (13.3 s), B 1 (17.6 s), C 3 (26.5 s) | **512.692 s measured**, master `fa59923231e81de1d8c0b959cce2e219`, 15,380 frames | **4 new screens.** 14 of the 21 rows already have footage in hand |
| **ep8** | 24 built rows, 617.152 s. A 12 rows (288.111 s), B 6 (182.441 s), C 6 (146.600 s) | **617.152 s measured**, `out/ep8-assembled.mp4` md5 `a0b89cd6591f2c76f55cf53a2dad75f7`, 18,511 frames at 30 fps, 24 rows | **9 in budget** of 11 candidate screens. 5 of the 24 rows are captures and 4 of those are shot; the other 19 are cards, and 11 of them have an artifact to shoot. Two of the 11 serve neither a numbered row nor a claim the episode makes about itself, and stay cards |
| **ep9** | 25 planned rows, 561.82 s on the beat record. A 15 rows (376.75 s), B 2 (43.75 s), C 8 (141.32 s) | **536.559 s**, measured from the episode's audio: 41 segments, speech trimmed at -45 dB with the series' 40 ms margins. No built file exists, so this is the sum of the clips the builder would concatenate | **10 new screens.** 9 of the 25 rows have footage, 4 of those only partial |

**Session total: 23 screens** (ep7 4, ep8 9, ep9 10). The rule that decides membership, in
full, because the narrow version of it was wrong:

> **A screen earns its place if it serves a numbered row, or if it evidences a claim the
> episode makes about itself.** "والفرق سطر واحد" is the episode, so the screen that shows
the single line is evidence for the claim and not decoration.

Two ep8 candidates satisfy neither test and stay cards: the three places (only the element
case was ever measured, and the screen prints no number) and the finding file (prose). ep9
loses none. Not a dozen: ep7's four was low because fourteen of its twenty-one rows were
already shot, and ep8 and ep9 have almost nothing shot.

---

## Two numbers I gave you are wrong, and here they are

**ep8 is 617.152 s, not 533.2 s.** Both figures came from `out/ep8-beats.json`, whose 38
lines sum 533.17 s. But ep8's own built file is 617.152 s, its row timeline
(`out/ep8.timeline.json`, 24 rows) sums to the same 617.152 s, and `out/ep8-split.md`
sums 620.28 s over the same 38 lines. So the beats json is a stale take set, not the
episode. I reported 533.2 s to you twice; it is the wrong number and the file is the
reason.

**ep9's length is settled from its audio, not from a record.** There is no ep9 built file,
and the three records disagree: `out/ep9-split.md` sums 678.4 s over 38 lines;
`out/ep9-beats.json` sums 561.82 s; `out/ep8-ep9-beats.md` (newest, 13:25) gives 25 rows and
298 states summing 490.354 s. So I measured the thing they all describe. The episode's audio
on disk is 41 segments for 38 copy lines (three lines are voiced in two parts: `b2-l1b`,
`b9-l3b`, `b10-l2-b`), every one of the copy's 38 lines has audio and no audio exists without
a copy line. Measured end to end:

| measure | value |
| --- | --- |
| 41 segments, raw WAV duration | 541.478 s |
| speech only, `silencedetect` at -45 dB | 533.279 s |
| speech plus the series' 40 ms margin each side, which is what the builder concatenates | **536.559 s** |

That is the number to shoot to. It sits 25.261 s under the beat record (561.82) and
46.205 s over the newest state list (490.354), and the split's 678.4 s is 141.8 s away - it
describes a take set that is not on disk. Per line the beat record is mostly within two
seconds of its own take, with five lines off by more than three (`b10-l2` +9.2 before its
second part is counted, `b2-l1` -5.7 once it is, `b0-l2` +4.9, `b10-l4` -4.0, `b2-l2` +4.2),
so the record is a different measurement of nearly the same takes rather than a record of a
different set. The bucket seconds in the ep9 table above are still computed on the 561.82
record, because that is the record that partitions into the 25 rows; the target length is
536.559 s.

What would still change it: a stale take. The instrument that caught two in ep7 is
`src/check_row_copy.py`, and it needs a transcript; ep9 has none, and the transcriber is not
installed in this environment. Until a take is checked against its copy line, the 536.559 s
is the length of the audio that exists, not a promise that the audio says the copy.

---

## ep8 row by row: 24 built rows, 617.152 s

Durations are from `out/ep8.timeline.json`, which takes its boundaries from the file.

| row | s | bucket | artifact that exists | what the capture shows | footage now |
| --- | --- | --- | --- | --- | --- |
| ep8-card-target | 12.800 | A | the server on `127.0.0.1:3000` and the users table | listening line, and the count of real users = 0 | none |
| ep8-card-question | 13.200 | C | - | the question | - |
| ep8-card-one-review | 21.367 | B | `vuln_body` / `fixed_body`, the cookie | one review, two builds labelled: element in one, text in the other; the cookie readable or not | none |
| ep8-the-path | 16.277 | A | take `ep8-the-path` | the route line, the POST, the stored review read back on the product page | **shot** |
| ep8-card-three-places | 27.433 | B | `vuln_body` (element case) | the string in element / attribute / handler; the last two are unobserved and must say so | none |
| ep8-b2-l1 | 23.033 | A | take `ep8-assumption` | the template line that places the review, and the stored body | **shot** |
| ep8-b2-l2 | 18.600 | A | take `ep8-assumption` | `Set-Cookie` with no `HttpOnly`, and the cookie read from script | **shot** |
| ep8-card-smell | 15.967 | A | `stored_as_typed: true`, `vuln_body`, the login `Set-Cookie` | the three conditions at once, each on its own screen | none |
| ep8-card-cheap-fixes | 36.133 | B | `lab-csp`, the escaped `fixed_body` | the same page with and without the CSP header, the title changing | measured 19:38, no take |
| ep8-card-reader-one | 17.066 | C | the spec, as a document | the parser's rule | - |
| ep8-card-two-readers | 42.367 | C | - | two readers, both right | - |
| ep8-card-steps-four-five | 28.967 | A | take `ep8-s8-control` | the request/response pair kept as-is, then the control stored and shown in both builds | **partial** (control half shot) |
| ep8-b6-attack-l1 | 18.867 | A | take `ep8-s8-chain` | the element made and the handler run in vuln; text in fixed | **shot** |
| ep8-b6-confirm | 14.533 | A | take `ep8-s8-chain` | the same review read from a clean session | **shot** |
| ep8-card-control-station | 23.867 | B | the chain take's station four | `HttpOnly` on, the script gets nothing, the chain stops | none |
| ep8-card-effect | 25.400 | C/A | the one-line diff | the effect in the shop owner's words (C), then the one line that differs (A) | none |
| ep8-card-what-changed | 31.867 | A | the stored row, the finding file | the row as stored on the server, then the finding written | none |
| ep8-card-date-gaps | 24.600 | C | - | the date and what the fix does not cover | - |
| ep8-card-naive | 24.367 | A | take `ep8-s8-chain` (naive build) | stripping `script` does not see a payload with no script tag | **shot** |
| ep8-card-fix-holds | 35.000 | A | `fixed_body`, CWE 79 / OWASP 5 | escaping on output, and the same request returning text | partial (fixed render shot) |
| ep8-card-variant | 24.874 | B | a review stored before the fix | output escaping stops it, input filtering does not | none |
| ep8-card-other-feature | 47.833 | A | `src/features/s8.js` merge, `PATCH /api/settings` | one user sends `__proto__`, a second user reads `isAdmin: true` | none |
| ep8-card-smells-line-control | 48.767 | B | the recap artifacts | the smells and the checks, with the control pair | partial |
| ep8-card-not-tested | 23.967 | C | - | the gaps, and what is next | - |

Rows needing a capture they do not have: target, one-review, three-places, smell,
cheap-fixes, steps-four-five, control-station, effect, what-changed, variant,
other-feature = **11 candidates**, of which **9 are in the budget**. Three-places and the
finding file stay cards; the one-line diff is in, because it evidences the episode's own
central claim. See the mapping section.

---

## ep9 row by row: 25 planned rows, 561.82 s on the beat record

Row boundaries from `out/ep9-row-notes.tsv`; durations are the row's beats from
`out/ep9-beats.json` (38 beats, all 38 used once, sum 561.82 s).

| row | s | bucket | artifact that exists | what the capture shows | footage now |
| --- | --- | --- | --- | --- | --- |
| ep9-r01 | 13.500 | A | two servers on 3000 and 4000 | both listening, and no user data in either | none |
| ep9-r02 | 26.830 | C | - | the question and the answer as a number | - |
| ep9-r03 | 15.170 | A | take `ep9-hunt-surface` | robots, the backup, the version header, the error page - four requests | **shot** |
| ep9-r04 | 13.330 | A | `lab/hunt` checklist | the eight steps, read once | none |
| ep9-r05 | 22.420 | A | take `ep9-hunt-surface`, take `ep9-two-lines` | the path as the input, and the line that lists the "private" paths | **shot** |
| ep9-r06 | 15.480 | C | - | two readers of one file | - |
| ep9-r07 | 12.820 | A | take `ep9-two-lines` | the backup line and the query over users | **shot** |
| ep9-r08 | 32.750 | A | take `ep9-hunt-surface` | the three artifacts, and the cheapest one to prove | **shot** |
| ep9-r09 | 15.420 | C | - | what would make the surface not worth taking | - |
| ep9-r10 | 10.000 | C | - | the crawler's rule | - |
| ep9-r11 | 19.590 | C | - | the researcher's rule, and that they differ on identity | - |
| ep9-r12 | 24.670 | A | take `ep9-hunt-surface` (404 control) | the pair kept as-is, then a missing path returning 404 | partial |
| ep9-r13 | 13.920 | A | take `ep9-hunt-surface` | five paths named, the backup answering 200 with hashes | **shot** |
| ep9-r14 | 26.330 | B | the two takes | the list and the file naming the same path, one variable at a time | partial |
| ep9-r15 | 24.410 | A | take `ep9-hunt-surface` | the file served, and the header on every response | **shot** |
| ep9-r16 | 20.830 | C | the hash prefix | scrypt with a per-user salt, and what the fix does not cover | - |
| ep9-r17 | 17.420 | B | the s9 build switch | robots emptied, the file still served | none |
| ep9-r18 | 31.590 | A | take `ep9-fix-two-effects` | after the fix: 404, header gone, error logged | partial |
| ep9-r19 | 7.250 | C | - | hiding the map is not closing the door | - |
| ep9-r20 | 36.840 | A | `target/server.js` | sam reads his ticket 200; ada reads the same ticket 200 with the internal note | none |
| ep9-r21 | 62.330 | A | `target/server.js` | search reflected as markup; the login `next` used as it arrives; the invoice cast | none |
| ep9-r22 | 19.250 | A | the error page | an exception returns the file name and the line number | partial |
| ep9-r23 | 38.830 | A | take `ep9-artifact-test` | the repository, then `node test/run-tests.js` printing 110 of 110 | **shot** |
| ep9-r24 | 14.920 | A | take `ep9-two-lines` | the two lines that caused it, and the 404 control in both builds | **shot** |
| ep9-r25 | 25.920 | C | - | what was not tested, and what is next | - |

Rows needing a capture they do not have: two consoles, `lab/hunt`, the pair kept as-is,
robots emptied, the ticket read from a second user, search, login, invoice, the ticket
list filter, the error with file and line = **10 screens**.

---

## Rows that print an application-produced number, and the screen each one depends on

These are the rows the lab-reset rule governs: shot against a reset lab in one pass, the
copy written from that pass, the reset time and the pass recorded in the row file, and a
re-shoot resets and re-shoots the whole set. **Fifteen** rows across the two episodes print
an application-produced number, not seventeen - I said seventeen in my first report and the
list itself only ever held fifteen.

| numbered row | what the number is | the screen it depends on |
| --- | --- | --- |
| ep8-card-target | real users in the database = 0 | ep8-S1 console listening on `127.0.0.1:3000` |
| ep8-card-one-review | element made yes/no, cookie readable yes/no | ep8-S2 two builds labelled, ep8-S4 `document.cookie` |
| ep8-card-smell | the same two, as three conditions at once | ep8-S2, ep8-S4 |
| ep8-card-cheap-fixes | the page title changes or not | ep8-S5 same page with and without the CSP header |
| ep8-card-steps-four-five | `{"stored": true}` | ep8-S9 the control stored, and its row in the database |
| ep8-card-control-station | the script gets nothing | ep8-S7 station four with `HttpOnly` on |
| ep8-card-variant | blocked / not blocked | ep8-S10 a review stored before the fix, read on both fix builds |
| ep8-card-other-feature | `isAdmin: true` for a second user | ep8-S11 `PATCH /api/settings` then the second user's `GET` |
| ep9-r01 | two ports, no user data | ep9-T1 both consoles |
| ep9-r03 / r08 / r13 | 200 on the backup, five paths named, hashes | ep9-T2-T4 (already shot) |
| ep9-r12 | 404 on a missing path | ep9-T5 the pair kept as-is, then the control |
| ep9-r15 | the version header on every response | ep9-T4 (already shot) |
| ep9-r17 | the file still answers after robots is emptied | ep9-T6 |
| ep9-r20 | 200 and 200 on the same ticket | ep9-T7 two sessions |
| ep9-r21 | how many of the four places passed | ep9-T8 to T11 |
| ep9-r22 | the file name and the line number in the error | ep9-T12 |
| ep9-r23 | 110 of 110 | ep9-T13 (already shot) |

### The screens that stay cards, and why

- **ep8-S3, the three places.** The copy claims three positions; only the element case was
  ever measured, and the attribute and handler cases are unobserved. The screen prints no
  application number and evidences no claim the episode makes about itself - the claim here
  is the copy's, and the two positions it needs were never seen. It stays a card, labelled
  as unobserved for those two.
- **ep8-S6, the finding file open.** The row it belongs to (`ep8-card-what-changed`) is
  numbered for its *database* row, which ep8-S9 shoots. The finding document prints prose
  and evidences no claim of its own.

**ep8-S8, the one-line diff, is IN.** It was out under the narrow rule and main put it back:
"والفرق سطر واحد" is the episode, and the screen showing the single line is the evidence for
that claim rather than decoration. That is why the rule above is written with two tests
instead of one.

Everything else on the ep9 side serves a numbered row, so ep9's ten stay.

---

## ep8's 3.5 s: gated on 1.1.91, and it is real

`ep8-card-smells-line-control` was cut out of the master as its own 48.767 s slice (544.418
.. 593.185 s, 1463 frames) and gated on live-gate/1.1.91, sha256 `e3ebc9a5...`, 154,383 B.
Sheet: `out/ep8-slice-smells-line-control.1.1.91.md`.

**`longest` FAIL: longest unchanged picture 3.5 s from 0:25.23 in the slice, which is
9:29.65 to 9:32.65 in the master. Label `live`, target 3.5 s, measured 3.5 s, decided at
30 fps, report resolution 0.25 s.** So the 3.5 s was not an artefact of the old instrument's
limit: on the current one the row holds one live screen unchanged for exactly the bar.

What that changes at 9:29.65: the capture for that state has to change on screen inside
3.5 s - a new line of output, a scroll, the cursor moving - or the row needs one more state
in that span. It does not change any other screen in the budget.

**The conflict it exposes, which is not mine to settle.** The gate calls 3.5 s the
standard's hold bar (`checks.HOLD_BAR_SECONDS`). `out/ep8-split.md` states the series rule
as no unchanging still past twelve seconds. The row passes the twelve-second rule and fails
the gate by zero. Either 3.5 s is the standard and the 12 s line is stale, or this series
needs `--max-frame 12` and the FAIL is an instrument set to a rule the series does not use.

Other checks on the slice: duration PASS (48.767 vs 48.767, -0.000), seam PASS (no cut
inside one row), rowsum equal, edge diagnostic 24 frames per row with the worst right edge at
1456 px of 1920 and none past the safe area. Card checks UNMEASURED because the row reads 0
card frames - the same class as ep7 slices 4 and 5. **One row, not the episode:** ep8 has
never been gated whole on a current instrument, and this sheet must not be read as the
deck's.

---

## OPEN VERIFICATION: ep9 has never been checked to say what it was written to say

This is bigger than the length question. ep9's audio is complete (every copy line has a
take), and its length measures 536.559 s - but no take has been compared against its copy
line. Two stale takes in ep7 read text that was not the copy, and the only instrument that
caught them was the clause screener (`src/check_row_copy.py`), which needs a transcript.

What that costs: `faster_whisper` **1.2.1 is already installed** in this environment, so it
is not a package install. The gate's own `--transcribe-only` path takes `--transcriber` and
`--whisper-model`; the cost is one model fetch plus one pass over 41 segments (541.478 s of
audio), then the screener's clause table per row. That is a run, not a project, and it should
happen before ten screens are shot onto audio nobody has checked.


---

## The session: order, and why one reset is enough

Every build difference these rows need is reached by a switch that is already in the lab,
not by editing it: `x-lab-build: vuln | naive | fixed` on the review and settings routes,
the s9 vuln/fixed mode behind the version header and the backup, and `lab-csp` for the one
row that needs a header added. That is what lets 25 screens be shot in one pass.

Order matters in two places and they are the reason the pass is scripted rather than
improvised:

1. **ep8 stores before it reads.** The payload has to be stored once, then read under
   `vuln`, `naive` and `fixed`, and the pre-fix variant needs a review stored *before* the
   build is switched. So: store, read three ways, then the variant.
2. **ep9 empties robots after it reads.** robots and the backup are read first, then the
   fix is applied and the same two requests are repeated.

Then TicketBox on 4000 last, because its five places are the longest run and they do not
depend on anything the first app does.

ep7 first, because its rows exist and its plan is costed, then ep8, then ep9.

---

## What is not in this table

- **No durations are planned for ep8 or ep9 beyond what the records already hold.** ep8's
  are from its built file; ep9's are from a beat record that disagrees with two others, so
  ep9's seconds move with the take set that gets built.
- **ep9 has no built file**, so its target length is the one cell I cannot fill.
- **ep8's existing build carries an open gate number.** The gate that ran on 1.1.35 and
  1.1.38 recorded `longest FAIL 3.5 s` from 9:29.67 (`ep8-card-smells-line-control`,
  +25.25 s). That instrument's limit was not the 12 s still rule, so the FAIL says what
  that gate measured and nothing about the row's compliance with the still rule. ep8 has
  never been gated on 1.1.81.
- **ep8's rows 14 to 23 are planned from pause-accurate marks**, per
  `out/ep8-ep9-beats.md`: where a sentence carries a beat the voice did not mark, the
  picture boundary sits at the run edge, and four named sentences need a declared beat
  before a picture can land inside a run.
