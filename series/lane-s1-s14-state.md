# Lane state: mechanism episodes s1, s2, s3, s7, s8, s14 (+ s5b)

Written 15 December 2026, 21:31. Facts only: what is built, where it is, what is blocked and on
what. The video, the frames and the gate sheets stay on the production machine; this file is the
part that has to survive it.

## The decks

| deck | master | rows / states | duration | state |
|---|---|---|---|---|
| s1 | `s1-card-pass-v5.mp4` | 19 / 93 | 290.900 s | built, gated; record is the 1.2.6 sheet |
| s14 | `s14-card-pass.mp4` | 21 / 95 | 254.333 s | built; two gate FAILs wait on the renderer |
| s5b | master untouched | 19 / 78 | 237.567 s | built; 5 command cards off |
| s7 | `s7-card-pass.mp4` | 14 / 55 | 163.867 s | HELD: 18 cards off, claim unproved |
| s2, s3, s8 | - | - | - | out of scope: they carry no text to join |

## s1

- Timeline of record `s1.timeline.v4.json`: 19 rows, 93 states, 290.900 s, every state capped at
  104 frames so no hold exceeds 3.467 s. Trims from `trims-audible.tsv`; tails 100 ms, and 200 ms
  on b7, b8b, b9a.
- Frames payload `frames-s1.json`: 93 frames with drawn records at 1920x1080.
- **Sync is measured and passes**: sheet `s1-gate-v7.json` (gate build 8cb6ae52), 19 of 19 rows
  judged, worst onset 33 ms against a 40 ms tolerance, boundary row b1 printed and kept out of the
  verdict. The witness is `s1-clip-transcript.json` - one transcript per row's own take, with a
  provenance block - because the episode-level transcript loses each row's opening.
- Longest hold 3.467 s at 0:06.73, on both the gate's 2 per cent reading and the v3.2 rule.
- Placeholders failed on the 1.2.6 build with two hits (the word `null` drawn in a code line at
  184.383 and 187.717 s) and cleared per-check on 1.2.9.
- **Open:** the 1.2.9 sheet cannot complete on the production machine - one process needs about
  220 s and a call gets about 110, and detached children are killed when the call returns. The
  checkpoint `s1-gate-ckpt-v9.json` holds 7 of 19 edge rows and `s1-gate-v9.json` reads
  `stage_reached: classify, complete: false`. Per-check answers for duration, longest, rowsum and
  clipped were produced from the build's own functions; LINES and PLACEHOLDERS were answered
  per-check by the gate lane.

## s14

- `s14-card-pass.mp4`, 21 rows, 95 states, 254.333 s. Plan `s14.plan.json`: 6 rows with a declared
  path and line, 15 kind only, 0 with a build (one `s14.js` serves all three builds).
- All six declared lines verified against both lab trees.
- **Open:** two gate FAILs wait on the renderer publishing `drawn` and the gate's ids branch. Not
  this lane's to finish.

## s5b

- 19 rows, 78 states, 237.567 s. Plan `s5b.plan.json`: 5 rows with path and line, 14 kind only.
  b9b's declared line resolves only under `lab92` - the same row can read verified or wrong
  depending on which `--lab` root the run is given, and nothing records it per row.
- **5 command cards are off** (`records/s5b-card-removal.json`): they drew
  `-b 'sid=bob' localhost:4401/...` where the run used a cookie jar and `-w '%{http_code}'`, and
  the card dropped the `-w` that printed the status code. Their command side is recorded in
  `records/s5b-command-records.json` with the output named missing.
- **Open:** the master is untouched and the 7th b14 state waits on the 1280x720 -> 1920x1080
  renderer size issue.

## s7 - HELD

- 14 rows, 55 states, 163.867 s. Plan `s7.plan.json`: 3 rows with path and line, 11 kind only; all
  three verified against both trees.
- **18 of 55 cards are off** (`records/s7-card-removal.json`): 12 build-labelled command cards that
  all called port 3812 (the naive build) while labelling themselves vuln or fixed, and 6 cards
  drawing `/api/admin/users` and `/api/orders/1001` - endpoints from `probe-s5.sh`, never run by
  `probe-s7.sh`.
- The episode's claim - safe on the fixed build, not on the vulnerable one - is **UNPROVED, not
  disproved**. It comes back only from runs against 3811 and 3813 on ef76c52 (tree a765ad0), which
  is not held. The lab copies on the production machine are e5d0f3b and 9ab2f77; neither is that
  tree, and a capture from either must not be used to regenerate these cards.
- `records/s7-command-records.json` holds 27 entries from the e5d0f3b capture, each with its tree
  hash, for the day the right tree arrives. `records/s7-gap-payloads-provisional.json` records that
  both unrun payloads (`q=lamp%`, `q=lamp_`) are legitimate LIKE probes that run cleanly.

## The three join keys a deck does not carry

Written up in `series/findings-join-keys.md`. In short: no frame carries a per-frame time (s1 0 of
93, s5b 0 of 78, s7 0 of 55), so a declared `code.path` cannot be joined to a card by time; the
declared path does not name which lab tree it belongs to, so the same row can read verified or
wrong depending on `--lab`; and no deck declares which probe run a card shows, so 0 of 32 command
cards is bound to anything.

## What a next session picks up first

1. **The tree.** Everything held tonight waits on ef76c52 / tree a765ad0. With it, s7's cards
   regenerate from real runs, `check-command-cards.py` gets its first real PASS, and s5b's five can
   come back.
2. **The binding.** It has to come from an authoring source that records runs. None exists today:
   `spec-s7.json` carries only `id` and `headline`, and no artefact anywhere records which run a
   card shows.
3. **The 1.2.9 sheet**, on a machine that can hold a 220 s process, or after the gate checkpoints
   its hold passes. Until then `s1-gate-v7.json` is s1's record.

## Where episode content comes from (rule from the owner, 17 December)

Tips-and-tricks content is drawn from the verified corpus being built in the experiences lane, and
that corpus has three separate buckets that are never mixed:

1. the owner's own tips, credited to him and unchanged;
2. the bypass / 403 / dorking material, which stays in its own file and its own episode - it is a
   different kind of claim and does not belong in a general tips corpus;
3. the researched corpus, every entry opened, tried or traced to a source that shows it working,
   with the source recorded beside it.

**Nothing enters an episode from memory.** If a deck needs a tip that is not in the corpus, the tip
is named for verification rather than written - the same disposition as a command card with no run
behind it.

Checked against this lane's four decks on 17 December: s1, s14, s5b and s7 narration carry no
bypass, 403 or dorking content at all (0 rows in each), so the separation rule is satisfied by
construction here and no episode needs splitting. When s7 and s5b are regenerated, any tip they
carry is checked against the corpus first.
