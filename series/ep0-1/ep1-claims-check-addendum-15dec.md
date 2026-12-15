# Addendum to ep1's claims check, 15 December - the app's answer about `javascript:`

`ep1-claims-check.md` row 10 records that b13's fourth sentence is about what is next, and it names `javascript:`
among the things not tested. The claims check is left as written; this is the measurement that sits beside it.

Measured 2026-12-15 23:47:40, pinned lab `security-lab-b221158`, same command as the matrix:

| payload | fixed | naive | vuln |
|---|---|---|---|
| `javascript:alert(1)` | 400 | 302, `Location: javascript:alert(1)` | 302, `Location: javascript:alert(1)` |
| `javascript%3Aalert(1)` | 400 | 302, `Location: javascript:alert(1)` | 302, `Location: javascript:alert(1)` |

So the app does not reject `javascript:` in the broken builds - it echoes it into `Location` after decoding the
colon. A browser following that Location runs the script on the app's own origin. The fixed build returns 400.

This confirms the sentence's placement as "what is next" rather than "what was not tested": the sink is real and
the app has an answer for it. The claims check's note that `javascript:` was untested now has that answer beside it,
and the claim that it is untested should not be made on screen.
