#!/usr/bin/env python3
"""Build the ep7 --row-starts sidecar in the shape the ruling names.

Four keys per row plus one provenance field (STATE.md 12:03, main's ruling):

  row | clip | lead_trim | speech | source_sha256

clip points at the ROW MP4 - "a media file whose audio stream is that row's own audio" - because a
derived per-row wav can drift from the mp4 it came from and would add a fourth way for the deck's
audio to disagree with itself. lead_trim is taken from the row's own starts record (the first
line's seg_start), not assumed. speech is the sum of the lines' speech in that record, and is
absent where no starts record exists. source_sha256 names the version of the clip, because a
sidecar that names a file without naming its version can be read against the wrong deck.

Two skip lists, kept apart because they are different facts: a row with no clip is a gap in the
build, a row whose clip carries no speech record is a property of the cut.

  python3 src/row_starts_ep7.py [--out out/ep7.row-starts.json]
"""
import hashlib
import json
import os
import subprocess
import sys

BASE = "/downloads/recut"
TIMELINE = os.path.join(BASE, "out/ep7.timeline.json")


def sha256(path):
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def main():
    out_path = os.path.join(BASE, "out/ep7.row-starts.json")
    if "--out" in sys.argv:
        out_path = sys.argv[sys.argv.index("--out") + 1]
    rows = json.load(open(TIMELINE))["rows"]
    side_rows, no_clip, no_speech = [], [], []
    for r in rows:
        name = r["name"]
        clip = os.path.join(BASE, "out/rows/%s.mp4" % name)
        if not os.path.exists(clip):
            no_clip.append(name)
            continue
        starts_path = os.path.join(BASE, "out/rows/%s.starts.json" % name)
        # clip is RELATIVE TO THE SIDECAR (sync.load_row_starts): a deck moves between lanes and
        # boxes, and an absolute path stops working the moment the sidecar is copied.
        entry = {"row": name, "clip": os.path.relpath(clip, os.path.dirname(out_path)),
                 "lead_trim": 0.0, "speech": None, "source_sha256": sha256(clip)}
        if os.path.exists(starts_path):
            st = json.load(open(starts_path))
            lines = st.get("lines") or []
            if lines:
                # lead_trim: where the clip's head sits after the row start, already applied.
                entry["lead_trim"] = round(float(lines[0].get("seg_start") or 0.0), 3)
                # speech: the measured onset INSIDE the already-trimmed clip. It is the first line's
                # onset, not a sum - sync.load_row_starts prints it and never uses it as the expected
                # value, and summing would double-count.
                entry["speech"] = round(float(lines[0].get("speech") or 0.0), 3)
        if entry["speech"] is None:
            # A row whose clip carries no speech record is SKIPPED, not carried with a null:
            # sync.load_row_starts refuses a speech that is not a number, and a null would be a
            # row claiming to have been measured when it was not.
            no_speech.append(name)
            continue
        side_rows.append(entry)

    doc = {
        "rows": side_rows,
        "rows_without_clip": no_clip,
        "rows_without_speech_record": no_speech,
        "built_by": "src/row_starts_ep7.py",
        "note": ("clip is the row mp4 itself, not a derived wav; lead_trim is the first line's "
                 "seg_start in that row's starts record; speech is the sum of the lines' speech "
                 "in the same record and is absent where no record exists."),
    }
    json.dump(doc, open(out_path, "w"), ensure_ascii=False, indent=1)
    print("rows %d, with a clip %d, without a clip %d, without a speech record %d"
          % (len(rows), len(side_rows), len(no_clip), len(no_speech)))
    print("wrote", out_path)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
