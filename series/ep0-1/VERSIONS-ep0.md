# VERSIONS

Changes that alter what a build contains or how it is derived, one entry per change, newest last. This file did not exist before 15 Dec 2026 14:08; this is its first entry, so there is no earlier history here to read.

## v47 (ep0) — 15 Dec 2026

**Declared in frames, seconds derived.** v46 carried three rows whose first state began one frame before its row: ep0-r2-b by 0.034 s, ep0-r6-b by 0.033 s, ep0-r7 by 0.034 s. One frame at 30 fps is 33.37 ms, so all three are the same defect: state boundaries were declared in seconds and converted to frames per state, instead of the row and its states being laid out in frames with the seconds derived from them. Three hand-patched constants would have left the cause in place for the next row.

The fix is the derivation: every row's duration and every state's boundary is computed in whole frames, a row's first state starts on the row's first frame by construction, and a row's seconds are derived from its frames. v47 therefore has no head overlaps — the coverage proof reports none, where v46 had three. Five rows needed their last state adjusted by one frame to make the states sum to the row exactly; each is reported by the placement script rather than absorbed silently.

**r8's hole declared as one state.** v46's plan left 191.967-199.967 s of ep0-r8 with no declared state while the picture showed the limits table. v47 declares it once, 8.000 s, kind `gap`: no voice, no picture change, not a card. It is not split to satisfy the 3.500 s card-hold ceiling, because that ceiling is about a card held while the voice talks about something else and has no business applying to declared silence.

**Two rows rebuilt, one card moved.** The limits row states limits only, and the four-payload result moved out of it to a single result card in ep0-r5-b, the row that demonstrates the bypass. The result card is `payloads2`; the limits cards are `limits1d`-`limits4d`. No existing card was edited: `limits1c`/`2c`/`5c`/`6c` and `limtab1c`-`4c` are byte-identical to what v46 was cut from, because a passing sheet names them.

**Resulting length:** 202.700 s, 6,081 frames, against v46's 208.633 s.

## Terminal cards draw the command that was run — 15 Dec 2026

v46's ep0-r2 card showed `curl -sD- -o/dev/null -H 'x-lab-build: vuln' ...` where the command actually run was `curl -s -D - -o /dev/null -H 'x-lab-build: vuln' ...`. The compressed form still works in a shell, and that is why it survived: a reader who copies it gets the same result and never learns the card was edited, and a reader trying to reproduce a result cannot tell the original from the rewrite. The detail someone checks when a result does not reproduce is exactly the one that was changed.

The rule: the command and response text on a terminal card are generated from the recorded run, never typed from a card, and the drawn string is compared to the source string character for character before the still is accepted. `overflow-wrap:anywhere` replaced `word-break:break-all` in the terminal component at the same time, so a command wraps rather than being rewritten to fit and a hostname is not split mid-token.

## Terminal rows are recordings, not stills — 15 Dec 2026

v47's first build (master md5 `4ed03252c25f3ecb1cd74dcf2054a80f`, 12,558,689 B) replaced every terminal row's picture with a set of still states. The gate on live-gate/1.2.11 caught it in one number: longest unchanged picture 16.733 s from 1:36.90, over the 3.500 s limit. The cause is that a terminal row is motion - the run prints, line by line - and a still of its final state is not the same picture as the run. v46 showed the same in pixels: 117,756 bright pixels at 100.0 s against 41,993 at 102.0 s in one row.

The fix is the recording pipeline, not a shorter hold. `run-motion.mjs` opens a real Chrome tab on the terminal component, types the command, executes it against the lab with `execFileSync`, prints the captured output line by line at a set cadence, and screenshots continuously. Each take's command and printed output are written to `run.json` beside the capture. Sequencing to the row's frame count copies, for each output frame, the captured frame nearest that instant; when the capture is longer than the row it is mapped linearly across the row and the ratio is recorded (ep0-r2: capture 28.10 s, row 19.533 s, ratio 1.438).

Five rows are recorded this way: ep0-r2, ep0-r3, ep0-r5, ep0-r6-b, ep0-r7. Two rows keep still states, ep0-r1 and ep0-r6, because their terminal states are 2.7 s and 0.9 s and no hold in them approaches the ceiling. The limits row keeps its four cards, which are cards and not terminals.

**14 fps is a property of the capture, not a defect.** The recorder's screenshot loop delivers about 14 frames per second; the take is re-timed to 30 fps by nearest-frame sequencing, so a fast-moving line can advance by up to 71 ms between distinct captured pictures while the container runs at 30 fps. Recorded as a property of how the takes are made: the output is smooth in time, and the information in it is captured at 14 fps.

## Where the voice sits relative to the cut — 15 Dec 2026

Measured on the delivered files, not on a sidecar. The voice arrives 0.34-0.59 s after each row's first frame, and it is the same in v46 and v47 to the millisecond on every row the two plans share (0 ms on all nine: ep0-r1 0.506, ep0-r2 0.588, ep0-r2-b 0.516, ep0-r3 0.557, ep0-r4 0.504, ep0-r4-b 0.556, ep0-r4-c 0.485, ep0-r5 0.439).

That offset is two things added: the bed starts each clip 0.200 s after the row's first frame, and each source clip carries its own lead silence, 0.14-0.39 s, before speech begins (measured RMS over the first 400 ms of the clips: peaks of 15, 44, 64 and 31 of 32768 in the first 200 ms, with speech from 250-390 ms in). So the 250 ms spread across rows is the clips' varying lead silence, not the bed.

If the voice ever needs to sit closer to the cut, the fix is trimming each clip's lead silence to a fixed value. Changing the bed's placement offset would shift every row by a constant and preserve the spread exactly.

A declared value is not a measurement: the v47 sidecar said 0.30 s for rows whose delivered audio has the voice at 0.50 s, and a report written from the sidecar put a 200 ms change into a rebuild that had not made one. Measure the file, then compare file to file.
