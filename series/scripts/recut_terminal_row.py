#!/usr/bin/env python3
"""Re-cut a terminal row from a take re-rendered at the new geometry.

The four ep8 terminal rows have no recorded recipe: nothing in the tree says which
window of which take each one was cut from. So the window is recovered from the
pictures themselves.

A terminal row is mostly still. It changes only while the shell is writing, so the
screen splits into bursts: a run of frames that differ from the one before, then a
still stretch. The pattern of burst starts and burst lengths is a fingerprint of the
take's timeline, and unlike pixel geometry it does not move when the canvas margin or
the type size changes. Two takes of the same commands do not share it; the same take
re-painted at a new geometry does, frame for frame.

So: detect bursts in the delivered row and in the new render, then find the offset at
which the row's bursts land on the render's bursts with the same lengths. That offset
is the window the row was cut at. Refuse if no offset matches, if the match is thin,
or if the match is not distinct from an offset a second away.

  python3 src/recut_terminal_row.py <delivered row mp4> <new take render mp4> <out mp4>
  python3 src/recut_terminal_row.py <delivered row mp4> <render mp4> --measure

After cutting, the new row's own bursts are measured and compared with the delivered
row's: same count, every start within one frame, every length within one frame. That
check runs on the artifact that was just written, not on the plan for it.
"""
import json
import subprocess
import sys

import numpy as np

W, H = 480, 270                     # decode size: one character is ~6x10 px here
PIX_EPS = 48                        # a pixel counts as changed above this grey delta
CHANGE_MIN = 20                     # changed pixels that make a frame a changed frame
MATCH_TOL = 1                       # frames of tolerance on a burst start or length
MIN_BURSTS = 3
MIN_MATCH_FRAC = 0.75


def probe(path):
    out = subprocess.run(['ffprobe', '-v', 'error', '-show_entries',
                          'stream=codec_type,nb_frames,r_frame_rate,duration',
                          '-show_entries', 'format=duration', '-of', 'json', path],
                         capture_output=True, text=True, check=True).stdout
    d = json.loads(out)
    v = [s for s in d['streams'] if s['codec_type'] == 'video'][0]
    a = [s for s in d['streams'] if s['codec_type'] == 'audio']
    num, den = (v.get('r_frame_rate') or '30/1').split('/')
    return {
        'fps': float(num) / float(den or 1),
        'nb_frames': int(v.get('nb_frames') or 0),
        'v_duration': float(v.get('duration') or d['format']['duration']),
        'a_duration': float(a[0]['duration']) if a and a[0].get('duration') else None,
        'audio': bool(a),
    }


def changed_pixels(path, fps=None):
    """One streaming decode pass; changed-pixel count of every frame against the last."""
    vf = 'scale=%d:%d,format=gray' % (W, H)
    if fps:
        vf = 'fps=%s,' % fps + vf
    pr = subprocess.Popen(['ffmpeg', '-v', 'error', '-i', path, '-vf', vf,
                           '-f', 'rawvideo', '-'], stdout=subprocess.PIPE)
    size = W * H
    prev, out = None, []
    while True:
        buf = pr.stdout.read(size)
        if len(buf) < size:
            break
        f = np.frombuffer(buf, dtype=np.uint8).reshape(H, W).astype(np.int16)
        out.append(0 if prev is None else int((np.abs(f - prev) > PIX_EPS).sum()))
        prev = f
    pr.stdout.close()
    pr.wait()
    return np.array(out)


def bursts(counts):
    c = counts > CHANGE_MIN
    starts = np.where(c & ~np.r_[False, c[:-1]])[0]
    ends = np.where(c & ~np.r_[c[1:], False])[0]
    return starts, ends - starts + 1


def align(row_s, row_l, ren_s, ren_l, n_row, n_ren):
    """Score every offset: how many of the row's bursts land on a render burst of the
    same length, and how many render bursts inside the window the row does not have."""
    cands = []
    for o in range(max(1, n_ren - n_row + 1)):
        hit = 0
        for s, ln in zip(row_s, row_l):
            m = np.where(np.abs(ren_s - (s + o)) <= MATCH_TOL)[0]
            if len(m) and abs(int(ren_l[m[0]]) - int(ln)) <= MATCH_TOL:
                hit += 1
        inside = [i for i in range(len(ren_s)) if o <= ren_s[i] < o + n_row]
        extra = len(inside) - hit
        cands.append((hit - 0.5 * extra, hit, -extra, o))
    cands.sort(reverse=True)
    return cands


def main():
    args = [a for a in sys.argv[1:] if not a.startswith('--')]
    measure_only = '--measure' in sys.argv
    if len(args) not in (2, 3) or (len(args) == 2 and not measure_only):
        raise SystemExit(__doc__)
    delivered, render = args[0], args[1]
    out = args[2] if len(args) == 3 else None
    dp, rp = probe(delivered), probe(render)
    print('delivered %s: %d frames, %.3f s video, audio %s'
          % (delivered, dp['nb_frames'], dp['v_duration'],
             ('%.3f s' % dp['a_duration']) if dp['audio'] else 'none'))
    print('render    %s: %d frames, %.3f s video, audio %s'
          % (render, rp['nb_frames'], rp['v_duration'],
             ('%.3f s' % rp['a_duration']) if rp['audio'] else 'none'))

    rc = changed_pixels(delivered)
    nc = changed_pixels(render, fps=('%g' % dp['fps']))
    rs, rl = bursts(rc)
    ns, nl = bursts(nc)
    print('row bursts    : %d  starts %s  lengths %s'
          % (len(rs), rs.tolist(), rl.tolist()))
    print('render bursts : %d  starts %s  lengths %s'
          % (len(ns), ns.tolist(), nl.tolist()))
    if len(rs) < MIN_BURSTS:
        raise SystemExit('refused: the row has only %d bursts; too few to measure an offset'
                         % len(rs))
    if len(nc) < len(rc):
        raise SystemExit('refused: the render (%d frames) is shorter than the row (%d)'
                         % (len(nc), len(rc)))

    cands = align(rs, rl, ns, nl, len(rc), len(nc))
    best = cands[0]
    print('best offset   : frame %d (t %.3f s), %d of %d row bursts matched, %d unmatched '
          'render bursts in the window' % (best[3], best[3] / dp['fps'], best[1], len(rs),
                                           -best[2]))
    for c in cands[1:4]:
        print('  next        : frame %d (t %.3f s), %d matched, %d extra'
              % (c[3], c[3] / dp['fps'], c[1], -c[2]))
    if best[1] < max(MIN_BURSTS, int(round(MIN_MATCH_FRAC * len(rs)))):
        raise SystemExit('refused: only %d of the row\'s %d bursts land on a render burst of '
                         'the same length; this render is not the take the row was cut from'
                         % (best[1], len(rs)))
    gap = max(1, int(round(dp['fps'])))
    rivals = [c for c in cands if abs(c[3] - best[3]) >= gap and c[1] >= best[1]]
    if rivals:
        raise SystemExit('refused: offset %d is not distinct from offset %d (%d bursts each)'
                         % (best[3], rivals[0][3], rivals[0][1]))
    if measure_only:
        print('measure only: no file written')
        return 0

    if not dp['audio']:
        raise SystemExit('refused: the delivered row has no audio to carry over')
    t0 = best[3] / dp['fps']
    n = dp['nb_frames']
    # Picture first, on its own, then the delivered row's audio muxed in as a copy. Doing
    # both in one ffmpeg run let the muxer drop the last audio packets on one row
    # (16.213 s against the delivered 16.266 s), and the audio is meant to be untouched.
    tmpv = out + '.video.mp4'
    subprocess.run(['ffmpeg', '-v', 'error', '-y', '-ss', '%.4f' % t0, '-i', render,
                    '-frames:v', str(n), '-an', '-c:v', 'libx264', '-crf', '18',
                    '-preset', 'veryfast', '-pix_fmt', 'yuv420p',
                    '-r', '%g' % dp['fps'], tmpv], check=True)
    subprocess.run(['ffmpeg', '-v', 'error', '-y', '-i', tmpv, '-i', delivered,
                    '-map', '0:v:0', '-map', '1:a:0', '-c', 'copy', out], check=True)
    try:
        import os
        os.unlink(tmpv)
    except OSError:
        pass

    op = probe(out)
    print('wrote %s: %d frames (delivered %d), %.3f s video, audio %.3f s'
          % (out, op['nb_frames'], n, op['v_duration'], op['a_duration'] or 0.0))
    oc = changed_pixels(out)
    os_, ol = bursts(oc)
    print('re-cut bursts : %d  starts %s  lengths %s' % (len(os_), os_.tolist(), ol.tolist()))
    bad = []
    if op['nb_frames'] != n:
        bad.append('frame count %d vs delivered %d' % (op['nb_frames'], n))
    if abs(op['v_duration'] - dp['v_duration']) > 1.0 / dp['fps'] + 0.005:
        bad.append('picture %.3f s vs delivered %.3f s' % (op['v_duration'], dp['v_duration']))
    if op['a_duration'] is None or abs(op['a_duration'] - (dp['a_duration'] or 0)) > 0.05:
        bad.append('audio %.3f s vs delivered %.3f s' % (op['a_duration'] or 0.0,
                                                         dp['a_duration'] or 0.0))
    if len(os_) != len(rs):
        bad.append('burst count %d vs delivered %d' % (len(os_), len(rs)))
    else:
        for (a, b), (la, lb) in zip(zip(os_, rs), zip(ol, rl)):
            if abs(int(a) - int(b)) > MATCH_TOL or abs(int(la) - int(lb)) > MATCH_TOL:
                bad.append('burst at %d (len %d) vs delivered %d (len %d)'
                           % (a, la, b, lb))
                break
    if bad:
        raise SystemExit('refused: the re-cut does not match the delivered row: ' + '; '.join(bad))
    print('OK: frame-exact, same burst structure as the delivered row; picture from the new '
          'render at %.4f s, audio copied from the delivered row' % t0)
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
