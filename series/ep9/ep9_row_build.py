#!/usr/bin/env python3
"""Build one ep9 card row: the card page paints each state, the row's own lines are the clock.

The method is ep8's, copied rather than parameterised: one script per row, the same page
(/downloads/zoom-342b567d.html), the same screenshot-then-record pass, the same rule that the
audio is the clock. What is generic here is only the copy, which comes from ep9_row_copy.py -
each state's text and its measured span - because ep9's copy was written as data, not as Python
literals in twenty scripts.

  python3 src/ep9_row_build.py <row index 1..25>

Writes out/rows/ep9-NN.mp4 and out/rows/ep9-NN.states.json (what was painted, when), and the
drawn record per state beside its png in out/frames9/.
"""
import json
import os
import re
import subprocess
import sys

sys.path.insert(0, '/downloads/recut')
sys.path.insert(0, '/downloads/recut/src')

import ep9_row_copy as copy            # noqa: E402
import build_row                        # noqa: E402  the trim record and the voice manifest
import frames_record                    # noqa: E402

PAGE = '/downloads/zoom-342b567d.html'
CHROME = '/usr/bin/google-chrome'
FRAMES = os.environ.get('KC_FRAMES', '/downloads/recut/frames9')
ROWS = os.environ.get('KC_ROWS', '/downloads/recut/out/rows')
RECORD_DIR = os.environ.get('KC_RECORDS', '/downloads/recut/out/records9')
FPS = 30
TONE = 'neutral'


def shot(label, src, text, i):
    os.makedirs(FRAMES, exist_ok=True)
    span = ('<span class="band" dir="rtl" lang="ar" style="display:inline-block;padding-bottom:14px;'
            'line-height:1.3">' + text + '</span>') if text else ''
    payload = json.dumps({'label': label, 'src': src, 'req': None,
                          'verdict': {'ar': span, 'en': '', 'tone': TONE}, 'rows': []},
                         ensure_ascii=False)
    driver = ('<script>const F=' + payload + ';const draw=()=>zoom.set(F.label,F.src,F.req,'
              'F.verdict,F.rows);draw();if(document.fonts&&document.fonts.ready)'
              '{document.fonts.ready.then(()=>{draw();if(window.__publishDrawn){window.__publishDrawn();}});}'
              'if(window.__publishDrawn){window.__publishDrawn();}</script>')
    page = os.path.join(FRAMES, 'ep9-%02d.html' % i)
    open(page, 'w', encoding='utf-8').write(
        open(PAGE, encoding='utf-8').read().replace('</body>', driver + '</body>'))
    png = os.path.join(FRAMES, 'ep9-%02d.png' % i)
    dr = subprocess.run([CHROME, '--headless=new', '--disable-gpu', '--no-sandbox',
                         '--hide-scrollbars', '--force-device-scale-factor=1',
                         '--window-size=1920,1080', '--screenshot=' + png, '--dump-dom',
                         'file://' + page],
                        check=True, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL, text=True)
    m = re.search(r'<script type="application/json" id="drawn">(.*)</script>', dr.stdout, re.S)
    if m:
        open(png[:-4] + '.drawn.json', 'w', encoding='utf-8').write(m.group(1))
    return png


def audio_for(states, line_of_state):
    """The row's audio, one cut per STATE, from the runs that state's span was measured over.

    Cutting the whole line gave 14.766 s of audio against an 11.458 s picture on row 1: the states
    do not cover every speech run in the line, so the row's clock is the states, and the audio has
    to be cut the same way or the row carries speech nothing is on screen for.
    """
    parts, total = [], 0.0
    for i, (text, l1, l2, start, end, span) in enumerate(states):
        # WITHIN A STATE THE RUNS ARE BUTTED. The old cut took the span from the first run's start
        # to the last run's end, which carries every pause between them into the row: on ep9-24
        # that is the difference between 1.754 s of words and a 1.780 s window that leaves 26 ms.
        # Each run is cut on its own and the cuts are concatenated, so a state is exactly as long
        # as the words in it. Between states the marks decide, not this.
        lid = line_of_state[i]
        runs = {r['i']: r for r in copy.man[lid]['runs']}
        src = build_row.MAN[lid]['wav']
        if not os.path.exists(src):
            src = '/downloads/downloads/' + os.path.basename(src)
        sub, sub_total = [], 0.0
        for ri in range(l1, l2 + 1):
            r = runs[ri]
            a = float(r['start'])
            b = a + float(r['len'])
            q = '/tmp/ep9-run-%02d-%02d.wav' % (i, ri)
            subprocess.run(['ffmpeg', '-y', '-v', 'error', '-ss', '%.3f' % a, '-t', '%.3f' % (b - a),
                            '-i', src, '-c:a', 'pcm_s16le', '-ar', '48000', q], check=True)
            sub.append(q)
            sub_total += (b - a)
        p = '/tmp/ep9-st-%02d.wav' % i
        sl = '/tmp/ep9-runs-%02d.txt' % i
        open(sl, 'w').write(''.join("file '%s'\n" % q for q in sub))
        subprocess.run(['ffmpeg', '-y', '-v', 'error', '-f', 'concat', '-safe', '0', '-i', sl,
                        '-c:a', 'pcm_s16le', '-ar', '48000', p], check=True)
        parts.append(p)
        total += sub_total
    lst = '/tmp/ep9-audio.txt'
    open(lst, 'w').write(''.join("file '%s'\n" % q for q in parts))
    wav = '/tmp/ep9-row.wav'
    subprocess.run(['ffmpeg', '-y', '-v', 'error', '-f', 'concat', '-safe', '0', '-i', lst,
                    '-c:a', 'pcm_s16le', '-ar', '48000', wav], check=True)
    return wav, total


PLAN = os.environ.get('KC_PLAN', '/downloads/recut/out/ep9-plan-assembled.json')


def surface_of(idx):
    """The surface the plan declares for this row. Missing is a refusal, not a default."""
    plan = json.load(open(PLAN, encoding='utf-8'))
    rid = 'ep9-%02d' % idx
    hit = [r for r in plan['rows'] if r['row'] == rid]
    if not hit:
        raise SystemExit('REFUSED %s: the plan %s names no such row. This builder paints cards; '
                         'a row it cannot find is not a row it may guess at.' % (rid, PLAN))
    return hit[0].get('surface')


def main():
    idx = int(sys.argv[1])
    row = [r for r in copy.ROWS if r[0] == idx][0]
    _, name, lines = row
    # This builder paints a card. It painted ep9-03, a take row, as a card on 15 Dec because it
    # never read the plan's surface: a painted picture where a capture belongs, which assembles
    # and gates cleanly and is exactly the defect this re-cut exists to remove. So it refuses,
    # by name, rather than skipping: a skipped row is a gap nobody sees until the master is short.
    surface = surface_of(idx)
    if surface != 'card':
        raise SystemExit('REFUSED %s (%s): the plan declares surface=%r and this builder only '
                         'paints cards. A %s row is a window of footage, not a drawing; cut it '
                         'from the take with the footage path, not with this script.'
                         % ('ep9-%02d' % idx, name, surface, surface))
    states, line_of_state = [], []
    for lid in lines:
        for st in copy.states_for(lid):
            states.append(st)
            line_of_state.append(lid)
    if not states:
        raise SystemExit('row %d has no states' % idx)
    wav, aud = audio_for(states, line_of_state)
    # states_for returns (text, line_from, line_to, start, end, span): field 4 is the END,
    # not the duration. Using it as a duration gave a 73.669 s picture against 15.014 s of
    # audio on row 1, which is how this was found.
    pic = sum(float(s[5]) for s in states)
    print('row %02d %s: %d state(s), picture %.3f s, audio %.3f s' % (idx, name, len(states), pic, aud))
    segs = []
    for i, (text, l1, l2, start, end, span) in enumerate(states):
        n = max(1, int(round(float(span) * FPS)))
        png = shot(name, 'ep9 row %d' % idx, text, i)
        frames_record.write_row_record(RECORD_DIR, 'ep9-%02d' % idx, i, float(start), 'card', text)
        seg = '/tmp/ep9-seg-%02d.mp4' % i
        subprocess.run(['ffmpeg', '-y', '-v', 'error', '-loop', '1', '-i', png,
                        '-frames:v', str(n), '-r', str(FPS), '-c:v', 'libx264', '-crf', '18',
                        '-preset', 'veryfast', '-pix_fmt', 'yuv420p', seg], check=True)
        segs.append(seg)
    lst = '/tmp/ep9-segs.txt'
    open(lst, 'w').write(''.join("file '%s'\n" % s for s in segs))
    video = '/tmp/ep9-video.mp4'
    subprocess.run(['ffmpeg', '-y', '-v', 'error', '-f', 'concat', '-safe', '0', '-i', lst,
                    '-r', str(FPS), '-c:v', 'libx264', '-crf', '18', '-preset', 'veryfast',
                    '-pix_fmt', 'yuv420p', video], check=True)
    out = os.path.join(ROWS, 'ep9-%02d.mp4' % idx)
    subprocess.run(['ffmpeg', '-y', '-v', 'error', '-i', video, '-i', wav, '-map', '0:v', '-map', '1:a',
                    '-c:v', 'copy', '-c:a', 'aac', '-ar', '48000', '-b:a', '192k',
                    '-t', '%.3f' % aud, out], check=True)
    json.dump({'row': 'ep9-%02d' % idx, 'name': name, 'lines': lines,
               'states': [{'text': s[0], 'start': s[3], 'end': s[4], 'dur': s[5]} for s in states],
               'picture_s': round(pic, 3), 'audio_s': round(aud, 3)},
              open(out[:-4] + '.states.json', 'w'), ensure_ascii=False, indent=1)
    print('built', out)
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
