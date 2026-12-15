# ep9-24, the control: what the four requests actually return

This is the evidence for the row's copy, measured on a fresh lab (`rm -rf data/default`, one
server on port 3000, the build chosen per request by the `x-lab-build` header). It exists because
the narration that was written for this row said the four requests "come back empty" and "404 on
the fixed one", and two of the four do neither: `robots.txt` answers 200 with a body that says
`Disallow:` nothing, and the search answers 200 with empty rows.

## The five commands

    curl -s -o /dev/null -w '%{http_code}\n' -H 'x-lab-build: vulnerable' localhost:3000/no-such-path
    curl -s -o /dev/null -w '%{http_code}\n' -H 'x-lab-build: fixed'      localhost:3000/no-such-path
    curl -s -o /dev/null -w '%{http_code}\n' -H 'x-lab-build: fixed'      localhost:3000/backup.sql
    curl -sI -H 'x-lab-build: fixed' localhost:3000/ | grep -ci x-powered-by
    curl -s -H 'x-lab-build: fixed' localhost:3000/robots.txt
    curl -s -H 'x-lab-build: fixed' 'localhost:3000/api/products/search?q=%27'

## The four answers, per build

| request | vulnerable | fixed |
| --- | --- | --- |
| `no-such-path` | 404 | 404 |
| `backup.sql` | 200, the dump: `-- nileshop backup, do not publish`, the `users` table and alice's scrypt hash | 404, `Not found` |
| `robots.txt` | 200, lists `Disallow: /staff` and `Disallow: /api/admin/` | 200, `User-agent: *` / `Disallow:` (nothing hidden) |
| `api/products/search?q=%27` | 200, echoes the built SQL with the quote spliced in | 200, `{"query":"'","rows":[]}` |
| `x-powered-by` (header) | present (1 line) | absent (0) |

So on the fixed build: the dump is gone, the header is gone, robots hides nothing, and the search
returns no rows. Four different defences doing four different things - not one blunt 404.

## The copy for the row, one clause per state

| state | line | the request it is over |
| --- | --- | --- |
| 1 | والـcontrol؟ مسار مش موجود | `no-such-path` |
| 2 | 404 في النسختين | the same path on both builds |
| 3 | والنسخة الاحتياطية اتشالت | `backup.sql` |
| 4 | والهيدر مش موجود | `x-powered-by` |
| 5 | وrobots مش بيخفي حاجة، والبحث بيرجع صفر | `robots.txt` and the search |

The take `takes/ep9-control` records exactly these six commands in this order, marked
`ctl-missing-vuln`, `ctl-missing-fixed`, `ctl-backup`, `ctl-header`, `ctl-robots`, `ctl-search`,
and was recorded twice from a fresh database each time: `runA` and `runB` end on the same screen,
character for character (`src/compare.py`).

The row cannot be assembled until this copy is voiced: its audio is cut from the voice manifest's
runs, and there are no runs for words that have not been spoken. Nothing in this row is voiced
here, and nothing is stretched to fit the old audio.
