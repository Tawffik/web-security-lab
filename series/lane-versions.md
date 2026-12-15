
# VERSIONS

## 15 Dec 2026, 14:32 EET - DRAWN COMMAND vs RECORDED COMMAND (main's check, ep0-class)

Method: for every ep7 card that draws a shell command, OCR of the delivered row file (tesseract, eng,
frames at 0.45 and 0.8 of the row plus a final-frame read) compared against the command recorded in the
take that produced it (takes-ep7-live/<take>/rec.json). ep8 was checked from the renderer's own drawn-text
sidecars (frames8/*.drawn.json, 211 frames) rather than OCR. Sampling is stated because it is a limit:
two frames per row plus the final frame, not every frame.

RESULT: no card in ep7 or ep8 draws the command that was recorded. Four ep7 cards draw a rewritten form of
it. The ep8 cards draw no shell command at all - only method + path summaries - so there is nothing to
compare there.

### ep7-b0-l3-attack
drawn:    $ curl -s -G -H 'x-lab-build: fixed' --data-urlencode "q=' OR 1=1 --" http://localhost:3000/api/products/search | head -12
recorded: curl -s -G --data-urlencode "q=' OR 1=1 --" http://localhost:3000/api/products/search -H 'x-lab-build: fixed' | grep -oE '"rows": .*|"build": "[a-z]+"'
differs:  -H moved from after the URL to before --data-urlencode; pipe target is "head -12", not the grep the run used.

### ep7-b10-l3-counts
drawn:    $ curl -s -G -H 'x-lab-build: fixed' --data-urlencode "q=' OR 1=1 --" http://localhost:3000/api/products/search | grep -c '"id"'
recorded: curl -s -G --data-urlencode "q=' OR 1=1 --" http://localhost:3000/api/products/search -H 'x-lab-build: fixed' | grep -oE '"rows": .*|"build": "[a-z]+"'
differs:  -H moved; the pipe is "grep -c \"id\"" where the run used the grep -oE above. The count on the card is produced by a filter the card does not show.

### ep7-b0-l3-two-requests
drawn:    $ curl -s -G -H 'x-lab-build: vuln' --data-urlencode "q=' OR 1=1 --" |
recorded: curl -s -G --data-urlencode "q=' OR 1=1 --" http://localhost:3000/api/products/search -H 'x-lab-build: vuln' | grep -oE 'LIKE .*|"id": [0-9]+|"name": "[^"]*"'
differs:  the URL is absent from the drawn line entirely (the line ends at the pipe); -H moved; pipe target absent.

### ep7-b1-prepared
drawn:    $ curl -s -H 'x-lab-build: fixed' 'http://localhost:3000/api/products/search?q=1 ... (OCR truncated at the frame edge)
recorded: t1-control / t2-attack pass the query with --data-urlencode, not in the URL
differs:  the drawn form puts the query in the URL; I did not capture the full drawn string, so this one is
          recorded as a partial finding, not a closed one.

Consequence to decide, not fixed here: a viewer who copies any of these three lines runs something the
episode did not run, and the counts on screen come from a different filter than the one drawn.

## 15 Dec 2026, 14:27 EET - METHOD FIXES FROM THE COMMAND CHECK (main, 14:22)

### A DEFECT I DID NOT SHIP, AND WHAT IT NEARLY SAID
My first pass at ep7-b10-l3-counts sampled the frame at 0.6 of the row. At that point the line is
mid-reveal and reads:
    $ curl -s -G -H 'x-lab-build: fixed' --data-urlencode "q=' OR 1=1 --" <cursor>
with the URL not yet drawn, so I nearly logged "the URL is absent from the drawn line" against that card.
The final frame has the URL. The real difference on that card is the pipe, not the URL.
THE RULE, now: a command card is read at its FINAL frame. An earlier frame is a reveal state, not the
card, and any drawn-text check that samples the middle of a row will report reveal states as defects.

### THE -s / -S TOKEN IS NOT_MEASURED, NOT A PASS
The recorded command says -s. The pixel read on the one card I opened says lowercase -s. OCR reads -S on
three of the four. The record wins and the card becomes -s, but the sheet must carry the token as
NOT_MEASURED with the resolution limit named, not as a match.

### WHAT A PASS HERE ACTUALLY RESTS ON
No card in ep7 or ep8 draws a port. The recorded commands all say localhost:3000 and the ep8 timeline
declares port 3000 on all 24 rows, so the port is verified on the EVIDENCE and not on the frame. A pass on
evidence and a pass on pixels are different strengths and the sheet says which one it got.

### ep7 MUST EMIT DRAWN-TEXT SIDECARS
ep8's renderer writes <frame>.drawn.json (211 frames), which is what made the ep8 half of this check exact.
ep7's renderer writes none, so the ep7 half is OCR of delivered row files at two frames per row. A deck
that can only be checked by OCR is a deck whose cards drift again. ep7's card renderer must emit the same
sidecar before the next card is drawn.

### THE FOUR CARDS ARE REGENERATED, NOT REPAIRED
Generator: src/drawn_command.py, which reads the take's own rec.json and collapses the shell continuations
into the one line a card draws. Nothing is typed into a spec. The canonical drawn strings, generated
14:27 from the recorded runs:
  ep7-b0-l3-attack        t2-attack[1]  curl -s -G --data-urlencode "q=' OR 1=1 --" http://localhost:3000/api/products/search -H 'x-lab-build: fixed' | grep -oE '"rows": .*|"build": "[a-z]+"'
  ep7-b0-l3-two-requests  t2-attack[0]  curl -s -G --data-urlencode "q=' OR 1=1 --" http://localhost:3000/api/products/search -H 'x-lab-build: vuln' | grep -oE 'LIKE .*|"id": [0-9]+|"name": "[^"]*"'
  ep7-b10-l3-counts       t2-attack[1]  (the number on this card must come from the drawn pipeline, or the
                                         card shows the count and no command at all - main's rule, 14:22)
  ep7-b1-prepared         unresolved: it draws the query inside the URL where every recorded run passes it
                                         with --data-urlencode; the take it came from is not yet identified.
NOT YET REBUILT. The four row files on disk still draw the hand-written strings recorded above.

## 15 Dec 2026, 14:44 EET - THE COMMAND CHECK WAS RUN AGAINST THE WRONG TAKE (correction)
The four ep7 command cards are crops of REAL captures, not drawn cards. I compared them against
takes-ep7-live/t2-attack, which records the same requests but did not produce these pictures. Against the
take that did - takes/ep7-attack-both - the flag order, the URL and the pipe all match.

  ep7-b10-l3-counts    MATCH, every character, against ep7-attack-both rec.json step 5. The count on the
                       card comes from the pipeline drawn on the card.
  ep7-b0-l3-two-requests  the command is correct and the frame CROPS it mid-token at the right edge,
                       ending at "http:". The URL and the pipe are off-frame. Crop defect, not text.
  ep7-b0-l3-attack     MISMATCH: drawn "| head -12", recorded "| head -8" in all three rec files of that
                       take (rec.json, runA.rec.json, runB.rec.json). No take anywhere records head -12 on
                       this curl; the only head -12 hits are different commands in ep7-session2-files.
  ep7-b1-prepared      unresolved, unchanged.

WHAT I GOT WRONG: "the recorded command" is not one thing. A take carries rec.json, runA.rec.json and
runB.rec.json, they can differ, and the authority for a card is the take that produced its picture.

## 15 Dec 2026, 14:47 EET - head -12 CLOSED, AND THE CROP IS NOW A REFUSAL
### head -12 has no capture
Decoded the raw event streams of all 37 takes on disk and searched the reconstructed screen text for
"head -12". No capture of the products/search curl ever typed it. The only head -12 anywhere is
takes/ep7-session2-files, on unrelated commands. In takes/ep7-attack-both all three records - rec.json,
runA.rec.json, runB.rec.json - say head -8, and runA/runB's event streams type head -8 at t=12.46 s. So the
card ep7-b0-l3-attack is regenerated from that take's step 4, and its original provenance is recorded as
NOT FOUND, not as "corrected to -8". out/ep7-row-provenance.tsv has no row for that card at all.

### the crop guard
src/crop_row.py cropped every capture row at columns 0..72 of an 80-column screen, which is why
ep7-b0-l3-two-requests ends at "http:". It now asks the emulator for its own text at that instant and
refuses any crop narrower than a line inside it. Proved in both directions: the 0..72 crop refuses, the
0..80 crop builds (6 crops, 2.662 s each, audio 15.971 s, picture 16.000 s, delta 0.029). Column range is
CROP_COLS, defaulting to the old 0 72, so every existing invocation keeps its behaviour and any that would
cut a line now fails at build time. The capture at t=14.0 wraps the command onto row 1 as
"alhost:3000/api/products/search | head -8", so full width plus row 1 shows the whole command.

## 15:58 the burst method (terminal-row alignment)

A terminal row is still except while the shell writes; its burst starts and burst lengths are a
timeline fingerprint that survives a geometry change, where pixel comparison does not (the same
events re-rendered at a new geometry drift by 12 frames / 0.4 s on a 48 s take - the hold
default, 1.0 then, 1.4 now). Recovering the cut window by matching bursts, with the offset
confirmed independently by the take's own mark, is how the four ep8 terminal rows were re-cut
at PAD_X 96 without a recorded recipe. src/recut_terminal_row.py.

## 15:58 render.py: the cursor rule now lives in the frame signature

cursor_live() is part of signature(), so the tape ending forces a repaint and the cursor
disappears at end_of_tape + 0.2 s as the rule always said it should. Before this the rule sat
inside draw_frame only and could never fire, because nothing in the signature changed when the
tape ran out. src/render.py.bak-cursor is the pre-fix copy.

## 16:00 the general rule the footer question produced

WHEN A RECORD OF THE PICTURE AND THE PICTURE DISAGREE, THE PICTURE WINS AND THE RECORD IS THE
DEFECT. The four ep7 rows were read through the deck page's markup - which always draws a
footer and falls back to an empty string when no artifact is declared - and the rows were then
described as failing to declare an artifact. The builder that made them has no footer element
at all, and the delivered frames have zero ink in the bottom 95 px. The record was accurate
about a different renderer, and it was believed over the frames it claimed to describe.

Same shape as the rest of the day: the probe that could not see a typed character, the
placeholder detector matching null inside /dev/null, the done-file that existed from minute one,
the count whose field was absent. In each case a summary of the artefact was trusted where the
artefact itself was available and cheap to look at.

## 16:08 a shape check is not an exercised call

out/ep8.frames.json's `drawn` is a plain string; the placeholders check wants a record with a
`tokens` list, and crashes on the string rather than refusing the payload. The payload had been
"verified" by comparing its shape against the loader's expectations: 209 of 209 frames reached
the check. They reached a door that was never opened. Comparing an input's shape to a loader's
expectations proves the input is well-formed and proves nothing about whether the consumer can
consume it - exercise the call, do not inspect the shape.

## 19:25 frames payload v4: drawn is a record, not a string

`drawn` in the frames payload must be the renderer's record ({tokens:[{t, where, ...}]}) because
the placeholders check asks it which slot each word was drawn into; a string there crashes the
check. The records are the page's own per-state files (frames8/rowN-M.drawn.json). The row->rowN
map is per builder, not the deck order. Proved by running gate.frames_meta and
checks._line_provenance on the old and new payloads: the old raises the crash, the new attributes
209 of 209 plan lines with none unattributed.

## 21:25 ep7 row-starts sidecar

sync.load_row_starts requires row, clip (relative to the sidecar), lead_trim and speech to be
numbers on every row; a row without a speech record must be SKIPPED and named, not carried with a
null. Built by src/row_starts_ep7.py into out/ep7.row-starts.json: 16 rows accepted, 12 named as
skipped. Validated by calling the gate's own loader, which refused the first three drafts.
