# Episodes 0 and 1: the records

The record of how ep0 and ep1 of the web security series are cut from this lab. Same rule as the
rest of `series/`: the masters, the row trees and the gate's work directories stay on the
production machine; what is here is what has to survive the machine.

**Audio that exists nowhere else is committed here.** That rule changed on 15 Dec 2026, after it
produced a gap: the takes lived in a temporary directory on one machine, the estate could not name
the machine, and a lane reading an absent directory reported the whole set as lost. So an artefact
that exists nowhere else goes in this repository, at most about 5 MB per file, with a sidecar
naming its source, its splice points and its hashes. The masters stay out because they are large
and derivable from their rows; a take that exists once does not.

## State at 15 December 2026, 21:20

- **ep0 v47: gated on live-gate/1.2.37, FAIL on one check.** Sheet `gate-ep0v47-237d.json`, md5
  `092e928a7396928147939a61a799f221`: 8 pass, 1 fail, 4 not_measured, 1 not_run, 1 review, 4 diagnostic.
  The one fail is DRAWN TEXT, on the four card states that carry no drawn record (named below). The master is
  `web-security-ep0v47.mp4`, 15,865,286 B, md5 `9a7af06a675a209aad5c1529303deeba`, 202.700 s,
  6,081 frames, 30 fps, and it is NOT in git. Checked on the production box 15 Dec 2026: no build
  with that size or that md5 is there. Two builds are, both 202.700 s:
  `web-security-ep0v47-9482c394.mp4`, 14,262,582 B, md5 `599e4aeec442415f1f73df5ad3f25c6a`, and
  `web-security-ep0v47-e2eb9ce9.mp4`, 15,058,864 B, md5 `afa0d2c5c4998d3fef73245865652145`. The
  recorded size and hash name a build that cannot currently be produced, so read them as a label and
  not as provenance; `GAP-ep1-take-set.md` carries the check.
- **Every terminal row in ep0 is a recording, not a still.** Six rows are motion takes whose command
  was run against the lab and whose output was captured as it arrived (ep0-r2, r3, r5, r5-b, r6-b, r7).
  `VERSIONS-ep0.md` carries why: a still of a terminal's final state is not the same picture as the run,
  and the gate caught it as a 16.733 s unchanged picture.
- **ep1 v24: built, not gated, two narration defects open.** `/downloads/web-security-ep1v24.mp4`,
  269.633 s, md5 `50034adc182d7097f05572bf8f82c5de`. Checked on the production box 15 Dec 2026: no mp4
  of 269.633 s is there. The ep1 masters present are v18 (296.333 s), v7 (304.199 s), v5 (290.399 s),
  gatecopy (421.567 s) and ep1-v (214.965 s); whether v24 was never saved or lives in another lane's
  box is not established. The claims check found one CONTRADICTED sentence
  (b13 says the encoded variants were untested; b8a shows the encoded variant tested and 400 on the
  fixed build) and two UNPROVEN pictures (b2's line, b8a's three 400s). The replacement wording is
  written and approved. Both are voiced as of 15 Dec: the b13 sentence is spliced into its row (item 3
  below) and the b2 line is rendered and not yet cut in.
- **Sync: 14 of 14 rows within tolerance**, each anchored on its own clip by waveform match at
  correlation 1.000, +0 ms. The witness file was missing one row entirely and has been re-transcribed
  from the takes in the delivered master.

## What each file is

| file | what it is |
|---|---|
| `timeline-states-ep0v47.json` | the plan: 14 rows, 6,081 frames, every state's boundary in whole frames with the seconds derived, `fps` declared |
| `ep0v47-narration.json` | the words each row's voice says |
| `ep0v47-row-starts.json` | the gate's row-starts sidecar: row, clip, `lead_trim`, the measured onset inside the trimmed clip, the clip's sha256 |
| `ep0v47-line-spans.json` | where each narration line sits in the master |
| `ep0v47-clip-transcript.json` | each row's own audio transcribed, including the two rows re-transcribed tonight |
| `ep0v47-frames-payload.json` | what each card state drew: 67 states (39 card, 27 live, 1 gap), 35 with a drawn record |
| `command-records-1.json` | command-records/1: per command card, the command the run used and the string the renderer painted, with the OCR kept in its own field |
| `ep0v47-still-card-map.json` | each deck still matched to the render that painted it (r>=0.95; 24 at exactly 1.0000) |
| `VERSIONS-ep0.md` | what changed and why, including the voice-placement measurement |
| `ep0-claims-check.md` | every ep0 narration claim against the frames that show it: 15 PROVEN, 6 UNPROVEN, 3 CONTRADICTED |
| `ep1-claims-check.md` | the same for ep1: 7 PROVEN, 2 UNPROVEN, 1 CONTRADICTED |
| `gate-ep0v47-237d.json` | the sheet from the last run, on live-gate/1.2.37, with `plan_source_kind` declared so the baseline caveat prints |

## Open

1. DRAWN TEXT fails on three card states with no drawn record, named in the payload: `ep0-r1-s01` and
   `ep0-r1-s02` (opening stills shot from a version of the card the renderer no longer produces - best
   match 0.07 across 711 renders) and `ep0-r5-s01` (a still that predates the card's current text,
   best 0.319). A fourth, `ep0-r8-s04`, was a bug in the payload builder and not in the plan: ep0-r8's
   four states are a leading gap plus three pictures, and the builder had mapped the three source
   entries from the gap onwards, so the last state was given no picture. Fixed by mapping the sources
   after the gap; the plan is unchanged and r8 declares what the row shows.
2. live-gate/1.2.32 crashes on a schema-legal string `drawn` record (`checks.py`, `_slots_of_line`).
   The changelog says the drawn-text line changed again in 1.2.33 and 1.2.34, so the run waits on a
   gate built from main rather than on a payload reshaped to fit the reader.
3. ep1's two narration takes are rendered and landed in `/downloads/ep01-lines`: the b13
   replacement sentence, 12.960 s, and the b2 line with one clause cut, 8.280 s. The b13 row is
   re-cut with the replacement spliced in, `takes/ep1-b13-row-15dec.flac`, 27.480 s against a
   29.47 s share: share 27.98 s, 1.49 s under the delivered row, 8,089 to 8,044 frames. Nothing has
   to be shot: b13 is a card with a four-step reveal, so the difference is a re-timing of the reveal
   states inside the picture that exists. The sentence is the register re-voice with the restatement
   cut, so javascript is said once; all three builds are named and hashed in the sidecar. A second row
   is rebuilt for the same reason: `ep1r-b9-p2` carried the same contradicted not-tested claim, at
   5.010 s against 6.060 s, `takes/ep1-b9p2-row-15dec.flac`. Both together take the episode from
   269.633 s to 266.59 s, 8,089 to 8,013 frames. ep1's first gate has not run.
4. 32 of ep1's 34 takes, and the text their beats are spoken from, are unaccounted for on the
   production box and in this repository. b10, b13 and the two new takes are in hand, so b13 is
   not blocked. What is missing and what would close it: `GAP-ep1-take-set.md`.

## A measurement worth keeping

The voice arrives 0.34-0.59 s after each row's first frame, and it is the same in v46 and v47 to the
millisecond on every row the two plans share. That offset is the bed's 0.200 s placement plus each
clip's own lead silence (0.14-0.39 s). If it ever needs tightening, trim each clip's lead silence to
a fixed value; changing the bed's offset shifts every row by a constant and preserves the spread.
