#!/usr/bin/env python3
"""Build one ep9 take row: a window of a rendered take, with the row's own audio as the clock.

The picture is the emulator's. src/render.py replays the take's recorded pty byte stream through
pyte and encodes it to the series canvas, so every character on screen was emitted by the shell
and placed by the emulator. Nothing here draws anything: a take row whose picture is a drawing is
the exact defect this re-cut exists to remove, which is why ep9_row_build.py now refuses
surface='take' by name.

The window is the take's own mark for the line, run for the row's audio length. The audio is cut
per STATE from the line's measured runs by ep9_row_build.audio_for, so a take row's voice is cut
the same way a card row's is and the row length is the audio clock.

  python3 src/ep9_take_row.py <row index 1..25> [--start SECONDS]

Refuses, by name, when:
  - the plan does not declare the row a take row (this builder does not paint cards either);
  - no take is mapped to the row;
  - the take's render is missing (it names the render.py command that makes it);
  - the window would run past the end of the footage. A row cannot be longer than its footage, and
    stretching it would hold one picture where the row needs motion. Say so rather than ship it.
"""
import json
import os
import subprocess
import sys

sys.path.insert(0, '/downloads/recut')
sys.path.insert(0, '/downloads/recut/src')

import ep9_row_copy as copy            # noqa: E402
import ep9_row_build as card           # noqa: E402  audio_for: the same cut a card row uses

PLAN = '/downloads/recut/out/ep9-plan-assembled.json'
RENDERS = os.environ.get('KC_RENDERS', '/downloads/recut/out/renders9')
ROWS = os.environ.get('KC_ROWS', '/downloads/recut/out/rows')
FPS = 30

# row -> (take, one mark PER STATE, in state order)
#
# The picture sits at each state's own mark. It used to run as ONE window from the row's opening
# mark for the length of the row's audio, which is the same defect as the frozen card in a
# different costume: the row padded to its audio instead of the audio being cut to its picture. A
# row whose last states name the header result and the search output would have played them over
# footage that never reached those commands. A row with fewer marks than states now refuses.
TAKE = {
    3: ('ep9-hunt-surface', ['hunt-robots', 'hunt-robots', 'hunt-backup', 'hunt-backup',
                             'hunt-version', 'hunt-error', 'hunt-error', 'hunt-error']),
    5: ('ep9-assumption', ['ep9-b2-l1']),
    6: ('ep9-assumption', ['ep9-b2-l2']),
    7: ('ep9-assumption', ['ep9-b2-l3']),
    18: ('ep9-fix-two-effects', ['fix-file', 'fix-file', 'fix-header']),   # three states: the fix
                                                                       # and the repeat in one
                                                                       # picture, then the 404,
                                                                       # then the header
    23: ('ep9-artifact-test', ['art-repo', 'art-run']),
    24: ('ep9-control', ['ctl-missing-vuln', 'ctl-missing-fixed', 'ctl-backup', 'ctl-header',
                         'ctl-robots']),
}


def plan_row(idx):
    rid = 'ep9-%02d' % idx
    plan = json.load(open(PLAN, encoding='utf-8'))
    hit = [r for r in plan['rows'] if r['row'] == rid]
    if not hit:
        raise SystemExit('REFUSED %s: the plan names no such row' % rid)
    return hit[0]


def probe(path):
    out = subprocess.run(['ffprobe', '-v', 'error', '-show_entries', 'format=duration',
                          '-of', 'csv=p=0', path], capture_output=True, text=True, check=True).stdout
    return float(out.strip())


def main():
    idx = int(sys.argv[1])
    row = plan_row(idx)
    rid = row['row']
    if row.get('surface') != 'take':
        raise SystemExit('REFUSED %s: the plan declares surface=%r and this builder cuts footage, '
                         'not cards. Use src/ep9_row_build.py.' % (rid, row.get('surface')))
    if idx not in TAKE:
        raise SystemExit('REFUSED %s (%s): no take is mapped to this row. The plan says it is a '
                         'take row but nothing here says which take or which mark, and a guess is '
                         'how a row ends up showing the wrong screen.' % (rid, row['name']))
    take, state_marks = TAKE[idx]
    render = os.path.join(RENDERS, take + '.mp4')
    if not os.path.exists(render):
        raise SystemExit('REFUSED %s: the take %r is not rendered. Make it first:\n'
                         '  python3 src/render.py takes/%s/runA/events.json %s'
                         % (rid, take, take, render))
    seg = render + '.segments.json'
    if not os.path.exists(seg):
        raise SystemExit('REFUSED %s: %s has no segments record, so its marks have no time and '
                         'the picture would be a guess.' % (rid, render))
    marks = {m['label']: m['ms'] / 1000.0 for m in json.load(open(seg))['marks']}
    for mk in state_marks:
        if mk not in marks:
            raise SystemExit('REFUSED %s: the mark %r is not in %s; it carries %s'
                             % (rid, mk, seg, ', '.join(sorted(marks))))
    dur = float(row['dur'])
    total = probe(render)

    # The plan's own states are the spec. states_for() is the generator that wrote them for the
    # older rows; reading the plan means a row whose copy has been rewritten and voiced under a
    # new line id does not need that id added to ep9_marks' split table first.
    states, line_of_state = [], []
    lid = row['lines'][0]
    for st in row['states']:
        a, b = st['lines']
        states.append((st['text'], a, b, st['start'], st['start'] + st['dur'], st['dur']))
        line_of_state.append(lid)
    # a state may name an absolute time in the take when the output it describes lands after the
    # state's own mark: the picture has to contain the thing the words name, and a mark is when the
    # command starts, not when its answer arrives.
    at_override = [st.get('at') for st in row['states']]
    wav, aud = card.audio_for(states, line_of_state)
    if abs(aud - dur) > 0.05:
        raise SystemExit('REFUSED %s: the states cut %.3f s of audio against a plan duration of '
                         '%.3f s. One of the two is stale and the row would not be the length the '
                         'assembly expects.' % (rid, aud, dur))
    # Two honest shapes. Per state: each state sits on its own mark, for its own audio length.
    # Continuous: one mark, and the footage from it covers the row's whole audio, so the picture
    # reaches everything the states name. One mark with footage SHORTER than the row is neither -
    # that is the row padded to its audio, and it refuses.
    continuous = len(state_marks) == 1
    only_mark = state_marks[0] if continuous else None
    if not continuous and len(state_marks) != len(states):
        raise SystemExit('REFUSED %s: %d state(s) and %d mark(s). Every state needs its own mark, '
                         'or the picture runs as one window and the later states describe what the '
                         'footage has not reached yet.' % (rid, len(states), len(state_marks)))
    if continuous:
        t0 = marks[only_mark]
        if t0 + dur > total + 0.001:
            raise SystemExit('REFUSED %s: one mark and the footage has %.3f s from it, against a '
                             'row of %.3f s. A continuous window only works when the picture reaches '
                             'the end of the audio; otherwise the last states describe what the '
                             'footage has not reached yet. Record a longer take or shorten the copy.'
                             % (rid, total - t0, dur))
        state_marks = None          # handled as one continuous segment below
    os.makedirs('/tmp/ep9-take-segs', exist_ok=True)
    segs, placed = [], []
    if continuous:
        t0 = marks[only_mark]
        sg = '/tmp/ep9-take-segs/%s-00.mp4' % rid
        subprocess.run(['ffmpeg', '-y', '-v', 'error', '-ss', '%.3f' % t0, '-t', '%.3f' % dur,
                        '-i', render, '-c:v', 'libx264', '-crf', '18', '-preset', 'veryfast',
                        '-pix_fmt', 'yuv420p', '-r', str(FPS), sg], check=True)
        segs.append(sg)
        placed.append({'window': 'continuous', 'mark': only_mark, 'at': round(t0, 3),
                       'len': round(dur, 3),
                       'note': 'the footage from this mark covers the row, so the picture runs on '
                               'rather than restarting at each state'})
    for i, (st, mk) in enumerate(zip(states, state_marks or [])):
        span = float(st[5])
        t0 = float(at_override[i]) if at_override[i] is not None else marks[mk]
        if t0 + span > total + 0.001:
            raise SystemExit('REFUSED %s: state %d needs %.3f s from the mark %r at %.3f s and the '
                             'footage ends at %.3f s. A row longer than its footage can only be had '
                             'by holding one picture, which is the defect.'
                             % (rid, i + 1, span, mk, t0, total))
        sg = '/tmp/ep9-take-segs/%s-%02d.mp4' % (rid, i)
        subprocess.run(['ffmpeg', '-y', '-v', 'error', '-ss', '%.3f' % t0, '-t', '%.3f' % span,
                        '-i', render, '-c:v', 'libx264', '-crf', '18', '-preset', 'veryfast',
                        '-pix_fmt', 'yuv420p', '-r', str(FPS), sg], check=True)
        segs.append(sg)
        placed.append({'state': i + 1, 'mark': mk, 'at': round(t0, 3), 'len': round(span, 3)})
    lst = '/tmp/ep9-take-segs/list.txt'
    open(lst, 'w').write(''.join("file '%s'\n" % q for q in segs))
    silent = '/tmp/ep9-take-segs/silent.mp4'
    subprocess.run(['ffmpeg', '-y', '-v', 'error', '-f', 'concat', '-safe', '0', '-i', lst,
                    '-c:v', 'libx264', '-crf', '18', '-preset', 'veryfast', '-pix_fmt', 'yuv420p',
                    '-r', str(FPS), silent], check=True)
    out = os.path.join(ROWS, rid + '.mp4')
    subprocess.run(['ffmpeg', '-y', '-v', 'error', '-i', silent, '-i', wav, '-map', '0:v',
                    '-map', '1:a', '-c:v', 'copy', '-c:a', 'aac', '-ar', '48000', '-b:a', '192k',
                    '-t', '%.3f' % dur, out], check=True)
    json.dump({'row': rid, 'name': row['name'], 'surface': 'take', 'take': take,
               'per_state': placed, 'footage_s': round(total, 3),
               'states': [{'text': s[0], 'start': s[3], 'end': s[4], 'dur': s[5]} for s in states],
               'audio_s': round(aud, 3)},
              open(out[:-4] + '.states.json', 'w'), ensure_ascii=False, indent=1)
    print('built %s  take %s  %d state(s) on their own marks of %.3f s footage  audio %.3f s'
          % (out, take, len(placed), total, aud))
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
