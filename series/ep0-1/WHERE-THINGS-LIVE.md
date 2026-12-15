# Where ep0-1's artefacts live

Two repositories carry this episode's files and they do not follow one convention. This is the map, so nobody
is handed a third path that turns out to be wrong by a repo.

## `Tawffik/web-security-lab` - the record and the picture sources

- `series/ep0-1/takes/` - the narration rows as delivered: `ep1-b13-row-15dec.flac` and its sidecar,
  `ep1-b9p2-row-final.flac` and its sidecar. Audio lives here, not in bounty-targets.
- `series/ep0-1/src/` - picture sources rendered for a rebuilt row, e.g. `ep1-b13-card-v25.mp4`.
- `series/ep0-1/` at the root - timelines, specs, narration, transcripts, claim checks, gate sheets.

## `Tawffik/bounty-targets` - the masters, the build tree and the builders

- repository root - the delivered masters `web-security-ep00.mp4` and `web-security-ep01.mp4`.
- `series/ep0-1/BUILD.md` - the two ffmpeg commands that rebuild a master from its segments.
- `series/ep0-1/build/` - `concat.txt` and the mixed bed.
- `series/ep0-1/tools/` - the thirteen builders.
- `series/ep0-1/deck/` - a copy of the card deck.

## The rule that came out of tonight

A path handed to another lane is a claim, and it gets checked against `git ls-tree` before it is sent. Twice
tonight a path was passed on that did not exist in the repo named, and the lane that received it spent a turn
proving it wrong. If the file is not in the tree, the answer is "I do not have it there", not a guess at the path.
