# ep9-23, the artifact: what the capture holds, and what came out

The row was 32.086 s and 21 states over a 10.867 s capture. The take `ep9-artifact-test` runs two
commands:

    ls
    node test/run-tests.js

and the second one prints its own verdict, which is the number the row ends on:

    PASS  target control: sam reads his own ticket 1                                      200
    PASS  target attack: ada reads sam's ticket 1 (BOLA, the class from s5)               200
    PASS  target attack: the search term is reflected as markup (XSS, the class from s8)  raw markup
    PASS  target attack: next=//evil.example leaves the site (the class from s1)          302 -> //evil.example
    PASS  target control: invoice id 1 downloads                                          200
    PASS  target NEGATIVE: the id is cast to a number, traversal never lands              400 leaked=false
    110/110 passed

## What came out, and why

States 1-13 - the smells (a public backup, a version header, a stack in the error, robots counting
instead of hiding, a 200 where a 404 belongs) and the checks list - describe work that is in the
HUNT take, not in this one. The viewer would be told about a public backup while looking at `ls`.
Those states either belong to the row that carries the hunt footage or they do not ship; they are
not re-recorded to fit, and they are not left where they were.

## The copy, one clause per state, to what the two commands show

| state | line | over |
| --- | --- | --- |
| 1 | خد الأرتيفاكت اللي بيتنشر مع الحلقة | `ls` |
| 2 | التمرين والفيكسات في المستودع | `ls` output |
| 3 | والاختبار بيشغّل كل زوج لوحده | the test run starting |
| 4 | مية وعشرة من مية وعشرة | `110/110 passed` |

Four clauses against 10.867 s of footage, which is what the capture can carry. The number the row
ends on is printed by the command it is over - the row does not claim a number its picture does
not show.

## Status

Not assembled. The plan still carries the old 21 states, so `ep9_take_row.py` refuses the row by
name until the states come down to these four and the copy is voiced. Take, marks (`art-repo` at
0.800 s, `art-run` at 2.840 s) and this evidence are in the repo.
