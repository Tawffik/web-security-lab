# The episode gate

One program that decides whether a finished episode is allowed to be called
finished. It takes the mp4, the planned timeline, the narration script and a
checkout of the lab, runs seven checks, prints a verdict per check, and exits
non-zero if any check fails or could not run.

```bash
python3 gate.py --episode ep04.mp4 \
                --timeline ep04.timeline.json \
                --narration ep04.json \
                --lab /path/to/security-lab

python3 gate.py --dir episodes/ --lab /path/to/security-lab   # one table out
```

Exit codes: `0` every check passed, `1` something failed, `2` **INCOMPLETE** (a
check could not run at all, so the episode was not fully checked), `3` bad
invocation (missing lab checkout, no episodes found).

---

## What it needs

| Input | Shape |
|---|---|
| `--episode` | the finished mp4 |
| `--timeline` | optional, and the gate says so when it is missing (see *What was not run*). What the assembler writes: `{"ep","build","port","total_seconds","muxed_seconds","delta_seconds","within_tolerance","beats":[{"id","wav","speech","video","start"}]}`. `rows` with `start`/`seg` is still accepted for the older segment maps, and `lines`, `segments` and a bare list work too. Entry length comes from `video`, then `seg`, then `duration`, then `speech`, then the next entry's start. |
| `--narration` | optional. The script the voice read: `[{"id","text"}]`, or `id<TAB>text`, or a markdown script whose lines carry an id. Joined to the timeline **by id**, then **by the entry's wav filename** (`audio/e5-l01.wav` carries line `e5-l01`). If neither join finds anything, the check says so and names both sets of ids rather than guessing an order. |
| `--lab` | a checkout of the lab the episode quotes, at the build the episode claims |

ffmpeg: works on 4.4 through 8. The gate itself uses only `-ss`, `-frames:v`,
`-vn`, `-ac`, `-ar` and `-c:a`; the fixture builder needs a constant-frame-rate
flag, which is `-fps_mode cfr` on 5.1 and later and `-vsync cfr` before that, and
it feature-detects which one to use (`FFMPEG_FPS_MODE=legacy` forces the old
path, which is how that branch is tested on a newer box).
| `--frames` | optional: the frames JSON (kinds, source paths). Only used as a hint; the frames are the truth, not the metadata |

`--tessdata` points at a directory holding `ara.traineddata` and
`eng.traineddata` (default `/downloads/tessdata`, else `TESSDATA_PREFIX`). If
there is none, the gate stops before any check with a message naming the flag
and exit code 3: it reads as a missing input, not as an episode that failed.
Point it at wherever the data lives on your box, which is not always
`/downloads/tessdata`.

Python packages, both imported at module level by `probe.py`, `sync.py` and
`ocr.py`, so a machine without them stops at import with `ModuleNotFoundError`
before any check runs:

| Package | Version used here |
|---|---|
| `Pillow` | 12.3.0 |
| `numpy` | 2.2.6 |

Binaries that must be on `PATH`: `ffmpeg` and `ffprobe` (frame extraction and
the duration probe), and `tesseract` (4.1.1 here, leptonica 1.82.0).

## The instrument manifest (`--instrument`)

The live check reads pixels, and a terminal drawn as a card looks exactly like a terminal.
On 13 Dec that cost 37 points: ep0v5 scored 60.2% live and 23.2% once the build's own
record of what it drew was applied. So the build hands the gate a manifest, and the gate
reads it:

```json
{"key": "ep0v6",
 "beats": [{"id": "b4", "start": 82.6, "end": 111.2,
            "sources": [{"kind": "take", "from": 82.6, "to": 92.2, "name": "..."},
                        {"kind": "card", "from": 92.2, "to": 101.7, "name": "..."}]}]}
```

The rule is one-directional. A span whose midpoint falls inside a `card` source is a card
whatever the pixels said, and the pixels' answer is kept beside it in the span note. A span
inside a `take` source is judged by the pixels as before. A manifest can demote a drawing
and can never promote one.

**Requirement on the build, not yet met:** `beatspec.mjs` must write `kind` per source at
build time, because it is the only thing that knows which renderer produced each clip. Until
it does, any manifest is labelled by hand and will drift. An episode without a manifest is
measured by pixels alone, and its live figure is an upper bound rather than a measurement.

---

## The seven checks

**1 DURATION.** ffprobe's container duration against `total_seconds`. Fails
above 0.06 s. The tolerance exists because muxing rounds to frames; it is not
a licence to re-time a cut.

Two more things live in this check, both about the plan rather than the file:

- **the port.** A timeline that says `port: 3029` when the lab runs on 3000
  fails, because every command in that episode points at a port the viewer does
  not have.
- **`within_tolerance` is recomputed, not read.** The assembler writes its own
  verdict about its own work; the gate recomputes it from `total_seconds`
  against `muxed_seconds`, and a disagreement fails whatever the field says.
  `delta_seconds` is checked the same way. A check that takes another program's
  word for whether it passed is not a check.

**2 LIVE RATIO.** A frame every 2 seconds, classified into four categories:

| | meaning |
|---|---|
| `live` | the application itself on screen: text starting at the left margin and running into the frame, no series chrome |
| `card` | the TRACE chrome: a hairline rail across the top, a lower third with a rule above it and the amber beat number in it, content inset to the right of a narrow spine |
| `empty` | under a quarter of one percent of the frame carries any ink. Not ambiguous: a defect in the cut, reported as a failure with its timestamp |
| `ambiguous` | the shape is neither and the OCR tie-break cannot place it: a fade, half-drawn chrome, or a frame with nothing recognisable |

Seconds per category, a span list, and a one-line map of the whole episode
(`L` live, `C` card, `E` empty, `?` ambiguous) are printed. **Ambiguous never
counts as live**, and every ambiguous frame is listed with its timestamp and
the reason, so a human rules on it instead of the machine guessing. **Empty
frames fail the check** at any position: a blank screen is a defect in the cut.

Two numbers are printed, one sentence each:

- **live share**, the application on screen over the runtime, against the floor
- **content share**, live plus card over the runtime: how much of the episode is
  anything at all, beside how much of it is the application. A cut that fails on
  too many cards and a cut that fails on too many holes read differently here,
  and the difference decides who fixes what.

The floor is the standard's, one per kind of episode, and `--kind` selects it:

| kind | floor | what the kind is |
|---|---|---|
| `live` (default) | **70 %** | the subject is a terminal or a browser doing the thing |
| `hook` | **33 %** | with its two proofs and a real surface |
| `explainer` | **45 %**, rising to **55 %** when two explainers clear 55 with a measured manifest | capture alternating with cards that explain the capture |

`--min-live` overrides the floor outright. The 45 % this paragraph carried until 13
December was the gate's own number: no document said 45, and it was applied to every
kind, so it passed explainers the standard would fail and failed nothing it should.

**The floor is applied to the lower bound of the live figure, not the midpoint.** The
gate prints both ends - "62.0-66.7 % if every ambiguous state resolved one way" - and
the verdict uses the lower end, so ambiguous picture cannot carry a cut over a floor it
does not clear; when the floor falls inside that band the check fails and says the
verdict turns on it. This governs all three floors.

The explainer's 55 is the format's own obligation rather than a measurement of our
output: a card explains a capture, so cards may not outlast what they explain, which is
cards at most 45 per cent. The 45 is the weakest explainer the estate has delivered,
rounded down, and it is a starting point with a condition on it rather than a standard
that has settled.

Empty is a defect in its own right, not a debit against the ratio. On the
rebuilt Ep 2 the ratio cleared its floor at 86.3 % live and the check still
failed, because 24.5 s in six fades was empty; that is the intended shape of the
verdict and it does not change.

**The classifier is a shape test on the ink, not a colour test on the left
edge, and not a fixed band either.** Both of those mistakes are in the history
of this file, and both were found by a real frame:

- a colour test on the left edge cannot tell a station spine from a terminal's
  own dark edge;
- a fixed "ink in the left 2 %" band measures where the font landed, not where
  the margin is: one Ep 0 terminal starts its text at 2.86 % and scored zero
  ink, so the most live frame in the episode came back ambiguous.

The evidence is tried in this order, and the order matters:

| # | signal | verdict |
|---|---|---|
| 1 | under 0.25 % of the frame carries ink | `empty` |
| 2 | full chrome: rail, a rule above the lower third, amber in the lower third | `card` |
| 3 | a light frame with content spread across it (a rendered page) | `live` |
| 4 | a shell prompt in the left 15 % of the frame | `live` |
| 5 | **two** distinct series marks (TRACE, أثر, EPISODE, الحلقة) across the top rail and the bottom band | `card` |
| 6 | the leftmost text column within 8 % of the width, content spread across the frame | `live` |
| 7 | one piece of hairline chrome with a stage that carries content | `card` |
| 8 | none of the above | `ambiguous` |

Three notes on that order. The prompt is read from the left 15 % only, so the
terminal panel inside a card (it sits in the stage, to the right of the spine)
cannot fake it. The series marks are checked **before** the light-frame rule and
before the margin test, because a section-break card insets its stage to 7.08 %
and a card can hold a large screenshot: the margin alone would call the first
live, and the light page alone would call the second live. And **two** marks are
required, because one OCR hit for "EPISODE" can come out of a browser page's
footer while "EPISODE 0" and "TRACE" together cannot come out of anything but a
card.

Measured on the nine real frames in `tests/real/`:

| frame | leftmost text | ink | rail | amber | verdict |
|---|---|---|---|---|---|
| ep02 live terminal | 0.16 % | 1.83 % | no | 0 | live (prompt) |
| ep02 live terminal 2 | 0.05 % | 1.81 % | no | 0 | live (prompt) |
| ep07 live JSON | 0.26 % | 1.98 % | no | 0 | live (prompt) |
| ep00 live terminal | 2.86 % | 1.05 % | no | 0 | live (prompt) |
| ep00 live terminal 2 | 2.86 % | 0.85 % | no | 0 | live (prompt) |
| ep07 card, beat 01 | 1.88 % | 3.75 % | yes | yes | card (chrome) |
| ep00 card, beat 09 | 1.88 % | 2.56 % | yes | yes | card (chrome) |
| ep00 section-break card | 7.08 % | 2.36 % | no | 0 | card (mark) |
| ep01 browser, login page | - | 7.50 % (light) | no | 0 | live (light page) |
| ep02 empty | - | 0.05 % | no | 0 | empty |

A light frame (a rendered page, a browser window) is read with an inverted ink
mask. OCR runs as a tie-break and, for the section-break variant, as the
deciding signal.

The first sample is at 0.5 s, so a fade up from black at the head is not read as
content.

**3 LONGEST FRAME.** How long the longest single held frame runs, when it
starts, and every frame that runs past the target.

A frame is held while **the picture barely changes**, not while the
classification stays the same. Two consecutive samples are the same held frame
while less than `--hold-change` percent of the picture differs between them
(default 0.3 %, from `probe.HOLD_CHANGE_PCT`, measured on a 160x90 grey copy where a
cell counts as changed above 6 grey levels, from `probe.HOLD_GRID` and
`probe.HOLD_LEVEL`). Until 13 December this paragraph said 0.02 %, 480x270 and 12
levels: three numbers the code had not used for hours, which is the same defect as a
flag that is accepted and ignored. The label is carried for context and decides
nothing.

That distinction is the check. A live run where the terminal is being typed into
is not a held frame, and joining samples by their label used to report 140 s of
typing as one 140 s frame. A live shot that stops moving for half a minute is a
held frame, and the label alone used to wave it through. Two different cards in
a row are two holds, not one, which is why an episode with two 8 s cards no
longer reports a single 16 s frame. A frame at or over **20 s fails the cut**
(`--max-frame`); a frame at or over **12 s** is listed with its timestamp and
length for the cut to fix (`--frame-target`), which is a note and not a failure.

The spans come from the same sampling as the live ratio, every 2 s, so each
duration is accurate to about a second and the report says so rather than
implying frame precision. The report also prints the biggest change inside the
longest hold, so a borderline call is visible instead of implied.

**4 NARRATION SYNC.** The audio is transcribed with faster_whisper, the
transcript is matched against the script line by line, and each line's offset
is measured **on the waveform**, not on the transcript's own clock: whisper's
timestamps drift by 300-800 ms on this material, which is an order of magnitude
coarser than the 40 ms bar, so using them would have made the check theatre.
The measurement is the speech onset found within ±400 ms of the line's mark.

Fails on:
- any offset over **40 ms** (start, middle and end are printed; every line is judged)
- a line whose words do not appear in the transcript at all
- a line whose words appear only *earlier* than the line before it, i.e. it was
  voiced somewhere other than where the timeline puts it
- a line with no speech onset at its mark at all: sync that cannot be measured
  is not sync that passed

**5 LINE NUMBERS.** For every card frame carrying a code gutter: the gutter
digits and the code text beside them are OCR'd at full resolution, the source
path on the card is resolved inside the lab checkout, and the file's own line is
compared with what the card shows. A mismatch reports both numbers and finds
where the text actually lives:

```
src/features/s2.js: card says line 52 = "const total = item.price_cents * quantity;",
the file has "function priceOf(item, quantity) {"; that text is at src/features/s2.js:81
```

A numbered column over **mostly Arabic rows is a list, not a listing**: the
lab's source is Latin, so a code listing cannot be Arabic prose, and the check
does not run on it. That is a property of the data rather than a special case
for one card, and it covers the gate card's four numbered sentences and the
habit tables with the same rule. A numbered column over Latin text is still a
listing and is still checked.

This check runs **only on frames the classifier called a card**. A live terminal
is evidence, not a listing, and its status codes are not line numbers; the
report says so on its summary line. A column also has to look like a gutter
before anything is compared: ascending, no repeats, gaps of five or fewer, every
value inside a file anyone would teach from. `302, 302, 400` fails all three of
those tests, which is why a transcript cannot be read as a listing even when the
classifier is wrong about the frame.

A code card whose source path is not on screen **fails**: a number nobody can
check is not a number that passed.

A gutter digit read as `0` is a failed read, not a line number: a highlight bar,
an episode number in the header band or a stray mark often OCRs as a zero, and a
card claiming line zero is not a defect in the card. What happens to it depends
on what the card established:

- if **at least one row verified** against the file, the unreadable read is a
  **note** in the report and does not fail the check. Five rows compared line by
  line is a pass, and a stray read out of a corner of the frame does not
  overturn it;
- if **nothing verified**, it fails, because that card established nothing.

The difference between "five rows verified and one unreadable" and "no rows
verified" is the whole point of the check, and the report says which one it is.

**6 PLACEHOLDERS.** `undefined`, `[object Object]`, `lorem`, `TODO`, `XXX`,
`NaN`, `null`, and an empty value slot (a label ending in `:` or `=` with
nothing after it), anywhere in the OCR of any card. One documented exemption:
`null` on a card line that the **line-number check has just verified** is the
app's own code. The proof is the same one check 4 makes: a source path on the
card, a gutter number, and that number's line in the lab matching what the card
shows. The exemption is keyed on that proof and on nothing else, so a card with
no resolvable source gets its `null` counted, and a card that says `null` in a
sentence or a table cell still fails even when another line on it was verified.

**7 MIXED SCRIPT.** Every card line mixing Arabic and Latin is listed with its
timestamp, its occurrence count, and the order the scripts run in
(`AR→LAT→AR`). This check never fails and never passes judgement: a machine
judgement of bidi will produce false passes, and a false pass is the one thing
this program must not produce. The run shape is there so a reversed line is
visible to the eye that is checking.

---

## Known shapes that fail by design

These are failures the gate is meant to produce, and each one is a note to the
lane rather than a mystery:

| shape | why it fails | the fix |
|---|---|---|
| a numbered column over Latin text (an English table, a numbered list of code terms) | Latin rows read as a code listing, and there is no source path to verify them against | number the Arabic prose rows, or drop the gutter: a number nobody can check is not a number that passed |
| a code card with no source path on screen | the numbers cannot be checked against the lab | put the path in the card header, as the code panel already does |
| a gutter digit read as `0` on a card where nothing else verified | nothing was established on that card | fix the read or the card; when other rows on the card verified, the same read is only a note |
| a nearly blank frame | under 0.25 % of the frame carries ink | re-cut the hole; the timestamp is in the failure |
| a card showing a single numbered line | checked only when the card names its source, because one number alone is not a gutter | name the source, or show a two-line excerpt |

## What the verdict means

Every check prints what it proves and what it cannot, directly under its
verdict:

```
  LIVE RATIO    PASS    89.1% live, 100.0% content (140.0 s live, 17.1 s card, ...)
                PROVES  the share of the episode that is the running application rather
                        than a card, sampled every 2 s and reported in seconds
                CANNOT  whether a live frame is legible, whether a result on screen has a
                        control beside it, or whether the steps shown add up to a working
                        exploit
```

Those two lines are the point of the report. An episode can pass every check and
still not teach, and the gate cannot see that however it is tuned: it reads the
file, not the lesson. So the verdict is a promise about the checks, not about
the episode, and the lines say which questions a reader still has to answer
themselves.

Across the seven checks the `CANNOT` lines name, among others, three things that
have bitten this series: whether a frame is legible, whether a result on screen
has a control beside it, and whether a claim on screen matches what the frame
shows. A `--dir` run prints the same two statements once under the table.

## What was not run

A check that could not run is never a pass. Without `--timeline` the gate cannot
compare the duration or align the narration, so those two lines say so:

```
  DURATION      SKIPPED no timeline supplied, frame checks only, duration and narration sync not run
  NARRATION SYNC SKIPPED no timeline supplied, frame checks only, duration and narration sync not run
  VERDICT       INCOMPLETE  (not run: DURATION, NARRATION SYNC)
```

The verdict is `INCOMPLETE`, not `PASS`, and the exit code is 2. A directory run
does the same for each episode whose lane has not written a timeline yet, so a
reader never assumes all seven checks ran. Without `--narration` only narration
sync is skipped, and its line says that instead.

## The report

```
ep-good.mp4  tests/fixtures/episodes/ep-good.mp4
  DURATION      PASS    30.000 s file vs 30.000 s plan (+0.000 s); total against muxed +0.000 s, within_tolerance recomputed, not read
                PROVES  the file's duration matches the planned timeline within 0.06 s, and the timeline names the port the lab actually runs on
                CANNOT  whether the cut is any good, whether a beat is missing from it, or whether the episode teaches anything
  LIVE RATIO    PASS    60.0% live, 100.0% content (18.0 s live, 12.0 s card, 0.0 s empty, 0.0 s ambiguous)
                PROVES  the share of the episode that is the running application rather than a card, sampled every 2 s and reported in seconds
                CANNOT  whether a live frame is legible, whether a result on screen has a control beside it, or whether the steps shown add up to a working exploit
                content share 100.0%: live plus card is 30.0 s of 30.0 s; empty is 0.0 s (0.0%)
  LONGEST FRAME PASS    longest frame 6.5 s at 0:00.00 (live hold), under the 15 s limit
                PROVES  how long the longest single held picture runs and when it starts, measured on the picture itself rather than on a label
                CANNOT  whether a held frame is readable, whether a viewer has time to read it, whether a frozen frame is a still left up too long or a live shot where the application did nothing (the two have different fixes), or whether what it holds is worth holding
                no frame runs 12 s or longer; the target is no more than 12 s a frame
                a frame is held while less than 0.02% of the picture changes between samples (measured on a 480x270 grey copy, a cell counting above 12 levels)
                durations come from a frame sample every 2.0 s, so each is accurate to about 1.0 s
  NARRATION SYNC PASS    start +0 ms (g-l01, onset), middle +0 ms (g-l02, onset), end +0 ms (g-l03, onset)
                PROVES  each narration line is voiced where the timeline puts it, within 40 ms, and that its words are in the transcript
                CANNOT  whether the script is correct, whether the voice is intelligible, or whether the words describe what the screen is doing
                timeline shape: beats (3 entries); narration joined 3 by id, 0 by wav name, 0 not at all
  LINE NUMBERS  PASS    3 numbered code rows checked on 1 of 2 card frame(s); live frames are not checked
                PROVES  the line numbers printed in a code card match the lab file at the path the card names
                CANNOT  whether a claim on screen matches what the frame shows, whether the code is correct, or whether it produces the result the card claims
  PLACEHOLDERS  PASS    0 placeholder hit(s)
                PROVES  no undefined, null, NaN, [object Object], lorem, TODO, XXX or empty value appears in the text of any card frame
                CANNOT  whether a claim on screen matches what the frame shows, whether an identifier is real, or whether a number on screen is right
  MIXED SCRIPT  REVIEW  2 distinct card line(s) mix Arabic and Latin (2 occurrence(s)) - for a human to look at
                PROVES  which card lines mix Arabic and Latin, with timestamps, so a human can look at them
                CANNOT  whether the Arabic reads correctly, whether the bidi order on screen is right, or whether the meaning survived the mix
      0:06.50  LAT→AR       src/features/s2.js Wary. JIS PIII Nu An 2» داو‎ قد
      0:18.50  LAT→AR→LAT   EP دم‎ . TRACE - 551
  VERDICT       PASS
      LLLLLLLLLLLLLLLLLLLLCCCCCCCCCCCCCCCCCCCCLLLLLLLLLLLLLLLLLLLCCCCCCCCCCCCCCCCCCCLLLLLLLLLLLLLLLLLL   L=live C=card E=empty ?=ambiguous
      live 0:00.00-0:06.50 (6.5s) | card 0:06.50-0:12.50 (6.0s) | live 0:12.50-0:18.50 (6.0s) | card 0:18.50-0:24.50 (6.0s) | live 0:24.50-0:30.00 (5.5s)
```

`--json out.json` writes every check, every failure with its timestamp, every
sampled frame with its signals, and the whole transcript alignment. That file is
the record; the printed report is the summary.

---

## Tests

```bash
bash tests/run_tests.sh
```

It takes about two minutes. On a box with a short command timeout, run it in two
halves with `GATE_SUITE_PART=1 bash tests/run_tests.sh` and then
`GATE_SUITE_PART=2 bash tests/run_tests.sh` (part 2 reads the JSON part 1 wrote
to `/tmp`).

The suite bootstraps itself from a clean checkout: it installs
`arabic-reshaper` and `python-bidi` (needed by the fixture renderer only, not by
the gate) and downloads the public-domain speech sample the sync fixtures use.

- **Eleven real frames from the series**, in `tests/real/`, classified and
  asserted: three live terminals from Ep 2 and Ep 7, two live terminals from
  Ep 0 whose text starts at 2.86 % of the width (the frames that broke the fixed
  band), the Ep 7 beat-01 card, the Ep 0 beat-09 card with its amber numeral,
  the Ep 0 section-break card with no numeral, no ticks and no hairline, and a
  near-empty frame from Ep 2 that must come back `empty`, and the lab in a real
  Chrome window at 3:01 of the old Ep 1, which must come back `live`, and the
  Ep 0 gate card with its four numbered Arabic sentences, which must come back
  `card` and must not be read as a listing. Every frame that has ever landed in
  the wrong bucket is in that directory. These are frames out of episodes, not drawings, and the shape test
  was derived from measurements on them.
- 57 unit tests: Arabic normalisation, Arabic line matching (present / different
  text / out of order), onset detection on a soft syllable, duration tolerance,
  gutter detection, placeholders, mixed-script shapes, the positional join, and
  the longest-frame thresholds (short, between target and limit, at the limit,
  a blank hold, and no spans at all, which is a failure and not a pass), the
  held-frame measurement on the picture (a moving screen breaks the hold, a
  frozen live shot makes one, real frames and real compression noise sit either
  side of the threshold), and the PROVES / CANNOT lines on every check.
- Two fixture episodes cut the same way the real ones are: TRACE cards rendered
  at 1920x1080 with the series chrome, live terminal and browser frames, real
  speech on the audio track.
  - `ep-good` must PASS and exit 0.
  - `ep-bad` must FAIL every check with the right reason: 100 % cards, a 14.5 s
    frame listed against the 12 s target, a gutter
    that says 52 for the line the file has at 81, a card rendering `undefined`,
    one line 120 ms late, one line never voiced, and a file 0.5 s over its plan.
- A code card with no resolvable source fails rather than passing.
- A directory of episodes produces one table.

---

## Transferred files: the name carries a transfer key, not the md5

Artefacts for this directory arrive with a hash in the filename, for example
`live-gate-1.2.0.tar-5d875fa4.gz`. That `5d875fa4` is a transfer key chosen by
whatever moved the file. It is not the file's md5, and it must never be quoted
as one. Every transfer is stated with its md5 written separately, taken from the
file that landed rather than read off the name. The two are kept apart on the
line, every time.

## The calibration record (`CALIBRATION.md`), due 20 December 2026

Until that record exists, every threshold here is a belief rather than a
measurement, and the report says so in a PROBATION line. What ends the probation
is a record with this shape:

- one row per frame used as evidence, carrying the frame's **sha256**, a
  description of what the frame shows, and the threshold it separates, with the
  value on each side of it;
- the frames themselves live in a store, not in this repository. The row points
  at the store, and the sha256 is how anyone confirms the frame they hold is the
  frame the row measured. Pixels of a client's screen do not go in a public repo;
- a row without a sha256, or a sha256 without the threshold it separates, is not
  evidence and does not end the probation.

## Limits, stated plainly

- **The classifier's thresholds come from nine real frames**, which is still a
  small sample. If a live shot comes back `card` or `ambiguous`, send the frame: the
  numbers in `tests/real/` are the place to add it, and the table above says
  which signal disagreed.
- **Arabic speech is untested end to end.** There is no Arabic speech sample on
  this box, so the transcription path is proven on English speech and the Arabic
  path is proven on hand-built transcripts in the unit tests. The first real
  episode will show whether `--whisper-model small` is good enough on Egyptian
  Arabic; if lines come back as "not voiced" while a human can hear them, raise
  the model to `medium` before touching `--min-match`.
- **Arabic OCR on real frames is unverified.** The fixtures' Arabic is shaped by
  the Python reshaper, not by Chrome, so it OCRs worse than a real TRACE frame
  will. No failure decision depends on Arabic OCR: the failures come from
  digits, Latin code text and tokens, and Arabic only feeds the review list.
- **A 2-second sample can miss a flash.** A live shot shorter than the interval
  can fall between samples. `--sample-every 1` halves that at twice the OCR cost.
- **Runtime.** About 35 s for a 30 s episode. A ten-minute episode is minutes,
  not seconds: whisper on CPU plus one full-resolution OCR pass per distinct
  card.
- **The 45 % floor and the 40 ms bar are decisions.** They are flags because
  they are the standards, not properties of the file.

## live-gate 1.2.2 (13 December 2026)

1.2.2 is canonical. 1.2.1 is its parent; 1.2.0, 1.1.1 and 1.1.0 are history. Package
`live-gate-1.2.2.tar.gz`, gate.py md5 `20234f23`, 1007 lines, 90 unit tests.

- **The lead guard.** `--beatspec <path to beatspec.mjs>` makes the gate read the build's
  `LEAD` and fail sync when it differs from the standard's 0.20 s. The lead is not added to
  the sync reference: the reference is the timeline's declared start, which is what section 7
  defines a row to be, and the ep-good fixture speaks on exactly those starts. A build that
  places a line at start + lead is placing it late, and the gate says so.
- **Requirement, not a suggestion: whatever invokes the gate in production must pass
  `--beatspec`.** Without it the guard does not run and says so in the sync summary, so a
  pipeline that omits the flag skips the guard silently. Ad-hoc runs may omit it; the
  estate's own runner may not.
- **`--transcriber mock:<words.json>` now works.** It had never worked: gate.py called
  `sync.load_mock_words`, which does not exist (`sync.py` defines `load_mock_transcript`), so
  the AttributeError was caught as "transcription failed" and sync reported a verdict instead
  of a cause. Sync can now be verified on a box without whisper.
- **A listed failure now fails the check.** `_sync_check` built its verdict from the aligner's
  failures and the unjoined lines only, so anything else appended to `fails` was printed and
  passed. The verdict now includes them.
