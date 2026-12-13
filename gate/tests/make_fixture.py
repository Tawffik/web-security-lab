#!/usr/bin/env python3
"""Build the fixtures the gate is tested against.

Two episodes, both synthetic but built the way the real ones are built: TRACE
cards rendered at 1920x1080 with the series chrome, live frames rendered as a
terminal and a browser, an mp4 cut from those frames, and a narration track
placed at the times the timeline says.

  ep-good  60% live, code cards whose gutter numbers match the lab, no
           placeholders, three voiced lines on their marks. Every check must
           pass.
  ep-bad   every failure the gate exists to catch: 100% cards, a card whose
           gutter says 51 for the line the file has at 81, a card rendering
           "undefined", one line 120 ms late, one line never voiced, and a file
           0.5 s longer than its plan.

The audio is a public-domain speech sample (whisper.cpp's jfk.wav) cut into
lines, because the gate's sync check needs real speech to transcribe.
"""

from __future__ import annotations

import json
import os
import re
import shutil
import subprocess
import sys
import wave

import numpy as np
from PIL import Image, ImageDraw, ImageFont
import arabic_reshaper
from bidi.algorithm import get_display

HERE = os.path.dirname(os.path.abspath(__file__))
OUT = os.path.join(HERE, "fixtures")
W, H = 1920, 1080
FPS = 30

BG = (0x0A, 0x0E, 0x13)
PANEL = (0x11, 0x1A, 0x22)
RULE = (0x22, 0x30, 0x3C)
RULE2 = (0x2E, 0x40, 0x50)
INK = (0xEA, 0xF1, 0xF7)
INK2 = (0xC3, 0xD2, 0xDE)
MUTED = (0x8C, 0xA0, 0xB0)
AMBER = (0xF5, 0xC4, 0x51)
CODE = (0xBF, 0xD3, 0xE1)

AR = "/usr/share/fonts/truetype/noto/NotoSansArabic-Regular.ttf"
ARB = "/usr/share/fonts/truetype/noto/NotoSansArabic-SemiBold.ttf"
MONO = "/usr/share/fonts/truetype/dejavu/DejaVuSansMono.ttf"


def f(path, size):
    return ImageFont.truetype(path, size)


def ar(text, size, bold=False):
    shaped = arabic_reshaper.reshape(text)
    return get_display(shaped), f(ARB if bold else AR, size)


def right_text(d, x_right, y, text, font, fill):
    w = d.textlength(text, font=font)
    d.text((x_right - w, y), text, font=font, fill=fill)


def trace_chrome(d, ep, station, beat_no, beat_ar, beat_en, claim):
    d.rectangle([0, 0, W, H], fill=BG)
    # station spine + rail
    d.rectangle([0, 0, 1, H], fill=RULE)
    d.rectangle([0, 95, W, 96], fill=RULE)
    d.rectangle([0, 540, 5, 545], fill=AMBER)
    m22 = f(MONO, 22)
    d.text((96, 40), f"EP {ep:02d} · ", font=m22, fill=MUTED)
    right_text(d, W - 96, 40, "TRACE · اثر", m22, AMBER)
    # lower third
    d.rectangle([0, 855, W, 856], fill=RULE)
    m40 = f(MONO, 40)
    d.text((96, 884), f"{beat_no:02d}", font=m40, fill=AMBER)
    t, fa = ar(beat_ar, 46, bold=True)
    d.text((200, 880), t, font=fa, fill=INK)
    t2, fa2 = ar(claim, 32)
    d.text((200, 940), t2, font=fa2, fill=MUTED)
    m18 = f(MONO, 18)
    d.text((200, 1000), beat_en, font=m18, fill=RULE2)
    # nine ticks
    for i in range(9):
        x = 96 + i * 26
        col = AMBER if i == beat_no - 1 else RULE2
        d.rectangle([x, 1030, x + 3, 1044], fill=col)
    return d


def code_panel(d, path_label, lines, hit_index=None, start=1):
    box = (96, 250, W - 96, 800)
    d.rectangle(box, fill=PANEL)
    d.rectangle([box[0], box[1], box[2], box[1] + 1], fill=RULE)
    d.rectangle([box[0], box[3] - 1, box[2], box[3]], fill=RULE)
    m20 = f(MONO, 20)
    d.text((box[0] + 24, box[1] - 34), path_label, font=m20, fill=AMBER)
    mg = f(MONO, 32)
    mc = f(MONO, 32)
    y = box[1] + 40
    for i, text in enumerate(lines):
        n = start + i
        if hit_index is not None and i == hit_index:
            d.rectangle([box[0] + 2, y - 6, box[2] - 2, y + 40], fill=(0x2A, 0x25, 0x14))
            d.rectangle([box[0] + 2, y - 6, box[0] + 6, y + 40], fill=AMBER)
        num = str(n)
        nw = d.textlength(num, font=mg)
        d.text((box[0] + 130 - nw, y), num, font=mg, fill=MUTED)
        d.text((box[0] + 160, y), text, font=mc, fill=CODE)
        y += 46
    return d


def card(path, ep=2, station=2, beat_no=3, beat_ar="الافتراض", beat_en="the assumption, on the line",
         claim="السطر اللي بياخد الهوية من الـarguments", headline=None, code=None,
         say=None, values=None):
    im = Image.new("RGB", (W, H), BG)
    d = ImageDraw.Draw(im)
    trace_chrome(d, ep, station, beat_no, beat_ar, beat_en, claim)
    if headline:
        t, fa = ar(headline, 60, bold=True)
        right_text(d, W - 96, 130, t, fa, INK)
    if code:
        code_panel(d, code["path"], code["lines"], code.get("hit"), code.get("start", 1))
    y = 830
    if say:
        t, fa = ar(say, 34)
        right_text(d, W - 96, y - 40, t, fa, INK2)
    if values:
        mv = f(MONO, 26)
        yy = 470
        for k, v in values.items():
            d.text((130, yy), f"{k}: {v}", font=mv, fill=CODE)
            yy += 40
    im.save(path)
    return path


def terminal(path, lines):
    im = Image.new("RGB", (W, H), (0x0C, 0x0C, 0x0C))
    d = ImageDraw.Draw(im)
    d.rectangle([0, 0, W, 44], fill=(0x1A, 0x1A, 0x1A))
    d.text((24, 12), "sandbox@lab: ~/security-lab", font=f(MONO, 22), fill=(0xC8, 0xC8, 0xC8))
    m = f(MONO, 28)
    y = 90
    for kind, text in lines:
        col = {"cmd": (0x9C, 0xDC, 0xFE), "out": (0xD0, 0xD0, 0xD0),
               "good": (0x45, 0xD9, 0xA0), "bad": (0xFF, 0x5B, 0x6E)}.get(kind, (0xD0, 0xD0, 0xD0))
        # a real terminal starts its text at the left margin, not inset
        d.text((4, y), text, font=m, fill=col)
        y += 40
    im.save(path)
    return path


def browser(path, url, title, body):
    im = Image.new("RGB", (W, H), (0xFF, 0xFF, 0xFF))
    d = ImageDraw.Draw(im)
    d.rectangle([0, 0, W, 96], fill=(0xE8, 0xEA, 0xED))
    d.rounded_rectangle([20, 10, 460, 44], radius=8, fill=(0xD6, 0xD9, 0xDD))
    d.text((36, 17), title, font=f(MONO, 20), fill=(0x20, 0x20, 0x20))
    d.rounded_rectangle([480, 10, 1600, 44], radius=14, fill=(0xFF, 0xFF, 0xFF))
    d.text((500, 17), url, font=f(MONO, 20), fill=(0x30, 0x30, 0x30))
    d.text((120, 150), body["h1"], font=f(MONO, 52), fill=(0x11, 0x11, 0x11))
    y = 240
    for row in body["rows"]:
        d.text((140, y), row, font=f(MONO, 30), fill=(0x22, 0x22, 0x22))
        y += 50
    im.save(path)
    return path


# ------------------------------------------------------------------ lab file

def build_lab(root: str) -> str:
    p = os.path.join(root, "src", "features", "s2.js")
    os.makedirs(os.path.dirname(p), exist_ok=True)
    lines = []
    for i in range(1, 121):
        if i == 50:
            lines.append("// pricing helpers")
        elif i == 51:
            lines.append("")
        elif i == 52:
            lines.append("function priceOf(item, quantity) {")
        elif i == 80:
            lines.append("")
        elif i == 81:
            lines.append("  const total = item.price_cents * quantity;")
        elif i == 82:
            lines.append("  return total;")
        elif i == 91:
            lines.append("  const shipped = item.price_cents + fee_cents;")
        elif i == 60:
            lines.append("  const fee = item.shipping_cents || 0;")
        else:
            lines.append(f"  // line {i}")
    with open(p, "w", encoding="utf-8") as fh:
        fh.write("\n".join(lines) + "\n")
    return root


# ---------------------------------------------------------------- audio/video

def read_wav(path: str) -> tuple[int, np.ndarray]:
    with wave.open(path, "rb") as w:
        rate, n, ch = w.getframerate(), w.getnframes(), w.getnchannels()
        raw = w.readframes(n)
    a = np.frombuffer(raw, dtype=np.int16).astype(np.float32) / 32768.0
    if ch == 2:
        a = a.reshape(-1, 2).mean(axis=1)
    return rate, a


def resample(a: np.ndarray, src: int, dst: int) -> np.ndarray:
    n = int(round(len(a) * dst / src))
    x = np.linspace(0, len(a) - 1, n)
    return np.interp(x, np.arange(len(a)), a).astype(np.float32)


def write_wav(path: str, rate: int, a: np.ndarray) -> str:
    a = np.clip(a, -1, 1)
    with wave.open(path, "wb") as w:
        w.setnchannels(1)
        w.setsampwidth(2)
        w.setframerate(rate)
        w.writeframes((a * 32767).astype(np.int16).tobytes())
    return path


def cfr_flag() -> list[str]:
    """The constant-frame-rate flag for the ffmpeg that is actually here.

    -fps_mode arrived in ffmpeg 5.1. -vsync cfr does the same job and is still
    accepted on 5, 6 and 7, so it is the fallback on 4.x. FFMPEG_FPS_MODE=legacy
    forces the fallback, which is how the 4.4 path is tested on a newer box.
    """
    forced = os.environ.get("FFMPEG_FPS_MODE", "").lower()
    if forced == "legacy":
        return ["-vsync", "cfr"]
    if forced == "modern":
        return ["-fps_mode", "cfr"]
    try:
        out = subprocess.run(["ffmpeg", "-version"], capture_output=True, text=True).stdout
    except Exception:
        return ["-vsync", "cfr"]
    m = re.search(r"ffmpeg version n?(\d+)\.(\d+)", out)
    if not m:
        return ["-vsync", "cfr"]
    if (int(m.group(1)), int(m.group(2))) >= (5, 1):
        return ["-fps_mode", "cfr"]
    return ["-vsync", "cfr"]


def trim_silence(clip: np.ndarray, floor: float = 0.02) -> np.ndarray:
    """Cut the quiet head and tail so the speech starts on the first sample."""
    peak = float(np.abs(clip).max()) or 1.0
    idx = np.where(np.abs(clip) > peak * floor)[0]
    if idx.size == 0:
        return clip
    return clip[idx[0]: idx[-1] + 1]


def build_video(shots, out_path: str):
    """shots: [(png, seconds)] -> mp4 whose length is exactly sum(seconds)."""
    cmd = ["ffmpeg", "-y", "-v", "error"]
    for png, secs in shots:
        cmd += ["-loop", "1", "-t", f"{secs:.3f}", "-i", png]
    parts = "".join(f"[{i}:v]" for i in range(len(shots)))
    cmd += ["-filter_complex", f"{parts}concat=n={len(shots)}:v=1:a=0[v]",
            "-map", "[v]"] + cfr_flag() + ["-r", str(FPS),
            "-pix_fmt", "yuv420p", "-c:v", "libx264", "-preset", "veryfast",
            "-tune", "stillimage", out_path]
    subprocess.run(cmd, check=True, capture_output=True)
    return out_path


def mux(video: str, wav: str, out_path: str, duration: float):
    subprocess.run(
        ["ffmpeg", "-y", "-v", "error", "-i", video, "-i", wav,
         "-c:v", "copy", "-c:a", "aac", "-b:a", "128k", "-t", f"{duration:.3f}",
         "-movflags", "+faststart", out_path],
        check=True, capture_output=True)
    return out_path


def main():
    if os.path.isdir(OUT):
        shutil.rmtree(OUT)
    os.makedirs(OUT, exist_ok=True)
    lab = build_lab(os.path.join(OUT, "lab"))
    jfk = sys.argv[1] if len(sys.argv) > 1 else "/downloads/jfk.wav"
    rate, speech = read_wav(jfk)
    rate = 48000
    speech = resample(read_wav(jfk)[1], read_wav(jfk)[0], rate)

    # Cut on the sentence boundaries of the source, not at fixed marks: the gap between
    # the two sentences runs 7.56-8.18 s and the last word ends at 10.98. A 2.26 s slice
    # that claims a whole sentence makes the fixture declare words its own audio does not
    # contain, and the sync check then fails it for missing text rather than for the defect
    # the fixture was built to carry.
    # Two lines that share no phrase. The two sentences of the source share "ask what you
    # can do for you", and a matcher that scores a line against the transcript will spend
    # the second line's opening words on the first, leaving the second with its own tail and
    # a coverage below any honest threshold. The greeting ends at the 2.12 s pause, so the
    # first line is the greeting and the second is the sentence after the long gap.
    L1 = trim_silence(speech[int(0.32 * rate):int(7.56 * rate)])
    L2 = trim_silence(speech[int(8.18 * rate):int(10.98 * rate)])
    D1, D2 = round(len(L1) / rate, 2), round(len(L2) / rate, 2)

    txt1 = "And so, my fellow Americans, ask not what your country can do for you."
    txt2 = "Ask what you can do for your country."

    # ---------------- good episode
    good = os.path.join(OUT, "ep-good")
    os.makedirs(good, exist_ok=True)
    shots_dir = os.path.join(good, "frames")
    os.makedirs(shots_dir, exist_ok=True)
    live1 = terminal(os.path.join(shots_dir, "live1.png"), [
        ("cmd", "lab $ curl -s 'http://127.0.0.1:3010/api/products/search?q=27%200R%201%3D1%20--'"),
        ("out", "{\"query\": \"\" OR 1=1 --\","),
        ("out", " \"rows\": [{\"id\": 1, \"name\": \"Acme Desk Lamp\", \"price_cents\": 12000},"),
        ("out", "          {\"id\": 2, \"name\": \"Acme Notebook\", \"price_cents\": 1500}],"),
        ("good", " \"build\": \"vuln\"}"),
    ])
    cardA = card(os.path.join(shots_dir, "cardA.png"),
                 headline="السعر بيتحسب مرة واحدة",
                 code={"path": "src/features/s2.js", "start": 80,
                       "lines": ["", "  const total = item.price_cents * quantity;", "  return total;"],
                       "hit": 1},
                 say="الـtotal هنا من السعر والكمية، مش من الـbody.",
                 beat_no=3, beat_ar="الافتراض", beat_en="the assumption, on the line",
                 claim="السطر 81 هو اللي بيحسب الإجمالي")
    live2 = browser(os.path.join(shots_dir, "live2.png"),
                    "localhost:3010/orders?next=/staff", "NileShop — Orders",
                    {"h1": "Orders", "rows": ["#1001  alice   120.00 EGP  paid",
                                              "#1002  bob      75.00 EGP  paid",
                                              "#1003  alice    12.00 EGP  pending"]})
    cardD = card(os.path.join(shots_dir, "cardD.png"),
                 headline="نفس الطلب، قارئين",
                 say="الـrouter بيقرا الـpath، والـstatic handler بيقرا الملف.",
                 beat_no=5, beat_ar="القراءتين", beat_en="two readings, both correct",
                 claim="الاتنين صح في قاعدتهم")
    live3 = terminal(os.path.join(shots_dir, "live3.png"), [
        ("cmd", "sandbox@lab:~/security-lab$ curl -i 'localhost:3010/go?next=/orders'"),
        ("out", "HTTP/1.1 302 Found"),
        ("out", "Location: /orders"),
        ("good", "control: the redirect stays on this site"),
    ])
    # Every shot is 3 s and every picture has a second state with a band that appears
    # on it, so no state in the good fixture runs past the 3.5 s hold bar. A fixture cut
    # with 6 s stills was written against the old ceiling, and once the bar moved to 3.5
    # the episode that is supposed to pass was failing the hold check.
    def with_band(src, dst, y=930, h=70):
        im = Image.open(src).convert("RGB")
        d2 = ImageDraw.Draw(im)
        d2.rectangle([200, y, 1100, y + h], fill=AMBER)
        im.save(dst)
        return dst

    states = []
    for i, pic in enumerate((live1, cardA, live2, cardD, live3)):
        band = with_band(pic, os.path.join(shots_dir, f"state{i}_b.png"))
        states += [(pic, 3), (band, 3)]
    plan = states
    total = sum(s for _, s in plan)
    video = build_video(plan, os.path.join(good, "video.mp4"))
    audio = np.zeros(int(total * rate), dtype=np.float32)
    for t, clip in ((1.0, L1), (12.5, L2), (18.5, L1)):
        i = int(t * rate)
        audio[i:i + len(clip)] += clip
    wav = write_wav(os.path.join(good, "audio.wav"), rate, audio)
    mux(video, wav, os.path.join(good, "ep-good.mp4"), total)

    # the shape the real assembler writes: beats, port, total against muxed, and
    # the assembler's own within_tolerance, which the gate recomputes
    beats = [
        {"id": "g-l01", "wav": "audio/g-l01.wav", "speech": D1, "video": D1, "start": 1.0},
        {"id": "g-l02", "wav": "audio/g-l02.wav", "speech": D2, "video": D2, "start": 12.5},
        {"id": "g-l03", "wav": "audio/g-l03.wav", "speech": D1, "video": D1, "start": 18.5},
    ]
    timeline = {"ep": "00", "build": "fixture", "port": 3000, "total_seconds": total,
                "muxed_seconds": total, "delta_seconds": 0.0, "within_tolerance": True,
                "beats": beats}
    json.dump(timeline, open(os.path.join(good, "ep-good.timeline.json"), "w"), indent=1)
    texts = {"g-l01": txt1, "g-l02": txt2, "g-l03": txt1}
    json.dump([{"id": b["id"], "text": texts[b["id"]]} for b in beats],
              open(os.path.join(good, "ep-good.narration.json"), "w"), ensure_ascii=False, indent=1)

    # ---------------- bad episode
    bad = os.path.join(OUT, "ep-bad")
    os.makedirs(bad, exist_ok=True)
    bdir = os.path.join(bad, "frames")
    os.makedirs(bdir, exist_ok=True)
    cardB = card(os.path.join(bdir, "cardB.png"),
                 headline="الفيكس اللي بيفشل",
                 code={"path": "src/features/s2.js", "start": 51,
                       "lines": ["", "  const total = item.price_cents * quantity;"],
                       "hit": 1},
                 say="الـpatch بيحسب الإجمالي من السعر والكمية.",
                 beat_no=7, beat_ar="الفيكس اللي بيفشل", beat_en="the fix that fails",
                 claim="الـbadge بيقول 51")
    cardC = card(os.path.join(bdir, "cardC.png"),
                 headline="الـreport اللي السيرفر كتبه",
                 beat_no=8, beat_ar="الـreport", beat_en="the finding, in client shape",
                 claim="الأرقام من الـserver",
                 values={"impact": "undefined", "residual": "high"})
    cardE = card(os.path.join(bdir, "cardE.png"),
                 headline="الدرس",
                 say="الأداة بتاخد هوية الطالب من الـarguments.",
                 beat_no=9, beat_ar="الـgate", beat_en="the gate",
                 claim="أربع جمل، مفيش خامسة")
    empty = Image.new("RGB", (W, H), BG)
    de = ImageDraw.Draw(empty)
    de.rectangle([0, 60, 22, 102], fill=AMBER)
    empty_path = os.path.join(bdir, "empty.png")
    empty.save(empty_path)
    plan_bad = [(cardB, 7), (cardC, 6), (empty_path, 2), (cardE, 5), (cardE, 0.5)]
    video_b = build_video(plan_bad, os.path.join(bad, "video.mp4"))
    total_b_plan = 20.0
    audio_b = np.zeros(int(20.5 * rate), dtype=np.float32)
    for t, clip in ((1.0, L1), (12.12, L2)):
        i = int(t * rate)
        audio_b[i:i + len(clip)] += clip
    wav_b = write_wav(os.path.join(bad, "audio.wav"), rate, audio_b)
    mux(video_b, wav_b, os.path.join(bad, "ep-bad.mp4"), 20.5)

    timeline_b = {"total_seconds": total_b_plan, "rows": [
        {"id": "b-l01", "start": 1.0, "end": round(1.0 + D1, 2), "seg": D1, "text": txt1},
        # the window has to contain the audio for the onset to be measurable at all;
        # the 120 ms defect is the gap between the mark and the audio, not a clipped tail
        {"id": "b-l02", "start": 12.0, "end": round(12.0 + D2 + 0.5, 2), "seg": D2, "text": txt2},
        {"id": "b-l03", "start": 17.0, "end": 19.0, "seg": 2.0, "text": txt2},
    ]}
    json.dump(timeline_b, open(os.path.join(bad, "ep-bad.timeline.json"), "w"), indent=1)
    json.dump([{"id": r["id"], "text": r["text"]} for r in timeline_b["rows"]],
              open(os.path.join(bad, "ep-bad.narration.json"), "w"), ensure_ascii=False, indent=1)

    # ---------------- one directory, one table
    root = os.path.join(OUT, "episodes")
    os.makedirs(root, exist_ok=True)
    for ep in ("ep-good", "ep-bad"):
        for suffix in (".mp4", ".timeline.json", ".narration.json"):
            shutil.copy(os.path.join(OUT, ep, ep + suffix), os.path.join(root, ep + suffix))

    for ep in ("ep-good", "ep-bad"):
        p = os.path.join(OUT, ep, ep + ".mp4")
        d = subprocess.run(["ffprobe", "-v", "error", "-show_entries", "format=duration",
                            "-of", "default=nw=1:nk=1", p], capture_output=True, text=True).stdout.strip()
        print(f"{ep}: {float(d):.3f} s")
    print("fixtures in", OUT)


if __name__ == "__main__":
    main()
