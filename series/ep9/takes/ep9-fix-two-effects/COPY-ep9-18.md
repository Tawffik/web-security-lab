# ep9-18, the fix and its proof: what the capture holds

The row was 28.997 s of narration over an 11.167 s capture, and 17 states. The take
`ep9-fix-two-effects` runs exactly two commands, in one pass, against the fixed build:

    curl -s -w '\n%{http_code}\n' -H'x-lab-build: fixed' localhost:3000/backup.sql
    Not found
    404

    curl -sI -H 'x-lab-build: fixed' localhost:3000/ | grep -ci x-powered-by
    0

That is the whole picture: the dump is not served any more, and the header is gone. The other
eight states narrated the fix's parts and the CWE-200 / OWASP A02 labels, which are commentary over
the same two commands rather than work of their own; they are what makes the row eighteen seconds
longer than its footage.

## The copy, one clause per state

Three states, not four. The 404 lands at 2.233 s in the take, 1.433 s after the opening mark, so
the first two clauses (40 characters, 2.7-3.0 s of voice) could not both be said before the output
appeared - the 404 would show while the words that name it were still being spoken. States one and
two are merged.

| state | line | chars | over |
| --- | --- | --- | --- |
| 1 | الفيكس، نفس الريكوست | 20 | the fixed build, the same request again |
| 2 | بيرجع 404 | 9 | `Not found` / `404` at 2.233 s |
| 3 | والهيدر مش موجود | 16 | the second curl printing `0` |

The runs file the voice lane owns (RUNS-ep9-18.json, beside this) is the authority for the words
and the windows; this table is the evidence they were written against.

## Why the labels are not in the copy

CWE-200 and OWASP A02 are the classification of the finding, and the row's picture does not show
them - the terminal prints `404` and `0`. A row may describe the artifact; it may not describe its
own production, and it may not name a classification the screen does not carry. If the labels
belong in the episode they belong on the row that shows the finding being classified, with that
row's picture behind them.

## Status

The row cannot be assembled until this copy is voiced: the row's audio is cut from the voice
manifest's runs and there are no runs for words nobody has spoken. The take is `ep9-fix-two-effects`
(recorded twice, final screens identical), its render is `out/renders9/ep9-fix-two-effects.mp4`
at 11.140 s, and the builder is `ep9_take_row.py` with row 18 mapped to `fix-file`.
