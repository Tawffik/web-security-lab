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

## The copy, one clause per state, to what the two commands show

| state | line | over |
| --- | --- | --- |
| 1 | الفيكس، والإثبات | the prompt for the fixed build |
| 2 | نفس الريكوست، بعد الفيكس | the first curl running |
| 3 | بيرجع 404 | `Not found` / `404` |
| 4 | والهيدر مش موجود | the second curl printing `0` |

Four states, about 10-11 s of voice against 11.167 s of footage, so the row is the length of its
capture rather than twice it.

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
