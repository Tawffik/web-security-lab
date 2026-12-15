#!/usr/bin/env python3
"""Measure how much a row's picture actually moves, by the rule the gate's hold pass uses.

The failure mode this exists to catch: a take window that sits still reads as a held picture, and
a slow-typed command makes it worse rather than better, because one typed character changes about
0.007 per cent of a frame. A per-frame difference therefore calls typing "still", and so does an
eyeball. So this implements the rule as it is written (v3.2), not an approximation of it:

  every frame of the grey decode, each frame compared with the FIRST FRAME OF ITS RUN, a pixel
  changed at 20 grey levels or more, and the run broken when EITHER 0.30 per cent of the frame
  changed OR any single 8-connected region of change is wider than 20 px or taller than 40 px.

The region test is the part that catches typing: a few characters in a row are under 0.3 per cent
of the frame but they are one wide region. The 8-connected component is approximated by the
bounding box of the changed pixels, which is what the gate's own wording measures on a single
region; it is named in the output so nobody mistakes it for a component label.

  python3 src/measure_take_row.py <row mp4> [--scale 1920x1080|192x108]

Prints, per row: frames, how many frames broke a run, the longest held run in frames and seconds
and where it starts, and the largest single-frame change seen.
"""
import json
import subprocess
import sys

import numpy as np

FPS = 30.0
HELD_FRAC = 0.0030
GREY_DELTA = 20
MAX_W, MAX_H = 20, 40          # one text cell at the series' size


def main():
    path = sys.argv[1]
    scale = '1920x1080'
    if '--scale' in sys.argv:
        scale = sys.argv[sys.argv.index('--scale') + 1]
    w, h = (int(x) for x in scale.split('x'))
    cmd = ['ffmpeg', '-v', 'error', '-i', path, '-vf', 'scale=%d:%d,format=gray' % (w, h),
           '-f', 'rawvideo', '-pix_fmt', 'gray', '-']
    p = subprocess.Popen(cmd, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL)
    n = w * h
    first = None
    frames = 0
    breaks = 0
    run = 0
    best = 0
    best_at = 0
    biggest = 0.0
    while True:
        buf = p.stdout.read(n)
        if len(buf) < n:
            break
        f = np.frombuffer(buf, dtype=np.uint8).reshape(h, w)
        if first is None:
            first = f.copy()
            frames = 1
            continue
        d = np.abs(f.astype(np.int16) - first.astype(np.int16)) >= GREY_DELTA
        frac = d.mean()
        broke = frac >= HELD_FRAC
        if not broke and d.any():
            ys, xs = np.where(d)
            if (xs.max() - xs.min() + 1) > MAX_W or (ys.max() - ys.min() + 1) > MAX_H:
                broke = True
        if broke:
            breaks += 1
            biggest = max(biggest, frac)
            first = f.copy()
            run = 0
        else:
            run += 1
            if run > best:
                best, best_at = run, frames - run
        frames += 1
    p.wait()
    print(json.dumps({
        'row': path, 'resolution': '%dx%d' % (w, h),
        'frames': frames, 'fps': FPS, 'duration_s': round(frames / FPS, 3),
        'run_breaks': breaks,
        'longest_held_run_frames': int(best),
        'longest_held_run_s': round(best / FPS, 3),
        'longest_held_from_s': round(best_at / FPS, 3),
        'biggest_single_change_pct': round(biggest * 100, 3),
        'rule': 'held when < %.2f%% of the frame changed by >= %d grey levels since the run\'s '
                'first frame, or one changed region is wider than %d px or taller than %d px'
                % (HELD_FRAC * 100, GREY_DELTA, MAX_W, MAX_H),
        'region_test': 'bounding box of the changed pixels, not a labelled component',
    }, indent=1))


if __name__ == '__main__':
    main()
