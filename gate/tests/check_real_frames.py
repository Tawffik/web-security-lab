#!/usr/bin/env python3
"""Classify the five real frames pulled from the series and assert the answer.

These are not drawn by the fixture builder. They are frames out of two real
episodes, and they are the reason the classifier is a shape test on the ink and
not a colour test on the left edge: a terminal emulator is a dark rectangle
whose left edge is a dark uniform vertical rule, exactly like a station spine.

  ep02-live-terminal.png    a live terminal: a shell prompt and curl output
  ep02-live-terminal-2.png  a live terminal: a POST and the server's answer
  ep07-card-question.png    a real TRACE card, beat 01
  ep07-live-json.png        a live terminal: JSON from the lab, full width
  ep00-live-terminal-prompt.png    a live terminal whose text starts at 2.9% of the width:
                            outside a fixed 2% band, at the margin by any human reading
  ep00-live-terminal-prompt-2.png  the same stretch of Ep 0, one beat later
  ep00-card-limits.png      a real card, beat 09, with the amber numeral and the ticks
  ep00-card-section-break.png  a real card with no beat numeral and no ticks, and, in the
                            rendered file, no hairline rail and no spine either: only the
                            series mark in the bottom band and an inset stage
  ep00-card-gate-four-sentences.png  the gate card: four numbered Arabic sentences
                            beside a terminal panel
  ep01-browser-login.png    the lab in a real browser: a dark tab strip and address bar
                            over a light page. Live, because the application is on screen
                            and no series chrome is anywhere on it
  ep02-empty.png            a near-empty frame: one amber tick, nothing else
"""

import functools
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.dirname(HERE))

import ocr  # noqa: E402
import probe  # noqa: E402

EXPECTED = [
    ("ep02-live-terminal.png", probe.LIVE),
    ("ep02-live-terminal-2.png", probe.LIVE),
    ("ep07-card-question.png", probe.CARD),
    ("ep07-live-json.png", probe.LIVE),
    ("ep00-live-terminal-prompt.png", probe.LIVE),
    ("ep00-live-terminal-prompt-2.png", probe.LIVE),
    ("ep00-card-limits.png", probe.CARD),
    ("ep00-card-section-break.png", probe.CARD),
    ("ep00-card-gate-four-sentences.png", probe.CARD),
    ("ep01-browser-login.png", probe.LIVE),
    ("ep02-empty.png", probe.EMPTY),
]


def main() -> int:
    tessdata = os.environ.get("TESSDATA", "/downloads/tessdata")
    ocr_fn = functools.lru_cache(maxsize=64)(
        lambda p, psm=3: ocr.run_ocr(p, tessdata=tessdata, psm=psm))
    real_dir = os.path.join(HERE, "real")
    absent = [n for n, _ in EXPECTED if not os.path.isfile(os.path.join(real_dir, n))]
    if absent:
        print(f"  SKIP  {len(absent)} of {len(EXPECTED)} real frames are not in this checkout.")
        print("        They are frames out of unpublished episodes, so they are not in this")
        print("        public repository. The calibration set ships in the gate release tarball")
        print("        as episode-gate/tests/real/, and tests/ASSETS.md says what each frame is")
        print("        for. Nothing was classified and nothing failed.")
        return 0

    bad = 0
    for name, want in EXPECTED:
        path = os.path.join(HERE, "real", name)
        label, sig, note = probe.classify(path, ocr_fn)
        mark = "ok  " if label == want else "FAIL"
        if label != want:
            bad += 1
        print(f"  {mark} {name:26s} -> {label:9s} (want {want})"
              f"  ink={sig['ink_frac'] * 100:.2f}% left={sig['left_ink'] * 100:.2f}%"
              f" rail={sig['rail']} lower={sig['lower_rule']} amber={sig['amber_lower']:.5f}"
              + (f"  [{note}]" if note else ""))
    if bad:
        print(f"{bad} real frame(s) classified wrong")
        return 1
    print("all eleven real frames classified correctly")
    return 0


if __name__ == "__main__":
    sys.exit(main())
