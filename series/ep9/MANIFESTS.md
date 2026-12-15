# ep9's two manifests, and what a row builder needs to run somewhere else

The ep9 row builder (`ep9_row_build.py`) and the take-row builder (`ep9_take_row.py`) are in this
directory. Between them they read four files that used to exist only in one lane's workspace, which
made a finished row unrebuildable anywhere else. This is what each one is.

## 1. The run manifest — `out/ep9-runs-manifest.json`

One entry per narration line: where each spoken run sits inside that line's own wav file.

```json
{
  "ep9-b10-l4": {
    "span": 8.72,
    "runs": [{"i": 1, "start": 0.279, "len": 1.363},
             {"i": 2, "start": 3.250, "len": 0.935}]
  }
}
```

- key: the narration line id (`ep9-b<beat>-l<n>`), the same id the plan's rows name in `lines`.
- `span`: the line's spoken length in seconds.
- `runs[]`: `i` is 1-based and is what a row state's `lines: [from, to]` refers to; `start` and
  `len` are seconds inside that line's wav.
- Override the path with `EP9_RUNS_MANIFEST`. Defaults, in order: that variable,
  `/downloads/recut/out/ep9-runs-manifest.json`, `/tmp/ep9runs/manifest.json`.

### What `span` means, measured on the 38 entries that were here first

`span` is the line's spoken length **including its trailing silence and excluding its lead**: the wav's duration
minus any silence before the first run. It is not the file duration and it is not the first run start to the last
run end either. On the 38 entries already in the file, `span` runs 0.25 to 0.47 s past the last run's end, and
sits within 0.07 s of that line's `dur` in the voice manifest. Stated as a rule so the next entry does not
invent a third convention: `span = wav duration - leading silence`.

### How states cut runs, and the pause rule

A state names a run range `[from, to]`. **Within a state, butt the runs; between states, the marks decide.**
A pause inside a state is silence between two halves of one sentence, and the picture does not change across it,
so the pause costs window and buys nothing. On 16 Dec this decided two rows: row 18's first state is 2.070 s
spanned against a 1.433 s window and 1.297 s butted, and row 24's first state is 2.172 s against 1.780 s and
1.754 s butted. Both fit only butted.

A corollary from the same night: **a digit is not a character for pacing.** "404" is spoken as words, so
`بيرجع 404` is 1.352 s for 9 characters and `404 في النسختين` is 1.488 s for 15. A row budgeted on character
count with digits in it comes in long, and worse where the digits are the content.

## 2. The voice manifest — `voice-manifest-corrected.json`

One entry per line: which wav holds it.

```json
{"ep": "ep7", "part": 1, "idx": 1, "id": "ep7-p1",
 "wav": "/downloads/ep7-p1-e84251f3.wav", "chars": 27, "dur": 3.48}
```

- key: `id`, the same narration line id.
- `wav`: absolute path to that line's audio. Override with `VOICE_MANIFEST`.
- `chars` and `dur` are the copy's length and the voiced length; `dur` is what a row's length is
  checked against.

## 3. The plan — `out/ep9-plan-assembled.json`

One entry per row: `row`, `name`, `surface` (`card` or `take`), `lines`, `start`, `dur`, and
`states[]` with `text`, `lines: [from, to]`, `start`, `dur`. Override with `KC_PLAN`.

`surface` is load-bearing: `ep9_row_build.py` refuses anything that is not `card` by name, and
`ep9_take_row.py` refuses anything that is not `take`. A builder that skips a row it cannot handle
is how a row disappears from an assembly.

## 4. The take map — inside `ep9_take_row.py`

A take row is a window of footage: `{row index: (take name, the mark the window opens on)}`. The
render of that take must exist at `out/renders9/<take>.mp4` with its `.segments.json` beside it
(`python3 src/render.py takes/<take>/runA/events.json out/renders9/<take>.mp4`). Override the
directory with `KC_RENDERS`.

## What a row still needs that is not in this directory

- the card page the card rows are photographed from (`/downloads/zoom-342b567d.html`, override
  `KC_PAGE` if that is wired), and a Chrome that can screenshot it headlessly;
- the wav files the voice manifest points at;
- for a take row, the recorded pty stream under `takes/<take>/runA/events.json`.
