# The episode cuts, as records

This directory is the record of how episodes 7, 8 and 9 are cut from this lab. It is not the
episode files: the rows, the assembled masters and the gate sheets are build artefacts and live
on the production machine (`/downloads/recut/out/`), not in git. What is here is the part that
has to survive the machine: what was measured, what was changed, what is still open, and the
scripts that do the cutting.

## State at 15 December 2026, 21:20

- **ep8 terminal rows, re-cut at the new geometry: 3 of 4 done.** `ep8-the-path`, `ep8-b2-l1`,
  `ep8-b2-l2`, each frame-exact against its delivered twin with the delivered audio copied
  (486 / 691 / 558 frames; 16.200 / 23.033 / 18.600 s). `ep8-b6-attack-l1` is not re-cut: it is
  the first 18.84 s of the card row `ep8-b6-attack`, so it is a rebuild, not a re-cut.
- **ep8 cards: they carry the series furniture, and an earlier note in this file said otherwise.**
  Measured with the gate's own `probe.shape_signals` (live-gate 1.2.32) on five fix-tree card rows
  at 60 per cent of each row: `rail=True lower_rule=True amber_lower=0.000` on all five, and the
  delivered frames measure the same. The rules sit at y=86 (8.0 per cent) and y=842 (78.0 per cent),
  full width, which is the page's `.rail` and `.lower-rule`. The earlier "no rail, no lower_rule"
  came from measuring a vertical ink run and calling it the furniture; the rail is horizontal. So
  the card re-render is not needed for the furniture. `amber_lower` is 0.0 everywhere, which is the
  separate open question about the gate's third shape signal, not a defect in the cards.
- **Frames payload: rebuilt, `payload_version` 4.** 211 frames, each carrying the renderer's drawn
  record (`{tokens:[{t, where, ...}]}`) instead of the drawn text. The old shape crashed the
  gate's placeholders check.
- **Gate: no sheet.** The last run exited 1 in `check_placeholders` on the old payload shape.
- **ep7: blocked** on its frames payload and `--row-starts` sidecar. **ep9: not started.**

## The three things in here worth reading before cutting anything

**How a terminal row is aligned when there is no recorded recipe.** A terminal row is still except
while the shell writes, so the screen splits into bursts: a run of frames that differ from the one
before, then a still stretch. The pattern of burst starts and burst lengths is a fingerprint of the
take's timeline, and unlike pixel geometry it does not move when the canvas margin or the type size
changes. Two takes of the same commands do not share it; the same take re-painted at a new geometry
does. So the window a delivered row was cut at is recovered by detecting bursts in the row and in
the re-rendered take, then finding the offset at which the row's bursts land on the render's with
the same lengths - confirmed independently by the take's own mark where one exists. `scripts/recut_terminal_row.py`
refuses rather than guesses, and re-measures the row it just wrote against the delivered twin.

**Re-rendering the same events is not frame-comparable unless the hold matches.** The same events
re-rendered gave 1465 frames where the old render was 1453. The twelve frames are exactly 0.4 s:
the old render used `--hold 1.0` and the renderer's default is 1.4. Re-renders meant to reproduce a
delivered row are made with `--hold 1.0`.

**A check that compares an input's shape with a loader's expectations has not run the check.** The
frames payload was "verified" that way - 209 of 209 frames reached the placeholders check - and the
check then crashed on the payload, because reaching a check is not being consumable by it. Exercise
the call: `scripts/rebuild_frames_payload.py` documents the failure and the join that fixes it, and
the fix was proved by importing the gate's own `frames_meta` and `_line_provenance` and running them
on both payloads.

## Open, and not mine to decide

The episode files themselves have no repository. This repository is the lab and the gate; nothing
in it holds rows, masters or sheets, and `gate/MANIFEST.json` refers to `tools/episode-state.py`,
which does not exist in this repository. So the cuts are recorded here, beside the app they are
about, and the video stays on the production machine. If the decks are meant to live in git, they
need a home and a storage story, because the ep8 master alone is 25 MB and the row tree is 1 GB.
