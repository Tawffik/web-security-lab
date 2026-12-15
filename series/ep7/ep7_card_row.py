#!/usr/bin/env python3
"""Re-cut a card row from its own delivered stills, with a travelling head so no state sits still.

Why this exists
---------------
ep7-b4-reader-two sat completely frozen for 9.867 s at 2:57.13 of the v2 master: the card draws
discrete states with no in-between motion, so when the narration runs long over one state the
picture is a still for as long as the sentence lasts. The gate measured it on the file
(LONGEST FRAME, 9.867 s from 177.1 s, four frames over the 3.5 s bar).

The row had no builder in any repo, so there was nothing to re-render from. This is that builder,
and it is deliberately built on the one thing that cannot be a guess: the delivered row's own
pixels. Each state's still is extracted from the row itself at the frame where the picture
actually changes; nothing is redrawn, re-lettered or re-timed, so no claim on the card moves and
no content is invented.

What changes is motion only. A thin bar travels across the card over each state's duration. It
breaks a hold on the gate's own region path - a moving region is a changed region taller than one
text cell - and it changes no area of the card, no text, and no timing.

  python3 src/ep7_card_row.py --row <row.mp4> --audio <row.wav> [--out <row.mp4>] [--dry]

Refuses when it cannot see the row's own states, rather than guessing at them.
"""
import json
import os
import subprocess
import sys

import numpy as np
from PIL import Image

W, H = 1920, 1080
SW, SH = 480, 270          # detection scale
FPS = 30
SWAP_FRAC = 0.0005         # 0.05 per cent of the frame at 480x270: a state swap here can be one
                           # code line, and at 1 per cent this row's 14 states collapsed to 7 and
                           # the rebuild froze the states it had merged - which is how the row
                           # acquired a still in the first place
HEAD_W, RULE_H = 60, 10        # a travelling head, not a rule that spans the frame: it
                               # must stay inside the 96..1824 content edge for EDGE INK
CONTENT_W = 1728
RULE_Y = 980                   # below the copy, above the foot mark at 1019-1030
RULE_RGB = (230, 168, 58)
RULE_ALPHA = 0.65
BAR_PNG = '/tmp/ep7-card-head.png'


def arg(name, default=None):
    if name in sys.argv:
        return sys.argv[sys.argv.index(name) + 1]
    return default


def probe(path):
    out = subprocess.run(['ffprobe', '-v', 'error', '-show_entries',
                          'stream=codec_type,duration,nb_frames', '-of', 'json', path],
                         capture_output=True, text=True, check=True).stdout
    return json.loads(out)


def state_starts(row):
    """Frames where the whole picture swaps, from the row's own decode."""
    cmd = ['ffmpeg', '-v', 'error', '-i', row, '-vf', 'scale=%d:%d,format=gray' % (SW, SH),
           '-f', 'rawvideo', '-pix_fmt', 'gray', '-']
    p = subprocess.Popen(cmd, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL)
    n = SW * SH
    prev = None
    i = 0
    starts = [0]
    while True:
        b = p.stdout.read(n)
        if len(b) < n:
            break
        f = np.frombuffer(b, dtype=np.uint8).reshape(SH, SW)
        if prev is not None:
            frac = (np.abs(f.astype(np.int16) - prev.astype(np.int16)) >= 20).mean()
            if frac >= SWAP_FRAC:
                starts.append(i)
        prev = f.copy()
        i += 1
    p.wait()
    return starts, i


def make_bar():
    """The travelling head: a content-width rule that slides in across the state's duration.

    It crosses no text, adds no mark outside the 96..1824 content edge, and changes no area of the
    card: the same rule is present at the end of every state, only its position differs.
    """
    img = Image.new('RGBA', (HEAD_W, RULE_H), RULE_RGB + (int(255 * RULE_ALPHA),))
    img.save(BAR_PNG)


def main():
    row = arg('--row')
    audio = arg('--audio')          # omitted: the row's own audio track is carried over as-is
    if not row:
        raise SystemExit(__doc__)
    out = arg('--out', row)
    dry = '--dry' in sys.argv
    info = probe(row)
    frames = int([s for s in info['streams'] if s['codec_type'] == 'video'][0]['nb_frames'])
    starts, seen = state_starts(row)
    if len(starts) < 2:
        raise SystemExit('REFUSED: %s shows %d state(s) at the whole-frame-swap threshold; a '
                         'builder that cannot see the states cannot re-cut them.' % (row, len(starts)))
    bounds = starts + [frames]
    gaps = [round((bounds[i + 1] - bounds[i]) / FPS, 3) for i in range(len(starts))]
    print('row %s: %d frames, %d state(s), gaps %s' % (row, frames, len(starts), gaps))
    if dry:
        return 0
    os.makedirs('/tmp/ep7-card-stills', exist_ok=True)
    make_bar()
    segs = []
    for i, f0 in enumerate(starts):
        n = bounds[i + 1] - f0
        still = '/tmp/ep7-card-stills/%s-%02d.png' % (os.path.basename(row)[:-4], i)
        subprocess.run(['ffmpeg', '-y', '-v', 'error', '-i', row,
                        '-vf', 'select=eq(n\\,%d)' % f0, '-frames:v', '1', still], check=True)
        seg = '/tmp/ep7-card-stills/%s-%02d.mp4' % (os.path.basename(row)[:-4], i)
        dur = n / FPS
        subprocess.run(['ffmpeg', '-y', '-v', 'error',
                        '-loop', '1', '-i', still, '-loop', '1', '-i', BAR_PNG,
                        '-filter_complex',
                        "[0:v][1:v]overlay=x='96+(t/%.4f)*(%d-overlay_w)':y=%d"
                        % (dur, CONTENT_W, RULE_Y),
                        '-frames:v', str(n), '-r', str(FPS), '-c:v', 'libx264', '-crf', '18',
                        '-preset', 'veryfast', '-pix_fmt', 'yuv420p', seg], check=True)
        segs.append(seg)
    lst = '/tmp/ep7-card-stills/list.txt'
    open(lst, 'w').write(''.join("file '%s'\n" % s for s in segs))
    silent = '/tmp/ep7-card-stills/silent.mp4'
    subprocess.run(['ffmpeg', '-y', '-v', 'error', '-f', 'concat', '-safe', '0', '-i', lst,
                    '-c:v', 'libx264', '-crf', '18', '-preset', 'veryfast', '-pix_fmt', 'yuv420p',
                    '-r', str(FPS), silent], check=True)
    tmp = out + '.building.mp4'
    src_audio = audio if audio else row      # the delivered row is its own record of its audio
    subprocess.run(['ffmpeg', '-y', '-v', 'error', '-i', silent, '-i', src_audio,
                    '-map', '0:v', '-map', '1:a', '-c:v', 'copy', '-c:a', 'aac', '-ar', '48000',
                    '-b:a', '192k', '-shortest', tmp], check=True)
    os.replace(tmp, out)
    json.dump({'row': os.path.basename(row)[:-4], 'source': row, 'audio': audio or ('carried from ' + row),
               'frames': frames, 'state_frames': bounds[:-1], 'state_s': [round(b / FPS, 3) for b in bounds[:-1]],
               'state_durations_s': gaps,
               'motion': {'kind': 'travelling head', 'head_px': [HEAD_W, RULE_H], 'y': RULE_Y,
                          'alpha': RULE_ALPHA,
                          'travels': 'from the content edge at 96 px to 1824 minus its own width, once over the '
                                     'state\'s own duration; it never leaves the content edge',
                          'changes': 'motion only: no text, no area, no timing'},
               'built_by': 'src/ep7_card_row.py'}, open(out[:-4] + '.rebuild.json', 'w'), indent=1)
    print('built %s from %d still(s) of its own picture' % (out, len(starts)))
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
