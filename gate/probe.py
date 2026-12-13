"""Frame sampling and the live / card classifier.

The classifier answers one question per sampled frame: is the application
itself on screen, or is this a TRACE card?

It is built on the *shape of the ink*, not on the colour of the left edge.
That distinction is the whole check: a terminal emulator is a dark rectangle
whose left edge is a dark uniform vertical rule, which is exactly what the
station spine looks like. Colour cannot separate them. Geometry can:

  LIVE      text starts at the left margin and runs into the frame, with no
            hairline rail across the top and no lower third.
  CARD      the series chrome: a hairline rail across the top, a lower third
            with a rule above it and the amber beat number in it, and content
            inset to the right of a narrow spine.
  EMPTY     essentially nothing on the frame: under a quarter of one percent of
            the pixels carry any ink. That is not ambiguous, it is a defect in
            the cut, and it is reported as a failure with its timestamp.
  AMBIGUOUS only when the shape is genuinely neither: a fade or transition with
            the chrome half drawn, or a frame the shape test cannot place and
            the OCR tie-break cannot either. These are listed for a human and
            are never counted as live.

Structural signals are normalised to the frame's own size, so 720p, 1080p and
1440p renders classify the same way, and light frames (a rendered page, a
browser window) are read with an inverted ink mask.
"""

from __future__ import annotations

import json
import os
import re
import hashlib
import subprocess
import tempfile
from dataclasses import dataclass, field

import numpy as np
from PIL import Image

LIVE, CARD, EMPTY, AMBIGUOUS = "live", "card", "empty", "ambiguous"
UNMEASURABLE = "unmeasurable"  # no frame to read at all: not the same as ambiguous

AMBER = np.array([0xF5, 0xC4, 0x51])

# ---------------------------------------------------------------- the classifier's numbers
# Every one of these decides a label, and a label decides the live ratio. They are named
# here so that they can be indexed, owned and deleted by name; before this they were
# literals inside a comparison and no search could find them.
#
# Two kinds, and the difference is not cosmetic:
#   CALIBRATED - the number separates two classes in tests/real/, and the frame it
#                separates them on is named beside it. That is a reason of a kind.
#   NO STATED REASON - the number is carried over from the first version of the
#                classifier and no frame, measurement or argument is recorded for why it
#                is that value rather than another. These are the deletion candidates in
#                the audit, and deleting any of them changes the live ratio.
LIGHT_FRAME_LUM = 140        # no stated reason: a frame with a median luminance above this is "light"
INK_DARK_DELTA = 40          # no stated reason: on a dark frame, ink is this far below the median
INK_LIGHT_DELTA = 28         # no stated reason: on a light frame, ink is this far above the median
TEXT_COLUMN_DENSITY = 0.02   # calibrated: a column crossing several lines of type (ep02-live-terminal.png)
DECILE_INK_MIN = 0.002       # no stated reason: a tenth of the width carrying more ink than this is a text band
RULE_MIN_ABOVE_BG = 5        # no stated reason: a hairline rule sits this far above the median
RULE_MAX_LUM = 130           # no stated reason: brighter than this is a page edge, not a rule
RULE_MAX_STD = 14            # no stated reason: a uniform row is a rule; a row with more variation is content
RULE_MIN_SPAN = 0.80         # no stated reason: a rule runs across this share of the width
RAIL_TOP = 0.02              # calibrated: the card rail sits between these fractions of the height
RAIL_BOTTOM = 0.16
LOWER_RULE_TOP = 0.66        # calibrated: the lower rule sits between these fractions
LOWER_RULE_BOTTOM = 0.93
AMBER_BAND_TOP = 0.70        # calibrated: the amber accent is in the bottom third
AMBER_TOLERANCE = 90         # no stated reason: sum of absolute RGB difference counted as the accent colour
SPINE_WIDTH = 0.015          # no stated reason: the left column band a station spine lives in
SPINE_MIN_CONTRAST = 6       # no stated reason: a spine differs from the frame by this many levels
SPINE_MAX_STD = 12           # no stated reason: a spine is uniform
SPINE_COLUMN_TOL = 10        # no stated reason: a column within this of its own mean counts as uniform
LIGHT_SPREAD_MIN = 4         # calibrated: a rendered page carries text bands in this many tenths (ep01-browser-login.png)
MARGIN_SPREAD_MIN = 3        # calibrated: content at the margin carries text bands in this many tenths
CARD_MIN_INK = 0.005         # no stated reason: below this a frame with chrome is not a card
SPINE_FRACTION_MIN = 0.5     # no stated reason: half a column uniform is a spine

# Thresholds, all measured on real frames from the series (see tests/real/).
EMPTY_INK = 0.0025        # ink over the whole frame: an empty frame is 0.05%
MARGIN_PCT = 8.0          # text this close to the left edge is content at the margin


@dataclass
class FrameSample:
    t: float
    path: str
    label: str
    signals: dict
    note: str = ""


@dataclass
class LiveReport:
    samples: list[FrameSample]
    spans: list[dict]
    live_seconds: float
    card_seconds: float
    empty_seconds: float
    ambiguous_seconds: float
    total_seconds: float
    live_pct: float
    content_pct: float
    ambiguous: list[FrameSample] = field(default_factory=list)
    empties: list[FrameSample] = field(default_factory=list)
    changes: list[float] = field(default_factory=list)   # % of picture changed since the sample before

    def as_dict(self) -> dict:
        return {
            "live_seconds": round(self.live_seconds, 2),
            "card_seconds": round(self.card_seconds, 2),
            "empty_seconds": round(self.empty_seconds, 2),
            "ambiguous_seconds": round(self.ambiguous_seconds, 2),
            "total_seconds": round(self.total_seconds, 2),
            "live_pct": round(self.live_pct, 2),
            "content_pct": round(self.content_pct, 2),
            "spans": self.spans,
            "picture_changes": [None if c != c else round(c, 4) for c in self.changes],
            "held_spans": held_spans(self.samples, self.changes, self.total_seconds),
            "samples": [
                {"t": round(s.t, 2), "label": s.label, "note": s.note,
                 "signals": {k: (round(v, 4) if isinstance(v, float) else v)
                             for k, v in s.signals.items()}}
                for s in self.samples
            ],
        }


def ffprobe_duration(path: str) -> float:
    out = subprocess.run(
        ["ffprobe", "-v", "error", "-show_entries", "format=duration",
         "-of", "default=nw=1:nk=1", path],
        capture_output=True, text=True, check=True,
    ).stdout.strip()
    return float(out)


def extract_frame(video: str, t: float, out_path: str) -> str:
    subprocess.run(
        ["ffmpeg", "-y", "-v", "error", "-ss", f"{t:.3f}", "-i", video,
         "-frames:v", "1", "-pix_fmt", "rgb24", out_path],
        check=True, capture_output=True,
    )
    return out_path


def _load(path: str) -> np.ndarray:
    with Image.open(path) as im:
        return np.asarray(im.convert("RGB"), dtype=np.int16)


def dhash(path: str, size: int = 8) -> int:
    with Image.open(path) as im:
        g = im.convert("L").resize((size + 1, size), Image.BILINEAR)
        a = np.asarray(g, dtype=np.int16)
    bits = (a[:, 1:] > a[:, :-1]).flatten()
    out = 0
    for b in bits:
        out = (out << 1) | int(b)
    return out


def shape_signals(path: str) -> dict:
    """Geometry of the ink and of the rules. No OCR."""
    a = _load(path)
    h, w, _ = a.shape
    lum = a.mean(axis=2)
    med = float(np.median(lum))
    light = med > LIGHT_FRAME_LUM

    # ink: text and content against the frame's own background
    if light:
        ink = lum < med - INK_DARK_DELTA
    else:
        ink = lum > med + INK_LIGHT_DELTA

    ink_frac = float(ink.mean())
    left_band = ink[:, : max(1, int(0.02 * w))]
    left_ink = float(left_band.mean())
    inset_band = ink[:, int(0.006 * w): max(int(0.006 * w) + 1, int(0.04 * w))]
    inset_ink = float(inset_band.mean())
    deciles = [float(ink[:, i * w // 10:(i + 1) * w // 10].mean()) for i in range(10)]
    # leftmost column that carries text rather than a speck: 2% of the height
    # means the column crosses several lines of type
    col_density = ink.mean(axis=0)
    dense = np.where(col_density >= TEXT_COLUMN_DENSITY)[0]
    leftmost_text_pct = round(100.0 * float(dense[0]) / w, 2) if dense.size else 100.0
    spread = sum(1 for d in deciles if d > DECILE_INK_MIN)

    # hairline rules: uniform rows, brighter than the background, not a page
    rules: list[tuple[int, float]] = []
    for y in range(h):
        row = lum[y]
        m = float(row.mean())
        if m <= med + RULE_MIN_ABOVE_BG or m > RULE_MAX_LUM or float(row.std()) >= RULE_MAX_STD:
            continue
        span = float((row > med + 3).mean())
        if span > RULE_MIN_SPAN:
            rules.append((y, span))
    rail = any(RAIL_TOP * h <= y <= RAIL_BOTTOM * h for y, _ in rules)
    lower_rule = any(LOWER_RULE_TOP * h <= y <= LOWER_RULE_BOTTOM * h for y, _ in rules)

    # amber accent, which the lower third always carries
    band = a[int(AMBER_BAND_TOP * h):, :]
    amber = np.abs(band - AMBER).sum(axis=2) < AMBER_TOLERANCE
    amber_lower = float(amber.mean())
    ticks = _count_ticks(amber, h)

    spine = 0.0
    for x in range(max(2, int(SPINE_WIDTH * w))):
        col = lum[:, x]
        m, sd = float(col.mean()), float(col.std())
        if abs(m - med) >= SPINE_MIN_CONTRAST and sd < SPINE_MAX_STD:
            spine = max(spine, float(np.mean(np.abs(col - m) < SPINE_COLUMN_TOL)))
    return {
        "spine": round(spine, 3),
        "median_lum": round(med, 1),
        "light_frame": light,
        "ink_frac": round(ink_frac, 5),
        "left_ink": round(left_ink, 4),
        "leftmost_text_pct": leftmost_text_pct,
        "inset_ink": round(inset_ink, 4),
        "spread": spread,
        "rail": rail,
        "lower_rule": lower_rule,
        "amber_lower": round(amber_lower, 6),
        "ticks": ticks,
        "rules": [round(y / h, 3) for y, _ in rules][:8],
    }


def _count_ticks(amber: np.ndarray, h: int) -> int:
    """Short vertical marks along the bottom of the lower third."""
    zone = amber[int(0.88 * amber.shape[0]):, : amber.shape[1] // 2]
    if not zone.any():
        return 0
    cols = zone.sum(axis=0) > max(1, zone.shape[0] * 0.30)
    ticks, run = 0, 0
    for v in cols:
        if v:
            run += 1
        elif run:
            ticks += 1
            run = 0
    return ticks


PROMPT = re.compile(
    r"(?:[\w.-]+@[\w.-]+[:~]|^\s*[$#>]\s|\blab\s*[$#]\s|\bnpm (?:start|test|run)\b"
    r"|\bnode src/|\bcurl\s+-|HTTP/1\.[01]\s+\d{3}|listening on)", re.I)
URL = re.compile(r"(localhost:\d+|127\.0\.0\.1:\d+|https?://[\w.-]+)", re.I)


def _strip_text(ocr_fn, path: str, y0: float, y1: float) -> str:
    import ocr as ocr_mod

    with Image.open(path) as im:
        w, h = im.size
    # the temp name must identify the source frame as well as the strip: two
    # frames sharing a crop path would share an OCR result through the cache
    tag = hashlib.md5(path.encode()).hexdigest()[:10]
    tmp = os.path.join(tempfile.gettempdir(), f"strip-{tag}-{int(y0 * 100)}-{int(y1 * 100)}.png")
    ocr_mod.crop(path, (0, int(y0 * h), w, int(y1 * h)), tmp)
    try:
        return ocr_fn(tmp, psm=6).text
    finally:
        if os.path.exists(tmp):
            os.unlink(tmp)


MARK = re.compile(r"(TRACE|EPISODE|أثر|الحلقة|الحلقه|NILESHOP|SECURITY\s+LAB"
                    r"|THE\s+GATE|THE\s+BAR|THE\s+REQUEST|TWO\s+REQUESTS|WHAT\s+THIS\s+SERIES"
                    r"|WHAT\s+IT\s+PLANTS|EP\s*0)", re.I)
# The second card shape in the series: kicker top right, headline centred, a short
# rule, a lead, and the foot line bottom left. It carries no rail and no lower
# third, so the chrome rule cannot see it; the foot mark and the kicker are its
# equivalent evidence, and two marks are still required.
OURS_MARKS = {"NILESHOP", "SECURITY LAB"}
# The vocabulary that can only come from this series own chrome: the foot line
# and the card kickers. A single one of these is evidence on its own.
# TRIED AND REJECTED, do not re-add without a better test: accepting a single mark
# from this vocabulary for the second shape. NILESHOP had to come out of the list
# because the shop's login page carries it and a live browser frame became a card.
# Without it the rule still turned the two live readings crops at 1:33 and 1:35 into
# cards, so card rose while live fell (61.1 -> 58.7 %). The pair rule above holds:
# ambiguous 44.3 -> 6.0 s with live unchanged.
KICKER_MARKS = {"SECURITY LAB", "THE GATE", "THE BAR", "THE REQUEST",
                "TWO REQUESTS", "WHAT THIS SERIES", "WHAT IT PLANTS", "EP 0"}
LEFT_PROMPT = re.compile(r"^\W{0,2}(?:[\w.\-]+@[\w.\-]+[:~]|\$|#|>|\w+\s*[$#]\s)", re.M)


def left_prompt(ocr_fn, path: str) -> bool:
    """A prompt token at the left margin: the strongest live signal there is.

    Read from the left 15% of the frame only, so a terminal panel inside a card
    (which sits in the stage, to the right of the spine) cannot fake it.
    """
    import ocr as ocr_mod

    with Image.open(path) as im:
        w, h = im.size
    tag = hashlib.md5(path.encode()).hexdigest()[:10]
    tmp = os.path.join(tempfile.gettempdir(), f"left-{tag}.png")
    ocr_mod.crop(path, (0, 0, int(0.15 * w), h), tmp)
    try:
        text = ocr_fn(tmp, psm=6).text
    finally:
        if os.path.exists(tmp):
            os.unlink(tmp)
    for line in text.splitlines():
        if LEFT_PROMPT.search(line.strip()):
            return True
    return False


def series_marks(ocr_fn, path: str) -> set[str]:
    """The series mark lives in the top rail and in the bottom band.

    It is the one piece of chrome every card variant carries, including the
    section-break slide that has no beat numeral and no ticks and, in the
    rendered file, no hairline at all.

    Two distinct marks are required, not one. A single OCR hit for "EPISODE" can
    come out of a browser page's footer; "EPISODE 0" and "TRACE" together cannot
    come out of anything but a card.
    """
    found: set[str] = set()
    for y0, y1 in ((0.0, 0.20), (0.70, 1.0)):
        try:
            text = _strip_text(ocr_fn, path, y0, y1)
        except Exception:
            continue
        for m in MARK.finditer(text):
            w = m.group(1).upper()
            if w.startswith("الحلق"):
                w = "الحلقة"
            found.add(w)
    return found


# The content margin is not a constant. It is where the surface's own text begins, passed in by
# the caller, because a threshold derived from one renderer's origin and applied to another
# renderer's frames classifies the second surface by the first one's geometry.
def classify(path: str, ocr_fn, margin_pct: float | None = None) -> tuple[str, dict, str]:
    s = shape_signals(path)
    if s["ink_frac"] < EMPTY_INK:
        return EMPTY, s, (f"{s['ink_frac'] * 100:.2f}% of the frame carries any ink: "
                          f"the screen is essentially blank")

    # the full chrome: rail, a rule above the lower third, amber in the lower
    # third. The beat numeral and the nine ticks are optional by design.
    full_chrome = s["rail"] and s["lower_rule"] and s["amber_lower"] > 0
    s["full_chrome"] = full_chrome
    if full_chrome:
        note = "card chrome with a light capture inside the stage" if s["light_frame"] else ""
        return CARD, s, note

    # a prompt at the left margin is the same evidence a human uses
    if left_prompt(ocr_fn, path):
        s["prompt"] = True
        return LIVE, s, "shell prompt at the left margin"

    # the mark is checked before the light-frame rule, so a card whose stage
    # holds a large screenshot is still a card
    marks = series_marks(ocr_fn, path)
    s["marks"] = ",".join(sorted(marks))
    if len(marks) >= 2:
        if marks and marks <= OURS_MARKS:
            return CARD, s, ("NILESHOP card shape: foot mark read in the bottom band, "
                             "no rail and no lower third by design")
        return CARD, s, (f"no hairline chrome detected, but the series marks "
                         f"({', '.join(sorted(marks))}) are in the rail and the bottom band")

    if s["light_frame"] and s["spread"] >= LIGHT_SPREAD_MIN:
        return LIVE, s, "light frame: a rendered page with no series chrome"

    # content at the margin: where the leftmost text column sits, not how much
    # ink a fixed band happens to catch
    if s["leftmost_text_pct"] <= (MARGIN_PCT if margin_pct is None else margin_pct) and s["spread"] >= MARGIN_SPREAD_MIN:
        return LIVE, s, f"text starts {s['leftmost_text_pct']:.1f}% from the left edge"
    if s["ink_frac"] >= CARD_MIN_INK and (s["rail"] or s["lower_rule"] or s["spine"] > SPINE_FRACTION_MIN):
        return CARD, s, "chrome present, no series mark read"
    return AMBIGUOUS, s, ("one piece of chrome and nothing else, or content with no chrome "
                          "and no text near the left edge")


# A held frame is measured on the picture, not on the label: two samples are the
# same held frame while barely any of the picture changed between them. The
# classification says what is on screen; this says whether it moved. Typing in a
# terminal changes a few characters (a fraction of a percent of the frame);
# compression noise on a still screen changes nothing.
# The numbers below are the series' own measure, not the gate's opinion: 160x90 grey,
# a cell changed when it moves more than 6 levels, a hold ends when more than 0.3 % of
# the cells change. Every hold number this set has been built to came from that measure
# (main, 13 Dec), and a check that measures a different quantity is answering a different
# question while looking like this one.
HOLD_GRID = (160, 90)
HOLD_LEVEL = 6.0
HOLD_CHANGE_PCT = 0.3


def band_mask(shape: tuple[int, int], t: float, band: dict, src_shape: tuple[int, int] | None = None) -> np.ndarray:
    """True on the grid cells covered by a moving overlay band at time t.

    An overlay that moves is not the screen teaching. A decoration that steps across a
    static picture makes every sampled pair differ, so the hold measure reads a quiet
    screen as busy. The measure therefore ignores the cells the band covers, in the frame
    before and the frame after: a pair whose only difference sits under the band is a
    held frame, and a row that survives only because of the band fails.

    `band` is {x, w, y0, dy, h, period} in SOURCE pixels; the cells are in HOLD_GRID.
    """
    gh, gw = shape
    sh, sw = src_shape or (1080, 1920)
    k = int(t // band.get("period", 2.5))
    y = band["y0"] + band.get("dy", 40) * k
    x0, x1 = band["x"], band["x"] + band["w"]
    y0, y1 = y, y + band["h"]
    cx0, cx1 = int(x0 * gw / sw), int(np.ceil(x1 * gw / sw))
    cy0, cy1 = int(y0 * gh / sh), int(np.ceil(y1 * gh / sh))
    m = np.zeros(shape, dtype=bool)
    m[max(0, cy0):max(0, min(gh, cy1)), max(0, cx0):max(0, min(gw, cx1))] = True
    return m


def dense_holds(video: str, duration: float, workdir: str, step: float = 0.25,
                pct: float | None = None, label: str = "live",
                band: dict | None = None) -> list[dict]:
    """Held frames measured the way the series measures them, at a quarter-second step.

    Sampling the classified frames every two seconds cannot resolve a 3.5 s bar - each
    duration is only accurate to about a second - and the classification pass is too
    expensive to run densely because it OCRs every sample. This pass extracts frames and
    nothing else, so it can be dense, and it uses the series' own grid, level and
    threshold rather than looser ones.

    Pass `band` to mask a moving overlay out of the measure: the cells the band covers at
    either sample are ignored, so a picture whose only change is the band counts as held.
    """
    pct = HOLD_CHANGE_PCT if pct is None else pct
    os.makedirs(workdir, exist_ok=True)
    raw = os.path.join(workdir, "dense.raw")
    fps = 1.0 / step
    subprocess.run(["ffmpeg", "-v", "error", "-y", "-i", video,
                    "-vf", f"fps={fps},scale={HOLD_GRID[0]}:{HOLD_GRID[1]},format=gray",
                    "-f", "rawvideo", raw], check=True)
    w, h = HOLD_GRID
    a = np.fromfile(raw, dtype=np.uint8).reshape(-1, h, w).astype(np.int16)
    if len(a) < 2:
        return []
    if band is None:
        ch = [(np.abs(a[i] - a[i - 1]) > HOLD_LEVEL).mean() * 100.0 for i in range(1, len(a))]
    else:
        ch = []
        for i in range(1, len(a)):
            diff = np.abs(a[i] - a[i - 1]) > HOLD_LEVEL
            mask = band_mask((h, w), i * step, band) | band_mask((h, w), (i - 1) * step, band)
            live_cells = ~mask
            n = int(live_cells.sum())
            ch.append(float(diff[live_cells].sum()) / n * 100.0 if n else 0.0)
    spans: list[dict] = []
    i = 0
    while i < len(a):
        j = i
        while j + 1 < len(a) and ch[j] <= pct:
            j += 1
        start = round(i * step, 2)
        end = round(min(duration, (j + 1) * step), 2)
        spans.append({"label": label, "start": start, "end": end,
                      "seconds": round(max(0.0, end - start), 2), "frames": j - i + 1})
        i = j + 1
    os.remove(raw)
    return spans


def frame_signature(path: str) -> np.ndarray:
    """A cheap, scale-free picture of the frame for comparing two samples."""
    with Image.open(path) as im:
        return np.asarray(im.convert("L").resize(HOLD_GRID, Image.BILINEAR), dtype=np.float32)


def picture_change(a: np.ndarray, b: np.ndarray, level: float = HOLD_LEVEL) -> float:
    """Percent of the picture that changed by more than `level` grey levels."""
    return float((np.abs(a - b) > level).mean() * 100.0)


def held_spans(samples: list[FrameSample], changes: list[float], duration: float,
               change_pct: float = HOLD_CHANGE_PCT) -> list[dict]:
    """Maximal runs of samples whose pictures barely change: the real held frames.

    A run covers a sample and every sample after it whose picture is within
    `change_pct` of the one before, so a cut, a scroll or a typed line ends the
    hold. The label of the first sample is carried for context only; it does not
    decide the span.
    """
    if not samples:
        return []
    spans: list[dict] = []
    i = 0
    n = len(samples)
    while i < n:
        j = i
        while j + 1 < n and j + 1 < len(changes) and changes[j + 1] == changes[j + 1] \
                and changes[j + 1] <= change_pct:
            j += 1
        start = 0.0 if i == 0 else samples[i].t
        end = samples[j + 1].t if j + 1 < n else duration
        inside = [c for c in changes[i + 1:j + 1] if c == c]
        spans.append({
            "label": samples[i].label,
            "start": round(start, 2),
            "end": round(end, 2),
            "seconds": round(max(0.0, end - start), 2),
            "samples": j - i + 1,
            "max_change_pct": round(max(inside), 4) if inside else 0.0,
        })
        i = j + 1
    return spans


def sample_live_ratio(video: str, duration: float, workdir: str, ocr_fn,
                      every: float = 2.0, max_samples: int = 1200,
                      first_at: float = 0.5,
                      margin_pct: float | None = None) -> LiveReport:
    os.makedirs(workdir, exist_ok=True)
    times = []
    t = first_at
    while t < duration - 0.05 and len(times) < max_samples:
        times.append(round(t, 3))
        t += every
    samples: list[FrameSample] = []
    changes: list[float] = []
    prev_sig = None
    for i, t in enumerate(times):
        p = os.path.join(workdir, f"s{i:05d}.png")
        if not os.path.exists(p):
            extract_frame(video, t, p)
        label, sig, note = classify(p, ocr_fn, margin_pct)
        samples.append(FrameSample(t=t, path=p, label=label, signals=sig, note=note))
        cur = frame_signature(p)
        changes.append(float("nan") if prev_sig is None else picture_change(prev_sig, cur))
        prev_sig = cur

    spans: list[dict] = []
    for i, s in enumerate(samples):
        # a sample stands for the interval around it, so the spans cover the
        # episode from 0 to the end rather than from the first sample
        end = samples[i + 1].t if i + 1 < len(samples) else duration
        if i == 0:
            s = FrameSample(t=0.0, path=s.path, label=s.label, signals=s.signals, note=s.note)
        if spans and spans[-1]["label"] == s.label:
            spans[-1]["end"] = round(end, 2)
            spans[-1]["seconds"] = round(spans[-1]["end"] - spans[-1]["start"], 2)
            spans[-1]["frames"] += 1
        else:
            spans.append({"label": s.label, "start": round(s.t, 2), "end": round(end, 2),
                          "seconds": round(end - s.t, 2), "frames": 1,
                          "note": s.note})
    totals = {LIVE: 0.0, CARD: 0.0, EMPTY: 0.0, AMBIGUOUS: 0.0}
    for sp in spans:
        totals[sp["label"]] += sp["seconds"]
    live_pct = 100.0 * totals[LIVE] / duration if duration else 0.0
    content_pct = 100.0 * (totals[LIVE] + totals[CARD]) / duration if duration else 0.0
    return LiveReport(
        samples=samples, spans=spans, live_seconds=totals[LIVE],
        card_seconds=totals[CARD], empty_seconds=totals[EMPTY],
        ambiguous_seconds=totals[AMBIGUOUS],
        total_seconds=duration, live_pct=live_pct, content_pct=content_pct,
        ambiguous=[s for s in samples if s.label == AMBIGUOUS],
        empties=[s for s in samples if s.label == EMPTY],
        changes=changes,
    )


def classify_segments(video: str, duration: float, workdir: str, ocr_fn,
                      segments: list[tuple[float, float]],
                      margin_pct: float | None = None) -> LiveReport:
    """Classify one frame per segment the timeline names, at the END of the segment.

    A sampled interval cannot see a segment shorter than the interval, and the run
    structure it builds hides the omission - a 3 s take inside a 51 s card beat is
    never sampled and the span either side of it reads as measured. The timeline
    already names every segment, so iterating it is exhaustive by construction and
    costs fewer frames than dense sampling. A beat is read at its end, not its start:
    reveals land late, and a frame taken at the start sees the state the beat began in.
    """
    os.makedirs(workdir, exist_ok=True)
    samples: list[FrameSample] = []
    spans: list[dict] = []
    for i, (a, b) in enumerate(segments):
        t = max(a, min(b - 0.05, duration - 0.05))
        p = os.path.join(workdir, f"g{i:05d}.png")
        if not os.path.exists(p):
            extract_frame(video, t, p)
        # A boundary pair can be a few milliseconds wide, and ffmpeg will not produce a
        # frame at every requested instant. Walk back inside the segment rather than
        # crashing: a segment with no extractable frame is reported as ambiguous with the
        # reason, which is a measurement of that segment rather than a hole in the run.
        for alt in (a, max(0.0, a - 0.05), max(0.0, b - 0.10)):
            if os.path.exists(p):
                break
            extract_frame(video, alt, p)
        if not os.path.exists(p):
            # Unmeasurable is not ambiguous. Ambiguous means a frame was read and could not
            # be classified; unmeasurable means there was no frame to read. Folding the two
            # together makes the ambiguous total mean "could not tell" and "could not see"
            # at once, and a case that almost never fires is a case nobody notices is
            # being miscounted.
            samples.append(FrameSample(t=t, path="", label=UNMEASURABLE,
                                       signals={}, note="no frame could be extracted"))
            spans.append({"label": UNMEASURABLE, "start": round(a, 2), "end": round(b, 2),
                          "seconds": round(b - a, 2), "frames": 1,
                          "note": "no frame could be extracted"})
            continue
        label, sig, note = classify(p, ocr_fn, margin_pct)
        samples.append(FrameSample(t=t, path=p, label=label, signals=sig, note=note))
        spans.append({"label": label, "start": round(a, 2), "end": round(b, 2),
                      "seconds": round(b - a, 2), "frames": 1, "note": note})
    totals = {LIVE: 0.0, CARD: 0.0, EMPTY: 0.0, AMBIGUOUS: 0.0, UNMEASURABLE: 0.0}
    for sp in spans:
        totals[sp["label"]] = totals.get(sp["label"], 0.0) + sp["seconds"]
    return LiveReport(
        samples=samples, spans=spans, live_seconds=totals[LIVE],
        card_seconds=totals[CARD], empty_seconds=totals[EMPTY],
        ambiguous_seconds=totals[AMBIGUOUS], total_seconds=duration,
        live_pct=100.0 * totals[LIVE] / duration if duration else 0.0,
        content_pct=100.0 * (totals[LIVE] + totals[CARD]) / duration if duration else 0.0,
        ambiguous=[s for s in samples if s.label == AMBIGUOUS],
        empties=[s for s in samples if s.label == EMPTY], changes=[])


def unique_card_frames(report: LiveReport, max_hamming: int = 2) -> list[FrameSample]:
    """One representative frame per visually distinct card, in time order."""
    out: list[FrameSample] = []
    seen: list[int] = []
    for s in report.samples:
        if s.label != CARD:
            continue
        h = dhash(s.path)
        if any(bin(h ^ o).count("1") <= max_hamming for o in seen):
            continue
        seen.append(h)
        out.append(s)
    return out


def write_sampled_manifest(report: LiveReport, path: str) -> None:
    with open(path, "w", encoding="utf-8") as f:
        json.dump(report.as_dict(), f, ensure_ascii=False, indent=1)
