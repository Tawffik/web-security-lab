#!/usr/bin/env python3
"""Rebuild the ep8 frames payload so each frame's `drawn` is the renderer's drawn record.

WHY THIS EXISTS. out/ep8.frames.json carried `drawn` as the drawn TEXT - a plain string - while
the gate's placeholders check reads `drawn` as a RECORD and asks it which template slot each
word was drawn into (_slots_of_line: drawn.get("tokens"), each token's `where`). A string has no
.get, so live-gate 1.2.32 crashed inside check_placeholders at 16:08 on 15 Dec. The payload had
been "verified" by comparing its shape with the loader's expectations - 209 of 209 frames reached
the check - and the shape comparison never called the function that consumes the field.

The records already exist: frames8/rowN-M.drawn.json, one per painted state, written by the page
at paint time ({frame, chrome, tokens:[{t, where, x, y, w, h, in, clipped, painted}]}). This
script joins them onto the payload by row name and state index. The old string is kept as
`drawn_text` rather than discarded.

  python3 src/rebuild_frames_payload.py [--out out/ep8.frames.v2.json]
"""
import json
import os
import sys

BASE = "/downloads/recut"
SRC = os.path.join(BASE, "out/ep8.frames.json")
FRAMES8 = os.path.join(BASE, "frames8")

# row name -> the rowN the builder used for frames8/rowN-M.*  (read off src/ep8_row*.py: each
# builder names its own row id, and these are the ids found in each one's source)
ROW_N = {
    "ep8-card-target": 1,
    "ep8-card-question": 2,
    "ep8-card-one-review": 3,
    "ep8-card-three-places": 5,
    "ep8-card-smell": 8,
    "ep8-card-cheap-fixes": 9,
    "ep8-card-reader-one": 10,
    "ep8-card-two-readers": 11,
    "ep8-card-steps-four-five": 12,
    "ep8-card-date-gaps": 17,
    "ep8-card-naive": 18,
    "ep8-card-variant": 19,
    "ep8-card-not-tested": 20,
    "ep8-card-effect": 21,
    "ep8-card-what-changed": 22,
    "ep8-card-fix-holds": 23,
    "ep8-card-smells-line-control": 24,
    "ep8-card-other-feature": 25,
    "ep8-b6-confirm": 26,
    "ep8-card-control-station": 27,
}


def main():
    out_path = os.path.join(BASE, "out/ep8.frames.v2.json")
    if "--out" in sys.argv:
        out_path = sys.argv[sys.argv.index("--out") + 1]
    payload = json.load(open(SRC))
    frames = payload["frames"]

    missing, no_record, joined = [], [], 0
    for f in frames:
        fid = str(f.get("id", ""))
        row, _, state = fid.rpartition("-")
        n = ROW_N.get(row)
        if n is None:
            missing.append(fid)
            continue
        rec_path = os.path.join(FRAMES8, "row%d-%s.drawn.json" % (n, state))
        if not os.path.exists(rec_path):
            no_record.append(fid)
            continue
        rec = json.load(open(rec_path))
        if not isinstance(rec, dict) or not isinstance(rec.get("tokens"), list) or not rec["tokens"]:
            no_record.append(fid)
            continue
        if not isinstance(f.get("drawn"), dict):
            f["drawn_text"] = f.get("drawn")          # keep the string, do not lose it
        f["drawn"] = rec
        joined += 1

    payload["payload_version"] = 4
    payload["drawn_source"] = ("frames8/rowN-M.drawn.json, written by the card page at paint time; "
                               "joined by row name and state index in src/rebuild_frames_payload.py")
    payload["frames_with_drawn_record"] = joined
    payload["frames_without_drawn_record"] = sorted(no_record + missing)
    json.dump(payload, open(out_path, "w"), ensure_ascii=False, indent=1)
    print("frames %d, joined %d drawn records, %d without a record, %d row(s) not in the map"
          % (len(frames), joined, len(no_record), len(missing)))
    if missing:
        print("  unmapped:", missing[:6])
    if no_record:
        print("  no record:", no_record[:6])
    print("wrote", out_path)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
