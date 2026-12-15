#!/usr/bin/env python3
"""Standing checks on a fix tree, before anything is assembled or gated from it.

Three checks, each of which has caught something real today:

1. TWIN COMPARISON - every row in a fix tree against its delivered twin, length and
   frame count. Five rows killed mid-encode left truncated mp4s (24.933 s against
   36.133 s, 11.967 s against 48.767 s, and three more) and the assembler's warn-only
   length rule let a 514.285 s master through against a 617.152 s episode. The
   comparison found them; the assembler never would have.

2. PAYLOAD AGAINST THE ROWS - the frame records a payload declares for a row against
   the row's actual frame count. A record for a picture that is not in the deck is the
   same defect from the other side: two artefacts from one build, one of them checked.

3. DECLARED LENGTH - a row whose length differs from the last assembly is refused
   unless the timeline's own entry for that row was changed with it. A declared change
   is a decision someone made; an undeclared one is a truncated encode.

  python3 src/check_fix_tree.py [--fix out/rows-fix] [--delivered out/rows]
"""
import argparse
import glob
import json
import os
import subprocess

FPS = 30.0
FRAME = 1.0 / FPS


def probe(p):
    r = subprocess.run(['ffprobe', '-v', 'error', '-select_streams', 'v:0',
                        '-show_entries', 'stream=duration,nb_frames',
                        '-of', 'csv=p=0', p], capture_output=True, text=True)
    if r.returncode != 0 or not r.stdout.strip():
        return None, None
    parts = r.stdout.strip().split(',')
    try:
        dur = float(parts[0])
    except (ValueError, IndexError):
        dur = None
    try:
        nf = int(parts[1])
    except (ValueError, IndexError):
        nf = None
    return dur, nf


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--fix', default='/downloads/recut/out/rows-fix')
    ap.add_argument('--delivered', default='/downloads/recut/out/rows')
    ap.add_argument('--payload', default='/downloads/recut/out/ep8.frames.json')
    ap.add_argument('--timeline', default='/downloads/recut/out/ep8.timeline.declared.json')
    a = ap.parse_args()

    refusals, notes = [], []
    declared = {}
    if os.path.exists(a.timeline):
        for row in json.load(open(a.timeline, encoding='utf-8'))['rows']:
            declared[row['name']] = float(row.get('dur') or 0)

    # 1 + 3: twin comparison and declared length
    for fix in sorted(glob.glob(os.path.join(a.fix, '*.mp4'))):
        name = os.path.basename(fix)
        fd, fn = probe(fix)
        old = os.path.join(a.delivered, name)
        if not os.path.exists(old):
            notes.append('%s: no delivered twin' % name)
            continue
        dd, dn = probe(old)
        if fd is None or dd is None:
            refusals.append('%s: unreadable (%s)' % (name, 'fix' if fd is None else 'delivered'))
            continue
        delta = fd - dd
        if abs(delta) > FRAME:
            declared_ok = abs(declared.get(name[:-4], -1) - fd) <= FRAME
            refusals.append('%s: %.3f s against %.3f s delivered, %+.3f s %s, %s'
                            % (name, fd, dd, delta,
                               'short' if delta < 0 else 'long',
                               'DECLARED' if declared_ok else 'not declared'))
        elif dn is not None and fn is not None and abs(fn - dn) > 1:
            refusals.append('%s: frame count %d against %d delivered, not declared'
                            % (name, fn, dn))

    # 2: payload against the rows
    if os.path.exists(a.payload):
        pay = json.load(open(a.payload, encoding='utf-8'))
        per_row = {}
        for f in pay.get('frames', []):
            per_row.setdefault(os.path.splitext(f.get('file') or '')[0], 0)
            per_row[os.path.splitext(f.get('file') or '')[0]] += 1
        for row, n in sorted(per_row.items()):
            fix = os.path.join(a.fix, row + '.mp4')
            if not os.path.exists(fix):
                notes.append('payload declares %d frame(s) for %s, which is not in the fix tree'
                             % (n, row))
                continue
            fd, fn = probe(fix)
            if fd is None:
                refusals.append('%s: payload declares %d frame(s) for an unreadable row' % (row, n))
                continue
            if fn is not None and n > fn:
                refusals.append('%s: payload declares %d frame(s), the row carries %d'
                                % (row, n, fn))

    print('refusals: %d' % len(refusals))
    for r in refusals:
        print('  REFUSED', r)
    print('notes: %d' % len(notes))
    for n in notes:
        print('  note   ', n)
    return 1 if refusals else 0


if __name__ == '__main__':
    raise SystemExit(main())
