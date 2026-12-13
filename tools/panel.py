#!/usr/bin/env python3
"""Render a recorded session as the series' terminal panel: a titled window on
the canvas, the emulator's own grid inside it, a still or a video.

  python3 panel.py <events.json> <out> [--still T] [--video] [--grid 34]

--grid 34 is the one declared exception to the row step, for the proxy beat
(section 6): a tool that needs twenty rows plus its own footer lines is shot at a
34 px step and declares its grid in the tag, so the exception is visible on the
frame rather than silent. The column count never changes, and 34 is the floor:
a tool that cannot draw inside 34 px at 80 columns gets a different framing, not
a bigger frame.
"""
import argparse, base64, json, os, subprocess, sys
import pyte
from PIL import Image, ImageDraw, ImageFont

W, H = 1920, 1080
FPS = 30
P_X0, P_X1 = 130, 1790
# Panel box and row step. The canvas is 1080 tall, the grid is 20 rows, and rows
# start at P_Y0 + BAR + 22 = 218. At the old step of 44 that put the twentieth row
# at 218 + 20*44 = 1098, past a box ending at 940, so any screen with more than
# sixteen rows of content drew its last rows outside the border. At step 40 the
# twentieth row ends at 1018, inside a box that ends at 1030, and the 1080 canvas
# has room below it.
P_Y0, P_Y1 = 150, 1030
BAR = 46
PAD = 26
CH = 40          # row step, px. 20 rows must fit between the bar and P_Y1
FONT = "/usr/share/fonts/truetype/dejavu/DejaVuSansMono.ttf"
BOLD = "/usr/share/fonts/truetype/dejavu/DejaVuSansMono-Bold.ttf"
SANS = "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf"
BG = (10, 13, 18)
PANEL = (16, 20, 26)
EDGE = (44, 52, 64)
INK = (214, 222, 233)
DIM = (128, 138, 152)
ACCENT = (110, 168, 255)
AMBER = (230, 168, 58)


def draw(screen, cols, rows, t, end_of_tape):
    img = Image.new("RGB", (W, H), BG)
    d = ImageDraw.Draw(img)
    d.rounded_rectangle([P_X0, P_Y0, P_X1, P_Y1], radius=18, fill=PANEL, outline=EDGE, width=2)
    d.line([P_X0, P_Y0 + BAR, P_X1, P_Y0 + BAR], fill=EDGE, width=2)
    tf = ImageFont.truetype(SANS, 21)
    tag = CAPTION if CAPTION else ("bash  ·  localhost:3000" + (("  ·  " + GRID_TAG) if GRID_TAG else ""))
    d.text((P_X0 + PAD, P_Y0 + 14), tag, font=tf, fill=DIM)
    cw = (P_X1 - P_X0 - 2 * PAD) / cols
    ch = CH
    # At the standard step the glyph is whatever the column width allows, which is
    # 33 px at 80 columns. At a tighter step that same glyph overlaps the row
    # below it, so the exception derives the glyph from the step instead: 25 px at
    # 34. The frame says which, because the tag carries both numbers.
    size = int(cw / 0.602) if CH >= 40 else int(CH * 0.74)
    font = ImageFont.truetype(FONT, size)
    for y in range(rows):
        row = screen.buffer[y]
        top = P_Y0 + BAR + 22 + y * ch
        x = 0
        while x < cols:
            cell = row[x]
            attrs = (cell.fg, cell.bold, cell.reverse)
            j = x
            while j < cols and (row[j].fg, row[j].bold, row[j].reverse) == attrs:
                j += 1
            run = "".join(row[k].data for k in range(x, j))
            if run.strip() or cell.reverse:
                fg = INK
                px = P_X0 + PAD + x * cw
                if cell.reverse:
                    d.rectangle([px, top, px + len(run) * cw - 1, top + ch - 8], fill=INK)
                    fg = PANEL
                d.text((px, top), run, font=(ImageFont.truetype(BOLD, size) if cell.bold else font),
                       fill=fg)
            x = j
    if not screen.cursor.hidden and t <= end_of_tape + 0.2:
        cx, cy = screen.cursor.x, screen.cursor.y
        if cx is not None and cy < rows:
            px = P_X0 + PAD + cx * cw
            top = P_Y0 + BAR + 22 + cy * ch
            d.rectangle([px, top, px + cw - 2, top + ch - 10], fill=AMBER)
    return img


ROWS = 20          # the series grid, rows of terminal on the canvas
GRID_TAG = ""      # set only by the declared exception, and drawn on the frame
CAPTION = ""       # --caption overrides the drawn tag: name what the viewer sees, no metrics


def selftest():
    """Print the geometry this copy is about to draw, and refuse to be a copy that
    only looks like the original. A renderer that cannot prove it matches the one
    everyone else uses is a second renderer, and a second renderer is how a series
    ends up with two grids."""
    top = P_Y0 + BAR + 22
    fits = (P_Y1 - top) // CH
    last = top + ROWS * CH
    print("panel.py: canvas %dx%d at %d fps" % (W, H, FPS))
    print("  box      x %d..%d, y %d..%d" % (P_X0, P_X1, P_Y0, P_Y1))
    print("  rows     start at %d (box top %d + bar %d + 22), step %d px" % (top, P_Y0, BAR, CH))
    print("  grid     %d rows, last row ends at %d, box ends at %d" % (ROWS, last, P_Y1))
    bad = []
    if fits < ROWS:
        bad.append("the box holds %d rows at step %d, the grid is %d" % (fits, CH, ROWS))
    if last > P_Y1:
        bad.append("row %d ends at %d, past the box at %d" % (ROWS, last, P_Y1))
    if CH == 40:
        if (P_Y0, P_Y1) != (150, 1030):
            bad.append("geometry is %s, the series standard is (150, 1030, 40)" % ((P_Y0, P_Y1, CH),))
        if ROWS != 20:
            bad.append("the standard grid is 20 rows, this copy draws %d" % ROWS)
        if GRID_TAG:
            bad.append("a grid tag is only for the declared exception, not for the standard grid")
    elif CH == 34:
        if ROWS != 22:
            bad.append("the 34 px exception is for 22 rows, this copy draws %d" % ROWS)
        if not GRID_TAG:
            bad.append("the 34 px exception must declare its grid on the frame")
    else:
        bad.append("row step %d is not 40 and not 34; 34 is the floor, not a door to 30" % CH)
    if bad:
        for b in bad:
            print("panel.py: WRONG COPY, " + b)
        return 1
    print("panel.py: ok, %d rows at step %d inside the box, grid %s"
          % (ROWS, CH, GRID_TAG or "standard 80x20"))
    return 0


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("events", nargs="?")
    ap.add_argument("out", nargs="?")
    ap.add_argument("--still", type=float)
    ap.add_argument("--video", action="store_true")
    ap.add_argument("--ch", type=int, help="row step in px (40, or 34 for the proxy beat)")
    ap.add_argument("--grid", type=int, help="declared grid: 34 sets the section 6 exception")
    ap.add_argument("--box-y1", type=int, help="bottom edge of the panel box")
    ap.add_argument("--selftest", action="store_true")
    ap.add_argument("--caption", help="override the tag drawn on the frame; name the tool and the state, no metrics")
    a = ap.parse_args()
    global CH, P_Y1, ROWS, GRID_TAG, CAPTION
    if a.ch:
        CH = a.ch
    if a.grid:
        if a.grid == 34:
            CH, ROWS, GRID_TAG = 34, 22, "80x22 · 34 px step · 25 px glyph · section 6 exception"
        elif a.grid == 40:
            CH, ROWS, GRID_TAG = 40, 20, ""
        else:
            ap.error("--grid takes 40 (the standard) or 34 (the declared proxy exception)")
    if a.caption:
        CAPTION = a.caption
    if a.box_y1:
        P_Y1 = a.box_y1
    if a.selftest:
        return selftest()
    if not a.events or not a.out:
        ap.error("events and out are required unless --selftest")

    rec = json.load(open(a.events))
    cols, rows = rec["cols"], rec["rows"]
    events = [(e["t"], base64.b64decode(e["data"])) for e in rec["events"]]
    end_of_tape = events[-1][0] if events else 0.0

    def replay_until(t):
        screen = pyte.Screen(cols, rows)
        stream = pyte.ByteStream(screen)
        for et, data in events:
            if et > t:
                break
            stream.feed(data)
        return screen

    if a.still is not None:
        screen = replay_until(a.still)
        draw(screen, cols, rows, a.still, end_of_tape).save(a.out)
        print(f"{a.out}  still at {a.still}s")
        return

    total = max(rec.get("duration", 0.0), end_of_tape) + 1.0
    proc = subprocess.Popen(["ffmpeg", "-v", "error", "-f", "rawvideo", "-pix_fmt", "rgb24",
                             "-s", f"{W}x{H}", "-r", str(FPS), "-i", "-", "-an",
                             "-c:v", "libx264", "-crf", "16", "-preset", "veryfast",
                             "-pix_fmt", "yuv420p", "-y", a.out], stdin=subprocess.PIPE)
    screen = pyte.Screen(cols, rows)
    stream = pyte.ByteStream(screen)
    ei = 0
    prev = None
    for k in range(int(total * FPS) + 1):
        t = k / FPS
        while ei < len(events) and events[ei][0] <= t:
            stream.feed(events[ei][1])
            ei += 1
        img = draw(screen, cols, rows, t, end_of_tape)
        proc.stdin.write(img.tobytes())
    proc.stdin.close()
    proc.wait()
    print(f"{a.out}  {total:.2f}s")


if __name__ == "__main__":
    sys.exit(main())
