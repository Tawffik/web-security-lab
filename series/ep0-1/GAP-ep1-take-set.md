# Gap: the ep1 take set is not reachable from anywhere in the estate

Recorded 15 Dec 2026, 21:45, from the ep1 voice work: the b13 replacement sentence and the b2 line
with one clause cut.

## What is missing

ep1's narration takes, 34 clips against the episode's 34 beats. The count is the voice audit of
14 Dec, which named them: `ep01-lines` held 32 flacs named by row id, plus b10 and b13 as wavs, 34
in all.

Two members are known by hash, because the b10/b13 recovery of 15 Dec 09:21 quoted them:

| row | file | md5 | duration | chars |
|---|---|---|---|---|
| b10 | `speech-20261213-165038-e9b2d085.wav` | `a94d6899bf2e3cf561804ecea176fa16` | 51.880 s | 559 |
| b13 | `speech-20261213-165049-d1cdd600.wav` | `8aa0b8a655bcd7d83c49117019beb267` | 28.960 s | 316 |

Both were rendered 2026-12-13 18:50 by `tools speak`, voice Charon, from
`ep1-b10-b13-final-cebf581a.tsv`. The manifest that names them,
`/downloads/ep1-b10-b13-voice-manifest-22a554cf.json`, is missing with them, and so are the 32 flacs.

## Where it is not

- **Not in this repository.** 143 tracked files at `07941d2`; no `.wav` and no `.flac` in `main`, in
  `audit/verify-2026-12-15`, or anywhere in the history (`git log --all --name-only`). The README of
  this directory already says the masters and the gate work directories stay on the production
  machine.
- **Not on the box that rendered the two takes below.** `/downloads/ep01-lines` did not exist there;
  it was created on 15 Dec 21:42 to land them.
- **Not searched for elsewhere, deliberately.** A search of a box that never held the files can only
  return a plausible-looking wrong answer.

## What it blocks

- **Any ep1 rebuild.** 32 of the 34 rows cannot be re-cut, re-synced or re-mixed without their take.
  The two clips below cover one sentence and one line.
- **The b13 re-cut in particular.** The replacement sentence has to be spliced into the delivered
  line, and the delivered b13 take is one of the missing files. So the b13 sentence exists and the
  row it belongs to cannot be assembled today.
- **ep0 is the same shape of gap.** 13 flacs in `ep00-lines` on the same machine, and ep0's 13 rows
  are as unrebuildable as ep1's 34.
- **The masters are in the same position.** `web-security-ep1v24.mp4` (269.633 s, md5
  `50034adc182d7097f05572bf8f82c5de`) and `web-security-ep0v47.mp4` (202.700 s, md5
  `9a7af06a675a209aad5c1529303deeba`) are named in the record and are in no repository.

## What would close it

Whoever holds the production machine lists the 34 ep1 files and the 13 ep0 files with their md5s and
durations, and puts them somewhere named and reachable, a repository or a directory the estate can
address. The list is what makes them findable. The hashes are what makes a found file the right one.

## What does exist

Two ep1 takes, rendered 15 Dec and landed in `/downloads/ep01-lines` on the box that made them.
Both flac, 24,000 Hz, mono, from pcm_s16le 16-bit.

| row | file | bytes | duration | speech span | chars | ch/s | sha256 |
|---|---|---|---|---|---|---|---|
| b13, replacement sentence | `ep1-b13-replacement.flac` | 329,011 | 12.960 s | 12.25 s | 121 | 9.34 | `677c12dc6e3d7f71d6c486205ef0b92776fbd849518a2be69e621a625cb32ab9` |
| b2, line with the clause cut | `ep1-b2-cut.flac` | 209,014 | 8.280 s | 7.53 s | 89 | 10.75 | `1904eca014fbcfc9bba4330b9edde6ff581760bf671915f0546af7ff2c757c61` |

Source wavs: `speech-20261215-194118-10e65fcd.wav` (md5 `0bb7c6eba3d2b76ffff3a14be22f3d1b`) and
`speech-20261215-194101-e02e626c.wav` (md5 `12603424fcf8b033c3122b4cf84bf690`).

Settings, so a later re-voice matches instead of guessing: voice Charon, the series instruction
string verbatim, `Egyptian Arabic technical explainer for a security lab video. Unhurried but not
slow, every word clearly articulated, Latin tokens pronounced as English words, no theatrics. Read
exactly the text given, adding and omitting nothing.` Pace of the two: 9.34 and 10.75 ch/s against
the band 10.2 to 11.1, so the b13 take is 0.86 under the floor and was taken as the nearer miss; the
12.55 ch/s render of the same sentence was rejected. Both peak over full scale (true peak +0.5 and
+0.2 dBFS, flat tops of 0.25 and 0.33 ms), so the row gain pass takes -2.0 and -1.7 dB to put them
at -1.5 dBTP.

## What the new b13 sentence does to the row

Arithmetic, with one input estimated rather than measured because the delivered take is missing: the
clause it replaces is 27 characters, about 2.48 s at the delivered line's 10.9 ch/s.

    old row      29.47 s = 28.960 s of speech + 0.51 s tail
    new audio    = 28.960 - 2.48 + 12.960 = 39.44 s
    new share    = 39.44 + 0.50 = 39.94 s          (the +0.50 rule: share = narration + 0.50)
    delta        = +10.47 s = +314 frames at 30 fps
    episode      269.633 -> 280.10 s, 8,089 -> 8,403 frames

b13 is the last row: its card state sits at 248.0 s in the master, the row is 29.47 s, and the
master ends at 269.633 s, which puts the row's start at 240.16 s. So the delta lands at the end of
the episode and no beat after it moves. If a row does follow b13, that row and every later one shift
by +10.47 s with their own shares unchanged.

The capture is the other half: b13's terminal capture was recorded to run for the row's whole 29.5 s
so that the row is not a hold, and the row is now 39.94 s. The capture has to be re-recorded, not
stretched.
