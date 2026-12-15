# VERSIONS - cards that draw a command the run did not

Created 15 Dec 14:18 for the command audit the parent asked for. A card that shows a different
command from the one that was run is a fact about the deck, so it is recorded here rather than
quietly corrected inside a build.

## How this was measured

- Drawn side: the text the renderer actually emitted. For s1 and s5b that is `drawn.tokens` in
  the frames payload (every painted token with its position, joined into lines by y and spaced
  by x-gaps). For s7 and s14 the payloads carry no drawn records at all, so the frames were
  pulled from the master at each terminal state's midpoint and OCR'd (tesseract 4.1.1,
  eng+ara, psm 6, /downloads/tessdata).
- Recorded side: the script that ran the lab, not a card and not the episode doc -
  `probe-s7.sh` and `probe-s5.sh`, with their port maps (s7: 3811 vuln, 3812 naive, 3813 fixed;
  s5: 4401 vuln, 4402 naive, 4403 fixed).

## The count

    deck   terminal frames   cards drawing a command   distinct commands   exact matches
    s1          35                    0                      -                 -
    s14         14                    0                      -                 -
    s5b          5                    5                      2                 0
    s7          27                   27                     10                 0

**0 of 32 command-drawing cards match the recorded command exactly.**

## The mismatches, drawn against recorded

### s7 - 27 cards, 10 distinct strings

Presentation form, 21 cards (the command is recognisably the same one):

    drawn     $ curl -sG localhost:3812/api/products/search --data-urlencode "q=' OR 1=1 --"
    recorded  curl -s --max-time 3 -G "http://127.0.0.1:$p/api/products/search" --data-urlencode "q=$term"

    Differences: -sG for -s --max-time 3 -G; localhost for http://127.0.0.1; the port written
    literally for $p; the payload inlined for $term. The card would still work if pasted, which
    is what makes it invisible.

Payloads that are not in the run at all, 2 cards:

    drawn     $ curl -sG localhost:3812/api/products/search --data-urlencode 'q=lamp%'
    drawn     $ curl -sG localhost:3812/api/products/search --data-urlencode 'q=lamp_'
    recorded  probe-s7.sh runs: lamp, zzz, ' OR 1=1 --, x" OR "1"="1, lamp', zzz', zzz' OR '1'='1,
              zzz' OR '1'='1' --.  Neither lamp% nor lamp_ is among them.

**Endpoints from another episode's script, 6 cards.** This is the contamination the ep0 finding
describes, and it is the serious one:

    drawn     $ curl -s localhost:3812/api/admin/users -b bob.txt      (3 cards)
    drawn     $ curl -s localhost:3812/api/orders/1001 -b bob.txt      (2 cards)
    recorded  neither endpoint appears in probe-s7.sh. Both appear in probe-s5.sh -
              /api/orders/1001 at :22-23 and /api/admin/users at :29 - which is s5's script,
              against s5's ports 4401/4402/4403.

So s7 has cards showing s5's endpoints, on s7's port, with a `-b <file>` form that neither
script uses. They were not generated from s7's run.

### s5b - 5 cards, 2 distinct strings

    drawn     $ curl -s -b 'sid=bob' localhost:4401/orders/1001
    drawn     $ curl -s -b 'sid=bob' localhost:4401/api/orders/1001
    recorded  curl -s -b /tmp/s5b$p -o /dev/null -w '%{http_code}' "http://127.0.0.1:$p/api/orders/1001"
              curl -s -b /tmp/s5b$p -o /dev/null -w '%{http_code}\n' "http://127.0.0.1:$p/orders/1001"
              (probe-s5.sh :22-23)

    Differences: a literal cookie value 'sid=bob' for a cookie jar file; no -o /dev/null and no
    -w '%{http_code}', so the card shows a request whose whole point in the run was the status
    code it printed; localhost:4401 for http://127.0.0.1:$p. The string 'sid=bob' appears in no
    file in this workspace.

## What is not claimed

No card was changed and nothing was re-rendered. This is the record, not a fix. The drawn text
of s7 and s14 was read from the masters by OCR, so a token the OCR misread would show up here as
a difference; the classes above are all whole-string differences that OCR does not explain, and
the six cross-episode cards are endpoints the s7 run never touched.

## The generator, and what it now measures (15 Dec 14:37)

Two scripts, both in /downloads:

- **gen-command-cards.py** - takes the command from the probe script that ran, substitutes the
  run's own variable values (port and payload), and takes the output from that run's capture.
  With no capture it FAILS and names the row; it has no path that falls back to a document, a
  previous card, or a human.
- **check-command-cards.py** - compares the drawn string to the generated string exactly,
  including whitespace. Its verdicts are PASS, FAIL and NOT_MEASURED, and NOT_MEASURED is never
  a pass. It has a self-test that proves it fires: an identical pair passes, a pair one space
  apart fails.

**A real capture now exists for s7.** I ran probe-s7.sh against the lab tree on disk
(`/tmp/labrun`, a copy) and captured its stdout: `/downloads/s7-capture-15dec.txt`, 18 lines,
three ports, eight payloads. Caveat: that tree has no `.git`, so the run's commit is
unrecorded and the capture says so in its own first line.

Running the pair on s7: **24 cards generated, 0 failed; 27 drawn commands, 0 exact matches.**
The check FAILS, as it should.

Two further facts the generated side exposes:

1. **Every s7 card that names a build calls the wrong port.** probe-s7.sh maps 3811 vuln,
   3812 naive, 3813 fixed. Of the 27 command cards, 12 carry a build label and all 12 call
   `localhost:3812` - the naive build - while 7 of them label themselves "fixed" and 5 "vuln".
   No card calls the build it names.
2. **The card's output is not the run's output.** s7-b13 shows
   `{"rows": [], "build": "fixed"}` for `q=lamp'`. The run at 3812 for that payload returns
   `rows=0 "error": "unrecognized token: ..."` - an SQL error, not an empty result. The card
   turns a failure into a clean empty answer, which is the opposite of what the episode teaches.

## s7: the card set as it stands, and what a rebuild must remove (15 Dec 14:25)

**The 12 build-labelled command cards come off.** Every one of them calls port 3812 - the naive
build per probe-s7.sh - while labelling itself "fixed" (7 cards) or "vuln" (5). Not one calls the
build it names, so the deck's comparison of vuln against fixed was never made. This was found by
generating the cards from the probe script, not by reading them.

They come back only when they are generated from real runs against 3811 and 3813 **on the tree
the episode was measured on** (ef76c52, tree a765ad0). That tree is not held here; the copies on
this box are e5d0f3b and 9ab2f77. So this is a rebuild, not a repair.

The removal a rebuild must perform, recorded rather than done (`/downloads/s7-card-removal.json`):

    frames before        55
    frames removed       18
    frames after         37

    removed  12  build-labelled cards (s7-b7, b9, b13) - call 3812, label vuln or fixed
    removed   6  cross-episode cards (s7-b14) - /api/admin/users and /api/orders/1001, both
                 from probe-s5.sh, never run by probe-s7.sh
    of the 12, 2 also show payloads that appear in no recorded run (q=lamp%, q=lamp_)

The payload on disk is NOT edited and the master still contains all 55 cards. A deck is what its
evidence supports only after a re-render; this is the record of what that re-render must do.

What is left of s7 after the removal is 37 frames with no build comparison, which is a question
for the parent: an episode whose argument was "safe on the fixed build, not on the vulnerable one"
cannot make that argument without the cards that show it.

## s7 is HELD, not repurposed (15 Dec 14:27)

s7's argument is safe-on-the-fixed-build against not-on-the-vulnerable-one, and the comparison
cards are the only cards that make it. With them off, an s7 about the naive build alone is a
different episode with the same name, and a viewer who came for the comparison gets a walkthrough.

So: **s7 is held pending a run on ef76c52 (tree a765ad0), the 18 cards are off, and the episode's
claim is UNPROVED rather than disproved.** It is not rebuilt against a substitute comparison, and
nothing in it is repurposed to keep the title true. That is a schedule cost and it is the right one.

## s5b's five, generated with the output side failing loudly (15 Dec 14:27)

`/downloads/s5b-command-records.json`, schema `command-records/1`, 6 entries (two commands x three
ports, deduplicated from 12). Every one carries the run's own `-w '%{http_code}'` form, with the
port and cookie-jar path substituted at the values the run used:

    curl -s -b /tmp/s5b4401 -o /dev/null -w '%{http_code}' "http://127.0.0.1:4401/api/orders/1001"
    curl -s -b /tmp/s5b4401 -o /dev/null -w '%{http_code}\n' "http://127.0.0.1:4401/orders/1001"

and three ports each: 4401 vuln, 4402 naive, 4403 fixed.

`recorded_output` is null on all six, `match` is null, and `gap` names the reason: no capture was
supplied, and the generator does not fall back to a document or a card. The command side is known;
the output side is missing and says so. A reader can see exactly what is known and what is not.

## The two payloads no run ever sent (15 Dec 14:27)

`/downloads/s7-payload-gaps.json`, schema `command-gaps/1`: s7-b13-19 shows `q=lamp%` and
s7-b13-20 shows `q=lamp_`. probe-s7.sh sends neither, so there is no recorded run and no capture
column for either. They are removed unless a run of that payload is made on the tree the episode
was measured on.

## THE COUNT CHECK, and the two laws it comes from (15 Dec 14:29)

**A generator's own bugs look exactly like a clean result.** The generator's run loop broke after
the first command per label, and the only reason it was caught is that s5b's probe has two
commands and the record had one. A loop that drops an item produces a shorter, tidier, entirely
plausible file.

So it is a check, not a habit: **command-records must carry exactly as many entries as the probe
implies cards for those labels, and a mismatch FAILS naming both counts.** The generator now does
this and exits 4 on a mismatch. It has already earned its keep: the first run reported
"24 entries for 48 expected" on s7, which is how the second command - the literal `q=lamp'`
statement probe, whose output IS in the capture - got back into the records. s7 now reconciles at
27 for 27, s5b at 6 for 6.

**A hand-written command string is the transcription defect in a new file.** This is why the two
payloads no run ever sent (q=lamp%, q=lamp_) get no command string at all: the generator will not
emit a command it cannot source, and typing one to fill the record would recreate the defect the
record exists to prevent.

## The discipline across the rest of the decks (15 Dec 14:30)

`/downloads/terminal-command-audit.json`. Every terminal frame in the four decks, with where the
drawn text came from and how many draw a command:

    deck  frames  terminal  drawn text from                       command cards
    s1      93      35      drawn.tokens in the payload               0
    s5b     78       5      drawn.tokens in the payload               5
    s7      55      27      OCR of the master (no drawn records)     27
    s14     95      14      OCR of the master (no drawn records)      0

s1's 35 terminal frames draw server output, never a command - the only URL-shaped lines are
Arabic sentences quoting a URL. s14's 14 draw server records and tables. So across s1 and s14
there is nothing to generate and nothing to check, and that is a finding with a count behind it
rather than an absence. s5b's five are the b7 cards already in command-records with their output
side failing loudly. s7's 27 are the ones being held.

## The check's verdicts on real input (15 Dec 14:35)

Both decks that draw commands were compared, drawn against generated:

    deck  drawn  generated  exact  verdict
    s7      27       27        0    FAIL
    s5b      5        6        0    FAIL

s7's records now carry 27 entries - 24 search cards plus the 3 statement cards the count check
recovered - and none of the 27 drawn strings equals its recorded twin. s5b's five draw
`-b 'sid=bob' localhost:4401/...` where the run used `-b /tmp/s5b4401 -o /dev/null -w
'%{http_code}' "http://127.0.0.1:4401/..."`.

**There is no real PASS to show, and that is the result, not a gap in the test.** Not one card in
either deck matches its recorded command, so the only PASS this checker has produced is its own
self-test - identical pair passes, one space apart fails. A deck where the check can pass does not
exist yet; it will exist when the cards are generated instead of typed.

## s1 and s14 cannot drift, and that is a positive finding (15 Dec 14:35)

s1's 35 terminal frames and s14's 14 draw server output, records and tables. Neither deck draws a
command on any frame, so there is no command string in either that could disagree with a run.
That is why those two decks are not on the s7 list and do not need command-records: the property
that makes s7 dangerous is absent from them by construction, and it is worth recording as a
property rather than as "no problems found".

## The binding check, the third join key (15 Dec 14:42)

`/downloads/check-bindings.py`, schema `command-bindings/1`. It asks the question no deck currently
answers: which run does this card show?

    {"schema": "command-bindings/1", "deck": "s7",
     "entries": {"s7-s7-b9-14": {"probe": "probe-s7.sh", "label": "lamp quote",
                                 "port": 3813, "capture": "s7-capture-15dec.txt"}}}

Verdicts: PASS when every command card is bound to an existing probe and a capture; FAIL when any
card is unbound, bound to a missing probe, or bound with no capture; NOT_MEASURED when the deck
draws no command card at all, which is a property and never a pass.

Its verdicts today:

    deck  command cards  bound  verdict
    s5b        5            0    FAIL   (all five unbound)
    s7         7 rows       0    FAIL   (all unbound)
    s1         0            -    NOT_MEASURED - draws no command on any of 93 frames
    s14        0            -    NOT_MEASURED - draws no command on any of 95 frames

**Nothing is bound, on any deck, because no deck declares it.** That is the same fact as
`binding_declared: false` in command-records, and it is the reason 32 cards could drift: a card
with no binding can disagree with every run in the estate and no check has anything to compare it
to. The binding is written by the deck's authoring source, never inferred from the drawn string -
inferring it from the card is the circularity this whole day has been about.

### Two limits on the binding check, and one of them is now fixed (15 Dec 15:26)

1. Its command-card count is frame-level where the frames are named by frame id, and row-level where
   it is given a drawn file. The row-level reading (7 rows on s7) is coarser than the frame-level
   one (27 cards); both are true and the table says which it used.
2. Its OCR path needed the frames named by frame id. The first pass named them by row and index, and
   on s7 the check found 3 of 27 by accident - which is why the first table read 7 rows rather than
   27 cards. FIXED: the frames were re-extracted and named `<frame id>.png` after confirming the
   payload and the timeline carry the same 55 states before pairing by index. The check now reports
   **27 command cards, 0 bound** on s7, the same 27 the independent OCR found. s14 by the same
   method: 14 terminal frames, 0 command cards, NOT_MEASURED.

## Does a binding source exist? No. (15 Dec 15:32)

Asked and checked, because the answer decides whether 32 bindings can be wired or whether this is a
finding about how the cards were authored.

- The authoring source **exists**: `spec-s7.json`, 55 frames, and its entries carry exactly two keys,
  `id` and `headline`. The command appears inside the headline as prose ("the request curl -sG
  localhost:3811/... 'q=lamp'"), which is the card's text, not a reference to a run.
- It carries no capture, no probe, no run id, no tree, no measured-at. Nothing in it says which run
  a card shows, and nothing in the estate does either: a search for run_id / capture_id /
  measured_at across every json, tsv and md in the workspace finds them only in gate sheets, never
  in a deck.
- `s7b-mechanism-episode.md` carries a copy of the probe script, not a run of it.

**So 32 command cards across two decks were built with no record of the command being run, and no
artefact anywhere can reconstruct the binding.** That is a content-integrity finding about how the
cards were authored, not a task for this lane. A binding derived from what the card shows would be
the card checking itself.

## The two payload gaps, run provisionally (15 Dec 15:33)

`/downloads/s7-gap-payloads-provisional.json`, schema `provisional-runs/1`. The two payloads no s7
run ever sent were run against the lab copy on this box - **e5d0f3b, NOT the measured tree** - to
answer one question only: are they real LIKE probes?

    payload  rows vuln/naive/fixed   statement built
    lamp%    1 / 1 / 1               LIKE '%lamp%%'  (fixed: parameterised, no statement)
    lamp_    0 / 0 / 0               LIKE '%lamp_%'  (fixed: parameterised, no statement)

Both run cleanly, no error and no broken statement. `lamp%` matches a row on every build including
the fixed one, because a bound parameter still goes through LIKE and `%` stays a wildcard; `lamp_`
matches nothing. So both are legitimate probes worth running on the measured tree, and neither is a
statement-breaker on this one.

The file states in its own header that it is not the episode's tree and its outputs may not be used
as the cards' output.

## Final reconciliation of the day's artefacts (15 Dec 16:26)

Every number VERSIONS.md quotes was checked against the file that holds it:

    s7 command-records entries        27   file 27
    s5b command-records entries        6   file 6
    s7 removal 55 before / 18 off / 37 after   file 55 / 18 / 37
    audit: s7 27, s5b 5, s1 0, s14 0   file 27 / 5 / 0 / 0
    payload gaps                       2   file 2
    s7 records with a captured output 27   file 26 present + 1 EMPTY
    s5b records with an output         0   file 0
    s7 records bound                   0   file 0

One mismatch, and it was worth finding: 26 records carried an output and one carried an empty
string, which read as "missing" when it was **empty**. That one is the fixed build's statement card
- the capture's line for 3813 exists and its value is blank, because the parameterised build
returns no SQL. Records now carry `output_state`: `present`, `empty` or `missing`, so a build that
legitimately returns nothing can never be confused with a run that was never captured.

## s5b's five command cards come off (15 Dec 19:26)

`s5b-card-removal.json`: 78 frames before, 5 removed, 73 after.

The five are s5b-b7-1 to s5b-b7-5. Each draws

    $ curl -s -b 'sid=bob' localhost:4401/orders/1001

where the run used

    curl -s -b /tmp/s5b$p -o /dev/null -w '%{http_code}' "http://127.0.0.1:$p/orders/1001"

A literal cookie value for a cookie-jar file, and the `-w '%{http_code}'` that printed the status
code is dropped - so the card shows a request whose entire point in the run was the number it
printed. s5b was measured on ef76c52, which is not held, so the cards cannot be regenerated from a
run on the right tree, and a card that cannot be generated does not ship.

The command side is already recorded in `s5b-command-records.json` (6 entries, the run's own -w
form, output side named missing). The payload on disk is not edited and the master still contains
all five; this is the removal a rebuild must perform.
