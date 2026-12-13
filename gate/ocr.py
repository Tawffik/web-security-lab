"""Tesseract at full resolution, with word boxes.

The gate never downscales before OCR: Arabic at 1280x720 downscaled to 900px
wide comes back as question marks. Every crop this module hands to tesseract is
at the source frame's own pixel size.
"""

from __future__ import annotations

import os
import re
import shutil
import subprocess
import tempfile
from dataclasses import dataclass, field


DEFAULT_TESSDATA = "/downloads/tessdata"


class OcrUnavailable(RuntimeError):
    pass


def tessdata_dir(explicit: str | None = None) -> str:
    for cand in (explicit, os.environ.get("TESSDATA_PREFIX"), DEFAULT_TESSDATA):
        if cand and os.path.isdir(cand) and os.path.exists(os.path.join(cand, "ara.traineddata")):
            return cand
    raise OcrUnavailable(
        "no tessdata directory with ara.traineddata; pass --tessdata or set TESSDATA_PREFIX"
    )


def langs_for(tessdata: str) -> str:
    have = {f.split(".")[0] for f in os.listdir(tessdata) if f.endswith(".traineddata")}
    if "ara" not in have:
        raise OcrUnavailable(f"{tessdata} has no ara.traineddata")
    return "ara+eng" if "eng" in have else "ara"


@dataclass
class Word:
    text: str
    left: int
    top: int
    width: int
    height: int
    line: int
    conf: float

    @property
    def right(self) -> int:
        return self.left + self.width

    @property
    def bottom(self) -> int:
        return self.top + self.height

    @property
    def ycenter(self) -> float:
        return self.top + self.height / 2


@dataclass
class OcrResult:
    text: str
    words: list[Word] = field(default_factory=list)
    lines: list[str] = field(default_factory=list)

    def line_words(self) -> dict[int, list[Word]]:
        out: dict[int, list[Word]] = {}
        for w in self.words:
            out.setdefault(w.line, []).append(w)
        for ws in out.values():
            ws.sort(key=lambda w: w.left)
        return out


def prepare(image_path: str, out_path: str | None = None, dark_threshold: int = 110) -> str:
    """Returns a path to the OCR-ready image, written to a temp file."""
    """Invert a light-on-dark frame before OCR.

    Tesseract is trained on dark text on a light page. A terminal or a TRACE
    card is the opposite, so the frame is inverted rather than thresholded: a
    threshold throws away the thin strokes the code panel depends on.
    """
    from PIL import Image, ImageOps

    with Image.open(image_path) as im:
        g = im.convert("L")
        hist = g.histogram()
        total = sum(hist)
        acc, median = 0, 255
        for v, c in enumerate(hist):
            acc += c
            if acc >= total / 2:
                median = v
                break
        if median < dark_threshold:
            g = ImageOps.invert(g)
        out = out_path or tempfile.mkstemp(prefix="ocr-", suffix=".png")[1]
        g.save(out)
    return out


def run_ocr(image_path: str, tessdata: str | None = None, psm: int = 3,
            invert: str = "auto") -> OcrResult:
    """OCR one image, returning text, per-line text and word boxes."""
    tmp = None
    if invert == "auto":
        image_path = prepare(image_path)
        tmp = image_path
    td = tessdata_dir(tessdata)
    langs = langs_for(td)
    exe = shutil.which("tesseract")
    if not exe:
        raise OcrUnavailable("tesseract not on PATH")
    env = dict(os.environ, TESSDATA_PREFIX=td)
    proc = subprocess.run(
        [exe, image_path, "stdout", "-l", langs, "--psm", str(psm),
         "-c", "tessedit_create_tsv=1"],
        capture_output=True, text=True, env=env,
    )
    if proc.returncode != 0:
        raise OcrUnavailable(f"tesseract failed on {image_path}: {proc.stderr.strip()[:400]}")
    if tmp and os.path.exists(tmp):
        os.unlink(tmp)
    words: list[Word] = []
    lines: dict[int, list[Word]] = {}
    for row in proc.stdout.splitlines()[1:]:
        cols = row.split("\t")
        if len(cols) < 12:
            continue
        level, page, block, par, line, word_num, left, top, width, height, conf, text = cols[:12]
        if level != "5" or not text.strip():
            continue
        try:
            w = Word(text=text.strip(), left=int(left), top=int(top), width=int(width),
                     height=int(height), line=(int(block), int(par), int(line)),
                     conf=float(conf))
        except ValueError:
            continue
        if w.conf < 0:
            continue
        words.append(w)
        lines.setdefault(w.line, []).append(w)
    line_texts = []
    for key in sorted(lines):
        ws = sorted(lines[key], key=lambda w: w.left)
        line_texts.append(" ".join(w.text for w in ws))
    return OcrResult(text="\n".join(line_texts), words=words, lines=line_texts)


def crop(image_path: str, box: tuple[int, int, int, int], out_path: str) -> str:
    """Crop with PIL, no resampling, and write a PNG."""
    from PIL import Image

    with Image.open(image_path) as im:
        im.crop(box).save(out_path)
    return out_path


def has_arabic(s: str) -> bool:
    return bool(re.search(r"[\u0600-\u06FF\u0750-\u077F\uFB50-\uFDFF\uFE70-\uFEFF]", s))


def has_latin(s: str) -> bool:
    return bool(re.search(r"[A-Za-z]", s))


def arabic_ratio(s: str) -> float:
    letters = [c for c in s if c.isalpha()]
    if not letters:
        return 0.0
    ar = sum(1 for c in letters if has_arabic(c))
    return ar / len(letters)
