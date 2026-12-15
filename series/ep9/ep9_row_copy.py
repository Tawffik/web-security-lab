"""ep9 row copy: every row's states, in order, with the measured length of each.

The marks pass measured sentences. This turns them into states: a sentence that was
ruled too long is replaced by its ruled split, and every state carries the span it will
occupy, computed from the run manifest, not from a character count.

A state's text must be spoken while the state is up, so a state cannot be shorter than
its own speech and cannot be two sentences that need two pictures.
"""
import json, os, sys
sys.path.insert(0, '/downloads/recut')
from ep9_marks import MAP
# THE MANIFEST MUST SURVIVE THE BOX. It lived only in /tmp, which the sandbox wipes on restart,
# so every span in this module was one restart away from being unreproducible - the same defect
# as an OCR cache under the temp dir. The copy in out/ is the one to read; /tmp is the fallback
# for a run that has just produced it.
_MAN_CANDIDATES = tuple(filter(None, (os.environ.get('EP9_RUNS_MANIFEST'),
                                      '/downloads/recut/out/ep9-runs-manifest.json',
                                      '/tmp/ep9runs/manifest.json')))
_MAN = next((p for p in _MAN_CANDIDATES if os.path.exists(p)), None)
if _MAN is None:
    raise SystemExit('no ep9 run manifest: looked in %s' % (', '.join(_MAN_CANDIDATES),))
man = json.load(open(_MAN))
SPLITS = {
    # a checklist, then where it lives
    ('ep9-b1-l2', 'والشيك ليست اللي بمشي عليها هي نفسها في التطبيق، عند lab/hunt'): [
        ('والشيك ليست اللي بمشي عليها هي نفسها في التطبيق', [1, 2]),
        ('عند lab/hunt', [3, 3])],
    # the date, then the rest of the line
    ('ep9-b7-l3', 'سجّل التاريخ: تلاتاشر ديسمبر ألفين وستة وعشرين'): [
        ('سجّل التاريخ', [1, 1]),
        ('تلاتاشر ديسمبر ألفين وستة وعشرين', [2, 4])],
    # the file name, then what the code thinks it is
    ('ep9-b2-l1', 'يعني الكود فاكر إن قايمة robots.txt طريقة تخبية'): [
        ('يعني الكود فاكر إن قايمة robots.txt', [13, 16]),
        ('طريقة تخبية', [17, 17])],
    # the first state is the card; the rule is the second
    ('ep9-b4-l2', 'الباحث، قواعده إن الملف ملف عام على السيرفر'): [
        ('الباحث، قواعده إن الملف', [2, 2]),
        ('ملف عام على السيرفر', [3, 3])],
    # "X returns Y" splits before Y: the result is its own picture
    ('ep9-b9-l2', 'الـcontrol: sam بيقرا تذكرته. 200'): [
        ('الـcontrol: sam بيقرا تذكرته', [3, 4]),
        ('200', [5, 5])],
    ('ep9-b9-l2', 'الهجوم: ada بتقرا نفس التذكرة. 200'): [
        ('الهجوم: ada بتقرا نفس التذكرة', [8, 10]),
        ('200', [11, 11])],
    ('ep9-b10-l1', 'الـcontrol إن مسار مش موجود بيرجع 404 نضيف'): [
        ('الـcontrol إن مسار مش موجود', [5, 5]),
        ('بيرجع 404 نضيف', [6, 6])],
    ('ep9-b10-l5', 'مسار مش موجود بيرجع 404 في النسختين'): [
        ('مسار مش موجود', [2, 2]),
        ('بيرجع 404 في النسختين', [3, 3])],
    # a negation has a picture waiting for it, so the short second state is correct
    ('ep9-b10-l1', 'بص، فيه مكان في نفس المحطة مش هوريه'): [
        ('بص، فيه مكان في نفس المحطة', [1, 2]),
        ('مش هوريه', [3, 3])],
    # existence, then naming
    ('ep9-b9-l5', 'وواحد الفحص كان موجود، بس مش مسمّى فحص'): [
        ('وواحد الفحص كان موجود', [8, 9]),
        ('بس مش مسمّى فحص', [10, 10])],
    # the actor, then what they walk away with
    ('ep9-b7-l2', 'أي حد بيوصل للمتجر بياخد هاشات كلمات السر للحسابين'): [
        ('أي حد بيوصل للمتجر', [3, 3]),
        ('بياخد هاشات كلمات السر للحسابين', [4, 4])],
}
ROWS = [
    (1, 'card the two targets', ['ep9-b0-l1']),
    (2, 'card the question and the answer', ['ep9-b0-l2', 'ep9-b0-l3']),
    (3, 'take the surface', ['ep9-b1-l1']),
    (4, 'card the checklist', ['ep9-b1-l2']),
    (5, 'take ep9-b2-l1', ['ep9-b2-l1']),
    (6, 'take ep9-b2-l2', ['ep9-b2-l2']),
    (7, 'take ep9-b2-l3', ['ep9-b2-l3']),
    (8, 'card the smell and which to take first', ['ep9-b3-l1', 'ep9-b3-l2']),
    (9, 'card what would make it not worth it', ['ep9-b3-l3']),
    (10, 'card reader one', ['ep9-b4-l1']),
    (11, 'card reader two and the disagreement', ['ep9-b4-l2', 'ep9-b4-l3']),
    (12, 'card steps four and five', ['ep9-b5-l1', 'ep9-b5-l2']),
    (13, 'card the attack', ['ep9-b6-l1']),
    (14, 'card the two confirmations', ['ep9-b6-l2', 'ep9-b6-l3']),
    (15, 'card what changed and the finding', ['ep9-b7-l1', 'ep9-b7-l2']),
    (16, 'card the date and the gaps', ['ep9-b7-l3']),
    (17, 'card the fix that is not a fix', ['ep9-b8-l1']),
    (18, 'terminal the fix and its proof', ['ep9-b8-l2', 'ep9-b8-l3']),
    (19, 'card the lesson', ['ep9-b8-l4']),
    (20, 'card the second app and its first place', ['ep9-b9-l1', 'ep9-b9-l2']),
    (21, 'card the other places and the number', ['ep9-b9-l3', 'ep9-b9-l4', 'ep9-b9-l5']),
    (22, 'card the place not shown', ['ep9-b10-l1']),
    (23, 'terminal smells and the artifact', ['ep9-b10-l2', 'ep9-b10-l3']),
    (24, 'terminal the line and the control', ['ep9-b10-l4', 'ep9-b10-l5']),
    (25, 'card what was not tested and what is next', ['ep9-b10-l6', 'ep9-b10-l7']),
]
LIMIT = 3.4667
def states_for(line):
    runs = {r['i']: r for r in man[line]['runs']}
    out = []
    for text, ids in MAP[line]:
        parts = SPLITS.get((line, text))
        if parts is None:
            parts = [(text, ids)]
        for t, rr in parts:
            a = runs[rr[0]]['start']
            last = runs[rr[-1]]
            b = last['start'] + last['len']
            out.append((t, rr[0], rr[-1], a, b, b - a))
    return out
lines_done = set()
md = []
md.append('# ep9 row copy: every row, every state, in order, with its measured length')
md.append('')
md.append('Built from the marks pass: silencedetect at -32 dB / 0.12 s at 33 ms resolution, each')
md.append('speech run cut with a 0.25 s padded window at 16 kHz and transcribed on its own. The')
md.append('lengths are run spans, so a state includes the silence inside it and the copy can be')
md.append('voiced straight from this table.')
md.append('')
md.append('**The per-state limit is 3.4667 s** (a frame under the 3.5 s bar). A state is one picture,')
md.append('and its text is spoken while it is up.')
md.append('')
md.append('## Rules the splits obey, stated once')
md.append('')
md.append('1. **"X returns Y" splits before Y.** A viewer who sees the claim and the 404 in one frame')
md.append('   reads the 404 as part of the claim rather than as evidence for it. The result is always')
md.append('   its own picture. Ruled on b9-l2 and b10-l1/b10-l5, and it applies to every sentence of')
md.append('   that shape in the episode.')
md.append('2. **A cut that separates a verb from its object is not available.** A sentence about')
md.append('   nobody doing anything is worse than a longer first state.')
md.append('3. **A short second state is correct when it is a negation and thin when it is a number.**')
md.append('   A negation shows something becoming absent and the lane already renders a negated thing')
md.append('   dead; a number shows nothing to look at.')
md.append('4. **A sentence refuses the ceiling when a different picture cannot start at its seam.**')
md.append('   The test is not punctuation. A colon before a list is a beat; a comma before "his rule')
md.append('   is" is not.')
md.append('')
md.append('---')
md.append('')
over = []
md.append('## What the copy adds up to')
md.append('')
all_states = [(ln, line, t) for _, _, lines in ROWS for line in lines for (t, r0, r1, a, b, ln) in states_for(line)]
all_states.sort(reverse=True)
md.append('%d states across 25 rows, %d lines. Nothing over the limit: %s.'
          % (len(all_states), len(lines_done),
             'yes' if not over else 'NO - %d still over' % len(over)))
md.append('')
md.append('| length | line | state |')
md.append('| --- | --- | --- |')
md.append('')
md.append('The ten longest are listed because the risk column in the notes carries the longest')
md.append('state per row, and these are the ones a shooter has no room to add a word to.')
md.append('')


def main():
    for num, name, lines in ROWS:
        md.append('## Row %d - %s' % (num, name))
        md.append('')
        md.append('| # | state | line | runs | start-end | length |')
        md.append('| --- | --- | --- | --- | --- | --- |')
        n = 0
        longest = (0.0, '')
        for line in lines:
            for t, r0, r1, a, b, ln in states_for(line):
                n += 1
                flag = ' **OVER**' if ln > LIMIT else ''
                md.append('| %d | %s | `%s` | %d-%d | %.3f-%.3f | %.3f%s |'
                          % (n, t, line, r0, r1, a, b, ln, flag))
                if ln > LIMIT:
                    over.append((ln, line, t))
                if ln > longest[0]:
                    longest = (ln, t)
            lines_done.add(line)
        total = sum(s[5] for line in lines for s in states_for(line))
        md.append('')
        md.append('%d states, %.3f s of speech, ceiling %d x 3.4667 = %.3f s, longest %.3f%s'
                  % (n, total, n, n * LIMIT, longest[0],
                     ' - cannot take another word' if longest[0] > 3.1 else ''))
        md.append('')
    for ln, line, t in all_states[:10]:
        md.append('| %.3f | `%s` | %s |' % (ln, line, t))
    open('/downloads/recut/out/ep9-row-copy.md', 'w', encoding='utf-8').write('\n'.join(md) + '\n')
    print('rows: %d, states: %d, over: %d' % (len(ROWS), len(all_states), len(over)))
    for ln, line, t in all_states[:8]:
        print('%.3f %s %s' % (ln, line, t[:45]))
    if over:
        print('STILL OVER:')
        for ln, line, t in over:
            print('  %.3f %s %s' % (ln, line, t[:45]))


if __name__ == '__main__':
    main()
