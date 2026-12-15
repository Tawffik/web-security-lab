#!/usr/bin/env python3
"""The per-picture record the gate reads, written by the renderer as it paints.

WHY THIS EXISTS, in the gate's own words about what happens to a payload that is
trimmed to look tidy (gate.py frames_meta, 1.2.25):
  - "Dropping `drawn` and `plan` here is why DRAWN TEXT could not leave
     NOT_APPLICABLE whatever a builder wrote: check_drawn_text is sound, and its
     input never arrived. A loader that keeps only scalars silently deletes every
     structured field a later check was built for."
  - "THE JOIN KEY BELONGS ON THE RECORD, NOT ONLY IN THE INDEX ... by_time was keyed
     from the item and the record it pointed at then dropped `t`, so every reader
     that joins THROUGH the record looked for a time on an object that never carried
     one and read zero."
One defect twice, one layer apart. So: every field a check reads lives on the record,
the join key included, and nothing is trimmed for tidiness.

The payload is versioned and hashed. It is an input to a verdict, so a sheet that
does not name the payload it was judged against cannot be reproduced.

  builder side:  write_row_record(row_dir, row_name, state_index, t_in_row, kind,
                                  drawn, code=None, painted=None)
  assembly side: assemble(timeline_path, out_path, row_dir)
"""
import hashlib
import json
import os

VERSION = 1


def write_row_record(row_dir, row_name, state_index, t_in_row, kind, drawn,
                     code=None, painted=None):
    """One record per painted picture. `drawn` is the string the renderer painted,
    exactly as painted; when it painted something that is not a string - a path, a
    rule, a highlight - pass painted=<what it was> and drawn=None, so the record
    says WHAT instead of leaving a hole."""
    os.makedirs(row_dir, exist_ok=True)
    rec = {'row': row_name, 'state_index': state_index,
           't_in_row': round(float(t_in_row), 3), 'kind': kind}
    if drawn is not None:
        rec['drawn'] = drawn
    else:
        rec['drawn'] = None
        rec['drawn_absent'] = painted or 'painted, and the renderer did not describe it'
    if code:
        rec['code'] = code
    path = os.path.join(row_dir, row_name + '.frames.jsonl')
    with open(path, 'a', encoding='utf-8') as f:
        f.write(json.dumps(rec, ensure_ascii=False) + '\n')
    return rec


def assemble(timeline_path, out_path, row_dir):
    """Row records plus the row's start in the episode become the payload."""
    tl = json.load(open(timeline_path, encoding='utf-8'))
    frames = []
    missing = []
    for row in tl['rows']:
        path = os.path.join(row_dir, row['name'] + '.frames.jsonl')
        if not os.path.exists(path):
            missing.append(row['name'])
            continue
        for line in open(path, encoding='utf-8'):
            line = line.strip()
            if not line:
                continue
            rec = json.loads(line)
            t = round(row['start'] + rec['t_in_row'], 3)
            # EMIT WHAT IS TRUE: drawn is the string, not a wrapper object (main, 15:19).
            # A {"text": ...} shape works today only because it defeats a loader that
            # drops scalars, which would encode the instrument's bug into the estate's
            # data format. The gate is fixing the loader to keep a string drawn at top
            # level the way it already keeps `text`. src/prove_drawn_drop.py keeps the
            # evidence for both shapes so the defect stays reproducible after the fix.
            entry = {'id': '%s-%d' % (row['name'], rec['state_index']),
                     't': t, 't_source': 'renderer paint time + row start',
                     'file': os.path.basename(row['src']),
                     'kind': rec['kind'], 'drawn': rec.get('drawn')}
            if rec.get('drawn_absent'):
                entry['drawn_absent'] = rec['drawn_absent']
            if rec.get('code'):
                entry['code'] = rec['code']
            frames.append(entry)
    frames.sort(key=lambda e: (e['t'], e['id']))
    # THE CONTRACT SHAPE, from gates/live-gate/INPUT-SCHEMAS.md family 2 - not the shape
    # I inferred from the parser. payload_version, a top-level states[] declaration and
    # the lab identity are required or documented there; a payload without states makes
    # the sheet fall back to the plan's rows for its surface declaration.
    states = []
    for row in tl['rows']:
        states.append({'id': row['name'], 'surface': row.get('surface'),
                       'kind': row.get('surface'), 'start': row.get('start'),
                       'end': round((row.get('start') or 0) + (row.get('dur') or 0), 3),
                       'row': row['name']})
    # plan comes from the card-copy BASELINE, by row id and state id - never from the
    # builder and never from the timeline: a check's two sides need two producers.
    baseline = {}
    bpath = '/downloads/recut/out/card-copy-baseline.json'
    if os.path.exists(bpath):
        for line in json.load(open(bpath, encoding='utf-8')).get('lines', []):
            baseline[line['state_id']] = line['line']
    planned = 0
    for e in frames:
        if e['id'] in baseline:
            e['plan'] = [baseline[e['id']]]
            e['plan_source'] = 'card-copy baseline extracted from the build 15 Dec 2026'
            planned += 1
    payload = {'payload_version': 3, 'source': timeline_path, 'frames': frames,
               'states': states, 'rows_without_record': missing,
               'lab_root': '/downloads/lab',
               'plan_source': 'out/card-copy-baseline.json (extracted from the build, not reviewed as copy)',
               'frames_with_plan': planned}
    blob = json.dumps(payload, ensure_ascii=False, indent=1)
    open(out_path, 'w', encoding='utf-8').write(blob)
    digest = hashlib.sha256(blob.encode('utf-8')).hexdigest()
    open(out_path + '.sha256', 'w', encoding='utf-8').write(digest + '\n')
    return {'frames': len(frames), 'missing_rows': len(missing), 'sha256': digest,
            'frames_with_plan': planned, 'states': len(states)}
