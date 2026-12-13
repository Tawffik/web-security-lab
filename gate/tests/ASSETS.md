# What this checkout does not carry, and why

Two directories the gate's suite can use are not in this repository. Both are named here so that a
clone, and a reader of a red test, knows what is absent and where it lives.

## `tests/real/` - eleven frames out of unpublished episodes

The classifier is a shape test on the ink, not a colour test on the left edge, and the frames below
are the reason. They are real frames from the series, not drawings, so they are episode content, and
episode content does not go into a public repository. They ship in the gate release tarball at
`episode-gate/tests/real/`.

| frame | what it is |
| --- | --- |
| `ep02-live-terminal.png` | a live terminal: a shell prompt and curl output |
| `ep02-live-terminal-2.png` | a live terminal: a POST and the server's answer |
| `ep07-live-json.png` | a live terminal: JSON from the lab, full width |
| `ep00-live-terminal-prompt.png` | a live terminal whose text starts at 2.9% of the width, outside a fixed 2% band |
| `ep00-live-terminal-prompt-2.png` | the same stretch of Ep 0, one beat later |
| `ep07-card-question.png` | a real TRACE card, beat 01 |
| `ep00-card-limits.png` | a real card, beat 09, with the amber numeral and the ticks |
| `ep00-card-section-break.png` | a real card with no beat numeral and no ticks, and no hairline rail either |
| `ep00-card-gate-four-sentences.png` | the gate card: four numbered Arabic sentences beside a terminal panel |
| `ep01-browser-login.png` | the lab in a real browser: a dark tab strip over a light page |
| `ep02-empty.png` | a near-empty frame: one amber tick, nothing else |

`tests/check_real_frames.py` skips with a named reason when they are absent, and exits 0. A test that
fails because a file was deliberately excluded is a test that teaches people to ignore red.

## `tests/fixtures/` - built, not shipped

Two cut episodes (audio, video, timeline, narration) used by the end-to-end suite. They are not in
this repository because they are 7 MB of generated media and because `tests/make_fixture.py` builds
them: the suite runs it on a clean checkout, so a clone can reproduce exactly what the tests expect
rather than trusting a binary. `make_fixture.py` needs `ffmpeg` and a speech sample, and
`tests/run_tests.sh` fetches the sample if it is missing.

## The one thing a clone cannot rebuild

The calibration of the seventeen classifier thresholds was measured on the frames above. The
thresholds are carried from the first version and the calibration record is owed; until it exists the
gate is on probation against it, which is what `gate.py` says at the top of the classifier section.
