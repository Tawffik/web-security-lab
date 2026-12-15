#!/usr/bin/env python3
"""Build one card row of an episode: the card with its staged reveals, muxed with
the row's own clips concatenated, then measured.

A row spec:

  {
    "id": "ep7-b3-smell",
    "lines": ["ep7-b3-l1", "ep7-b3-l2"],
    "states": [[0.0, "title", ["fact"], ["code"]], ...]
  }

The duration is the sum of the row's trimmed clips, and the state times are
measured from the row's start, so a state placed at a line's boundary lands on the
boundary in the delivered file.

  python3 build_row.py out/rows/ep7-b3-smell.json
"""
import json
import os
import re
import shutil
import subprocess
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import arabic_card  # noqa: E402
import starts as _starts  # noqa: E402  the line starts this builder produced

VOICE_MANIFEST = os.environ.get("VOICE_MANIFEST", "/downloads/voice-manifest-corrected.json")
MAN = {m["id"]: m for m in json.load(open(VOICE_MANIFEST))}
TRIMS = json.load(open("/downloads/ep07-trims4.json"))
# The row table is the record of how long each row is in the delivered master. A built row
# must reproduce it exactly or it does not build at all: "built" and "delivered" are one fact.
TABLE = {r["name"]: r["dur"] for r in
         json.load(open("/downloads/recut/out/ep7.timeline.json"))["rows"]}
FRAME = 1.0 / 30.0
# re-voiced lines override the manifest's wav
_rv = json.load(open('/downloads/recut/out/revoice.json'))
for _lid, _p in _rv.items():
    MAN[_lid]['wav'] = _p

OUT = "/downloads/recut/out/rows"


def trim(lid):
    # The recorded span is the record; silencedetect re-derives it and drifts. Use the record.
    rec = TRIMS.get(lid)
    if lid in _rv:
        # The recorded span belongs to the pre-revoice wav; the wav actually used is the record.
        rec = None
    if rec and rec.get("span"):
        p = MAN[lid]["wav"]
        if not os.path.exists(p):
            p = "/downloads/downloads/" + os.path.basename(p)
        return p, float(rec["first"]), float(rec["span"])
    p = MAN[lid]["wav"]
    if not os.path.exists(p):
        p = "/downloads/downloads/" + os.path.basename(p)
    r = subprocess.run(["ffmpeg", "-v", "info", "-i", p, "-af",
                        "silencedetect=noise=-45dB:d=0.02", "-f", "null", "-"],
                       capture_output=True, text=True)
    log = r.stderr
    h, m, s = re.search(r"Duration: (\d+):(\d+):(\d+.\d+)", log).groups()
    dur = int(h) * 3600 + int(m) * 60 + float(s)
    se = [float(x) for x in re.findall(r"silence_end: ([\d.]+)", log)]
    ss = [float(x) for x in re.findall(r"silence_start: ([\d.]+)", log)]
    first = se[0] if (ss and se and ss[0] < se[0]) else 0.0
    last = ss[-1] if (ss and ss[-1] > (se[-1] if se else 0)) else dur
    first = max(0.0, first - 0.04)
    # The +40 ms tail margin runs past the end of the file on a line whose speech
    # reaches the last sample, so the cut came out 40 ms short of its own span.
    span = min(max(0.0, last + 0.04) - first, max(0.0, dur - first))
    return p, first, span


def main(spec_path):
    spec = json.load(open(spec_path))
    os.makedirs(OUT, exist_ok=True)
    if '--starts-only' in sys.argv:
        # Rows built before this existed still need their starts: recompute the placement with the
        # same trim record and gaps, measure the onsets on the row that is already on disk, write
        # the sidecar, and touch nothing else.
        return _starts.only(spec_path, trim,
                            lambda p: float(subprocess.run(['ffprobe', '-v', 'error', '-show_entries',
                                                            'format=duration', '-of', 'csv=p=0', p],
                                                           capture_output=True, text=True).stdout.strip()))
    parts, total = [], 0.0
    place = []
    gaps = spec.get("gaps") or []
    for i, lid in enumerate(spec["lines"]):
        p, f, sp = trim(lid)
        q = "/tmp/%s-trim.wav" % lid
        subprocess.run(["ffmpeg", "-y", "-v", "error", "-ss", "%.3f" % f, "-t",
                        "%.3f" % sp, "-i", p, "-c:a", "pcm_s16le", q], check=True)
        parts.append(q)
        # The row's own record of where this line went: the builder is the only thing that knows,
        # and every sync reading that came out of the wav chain instead of this was wrong.
        place.append({'id': lid, 'seg_start': round(total, 3), 'seg_span': round(sp, 3)})
        total += sp
        # The delivered rows carry time between their lines that no line covers: the row is
        # longer than the sum of its spans. That gap is part of the row, so it is recorded in
        # the spec and inserted here rather than left as an unexplained difference.
        if i < len(spec["lines"]) - 1 and i < len(gaps) and gaps[i]:
            g = "/tmp/%s-gap%d.wav" % (spec["id"], i)
            subprocess.run(["ffmpeg", "-y", "-v", "error", "-f", "lavfi", "-i",
                            "anullsrc=r=24000:cl=mono", "-t", "%.3f" % gaps[i],
                            "-c:a", "pcm_s16le", g], check=True)
            parts.append(g)
            total += gaps[i]
    lst = "/tmp/%s-audio.txt" % spec["id"]
    open(lst, "w").write("".join("file '%s'\n" % x for x in parts))
    audio = "/tmp/%s-audio.wav" % spec["id"]
    subprocess.run(["ffmpeg", "-y", "-v", "error", "-f", "concat", "-safe", "0",
                    "-i", lst, "-c:a", "pcm_s16le", audio], check=True)
    adur = float(subprocess.run(["ffprobe", "-v", "error", "-show_entries",
                                 "format=duration", "-of", "csv=p=0", audio],
                                capture_output=True, text=True).stdout.strip())
    # A row's picture must never end before its audio. The renderer lays states down on whole
    # frames, so a row whose audio ends mid-frame comes out a frame short of it, and the
    # assembler then carries that audio a few milliseconds past the picture in every such row.
    # Pad the audio up to the next frame boundary: the row grows by under one frame and the
    # picture and the audio end together.
    import math
    want = math.ceil(adur * 30.0) / 30.0
    if want > adur + 0.0005:
        padded = "/tmp/%s-audio-pad.wav" % spec["id"]
        subprocess.run(["ffmpeg", "-y", "-v", "error", "-i", audio, "-af",
                        "apad=whole_dur=%.4f" % want, "-c:a", "pcm_s16le", padded], check=True)
        audio = padded
        adur = float(subprocess.run(["ffprobe", "-v", "error", "-show_entries",
                                     "format=duration", "-of", "csv=p=0", audio],
                                    capture_output=True, text=True).stdout.strip())
    # Written before the render, because the record of the placement must exist even if the render
    # fails: a row with no starts file is a row the span writer has to fall back on the wav chain for.
    _starts.write(spec['id'], adur, _starts.annotate(audio, place),
                  'src/build_row.py: seg_start/seg_span are the trims this build laid down, speech is '
                  'measured on the assembled audio of %s' % spec['id'])
    tlen = TABLE.get(spec["id"])
    if tlen is None:
        print("REFUSE %s  no row-table length; a row without a table length does not build"
              % spec["id"])
        return 2
    accept = "--accept-table-change" in sys.argv
    if abs(adur - tlen) > FRAME + 1e-6 and accept:
        print("ACCEPT %s  table %.3f s -> built %.3f s  delta %+.3f s (authorised table change)"
              % (spec["id"], tlen, adur, adur - tlen))
        tlen = adur
    if abs(adur - tlen) > FRAME + 1e-6:
        print("REFUSE %s  table %.3f s  built %.3f s  delta %+.3f s (tolerance one frame %.3f)"
              % (spec["id"], tlen, adur, adur - tlen, FRAME))
        return 2
    if adur < tlen - 1e-6:
        print("REFUSE %s  picture would outlast audio: audio %.3f s < table %.3f s"
              % (spec["id"], adur, tlen))
        return 2
    adur = tlen
    spec2 = {"id": spec["id"], "duration": tlen, "states": spec["states"]}
    tmp_spec = "/tmp/%s-spec.json" % spec["id"]
    json.dump(spec2, open(tmp_spec, "w"), ensure_ascii=False, indent=1)
    out = "%s/%s.mp4" % (OUT, spec["id"])
    arabic_card.main(tmp_spec, out, audio)
    v = float(subprocess.run(["ffprobe", "-v", "error", "-select_streams", "v:0",
                              "-show_entries", "stream=duration", "-of", "csv=p=0",
                              out], capture_output=True, text=True).stdout.strip())
    if abs(v - tlen) > 0.002 or abs(adur - tlen) > 0.002:
        print("FAIL %s  table %.3f s  picture %.3f s  audio %.3f s"
              % (spec["id"], tlen, v, adur))
        return 3
    print("%s  table %.3f  picture %.3f  audio %.3f  exact" % (spec["id"], tlen, v, adur))
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1]))
