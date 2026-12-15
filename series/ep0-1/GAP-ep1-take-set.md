# Gap: 32 of ep1's 34 takes are unaccounted for

Corrected 15 Dec 2026, 21:50. This file replaces the version committed as `1a91326`, which said the
whole ep1 take set was missing. That was wrong: it was written from an absent directory name and from
this repository holding no audio, and neither of those means the files are gone. `a2a5888` withdrew
it. What follows is what was checked.

## What exists, and where

Verified on 15 Dec 21:43 by hashing the files on the production box and matching them to the manifest
that recorded them:

| clip | file | bytes | duration | chars | ch/s | md5 |
|---|---|---|---|---|---|---|
| b10 | `speech-20261213-165038.wav` | 2,498,000 | 51.88 s | 559 | 10.775 | `a94d6899bf2e3cf561804ecea176fa16` |
| b13 | `speech-20261213-165049.wav` | 1,397,840 | 28.96 s | 316 | 10.912 | `8aa0b8a655bcd7d83c49117019beb267` |
| b10+b13 | `speech-20261213-165007.wav` | 3,673,040 | 76.36 s | 876 | 11.472 | `36a02a1aba2858d4bbd39fd68c139886` |

The manifest is present too: `/downloads/ep1-b10-b13-voice-manifest.json`, rendered 2026-12-13 18:50,
voice Charon, source `ep1-b10-b13-final-cebf581a.tsv`, 24,000 Hz mono pcm_s16le, with per-clip md5,
duration, character count and rate.

Two takes rendered on 15 Dec are also in hand and landed in `/downloads/ep01-lines`:

| clip | file | bytes | duration | chars | ch/s | sha256 |
|---|---|---|---|---|---|---|
| b13, replacement sentence | `ep1-b13-replacement.flac` | 329,011 | 12.960 s | 121 | 9.34 | `677c12dc6e3d7f71d6c486205ef0b92776fbd849518a2be69e621a625cb32ab9` |
| b2, line with the clause cut | `ep1-b2-cut.flac` | 209,014 | 8.280 s | 89 | 10.75 | `1904eca014fbcfc9bba4330b9edde6ff581760bf671915f0546af7ff2c757c61` |

## What is actually missing

- **Takes for the other 32 of ep1's 34 beats.** Three b10/b13 clips and two new ones are what the
  estate can name. The remaining 32 have no take and no manifest on the production box or in this
  repository.
- **The text those 32 beats are spoken from.** The box holds two text files, `ep1-b10-text.txt` and
  `ep1-b13-text.txt`, and no others. This repository holds ep0's narration
  (`ep0v47-narration.json`, 14 lines) and no ep1 equivalent; the only ep1 sentences in git are the
  ones quoted inside `ep1-claims-check.md` as claims, which is not a narration source. So the gap is
  about text as much as audio: a take cannot be re-made without the words it was rendered from.

## What this does not block

- **b13 is not blocked.** Its delivered take, its text and the replacement sentence are all in hand,
  so the row can be re-cut tonight.
- **The absence of audio from this repository is by design.** The README of this directory says the
  masters and the work directories stay on the production machine. A repo with no wavs is the
  intended state, not evidence of loss.

## What it blocks

- Any rebuild of the 32 rows without a take: they cannot be re-cut, re-synced or re-mixed.
- Any re-voice of those rows: without their text there is nothing to render from.
- The masters are named in the record and are **not checked by main**: `web-security-ep1v24.mp4`
  (269.633 s, md5 `50034adc182d7097f05572bf8f82c5de`) and `web-security-ep0v47.mp4` (202.700 s, md5
  `9a7af06a675a209aad5c1529303deeba`). Whether they exist is unchecked, not unknown-by-assertion.

## What would close it

A list of the 32 takes with their md5s and durations, and the text for their beats, both somewhere
the estate can address. The list is what makes them findable; the hashes are what makes a found file
the right one; the text is what makes a lost take replaceable.
