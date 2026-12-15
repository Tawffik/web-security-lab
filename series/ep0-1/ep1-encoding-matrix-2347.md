# What the app actually does with the encoding and redirect forms

Measured 2026-12-15 23:47:28 and 23:47:40 on the pinned lab `security-lab-b221158`
(`/home/sandbox/work/labB/security-lab-b221158`, git b221158) running on localhost:3000.

Command, per row, per build:

    curl -s -o /dev/null -D- -H 'x-lab-build: <fixed|naive|vuln>' 'http://localhost:3000/go?next=<payload>'

Status and `Location` are reported; `Location` is the app's own echo, not a browser's resolution.

## Encoding forms

| payload | fixed | naive | vuln |
|---|---|---|---|
| `//evil.example` | 400 | 302 `//evil.example` | 302 `//evil.example` |
| `%2F%2Fevil.example` | 400 | 302 `//evil.example` | 302 `//evil.example` |
| `%2F/evil.example` (one encoded, one not) | 400 | 302 `//evil.example` | 302 `//evil.example` |
| `/%2Fevil.example` | 400 | 302 `//evil.example` | 302 `//evil.example` |
| `%2f%2Fevil.example` (mixed case) | 400 | 302 `//evil.example` | 302 `//evil.example` |
| `%252F%2Fevil.example` (first slash double-encoded) | 400 | 302 `%2F/evil.example` | 302 `%2F/evil.example` |
| `%25252F%25252Fevil.example` (triple) | 400 | 302 `%252F%252Fevil.example` | 302 `%252F%252Fevil.example` |
| `%C0%AFevil.example` (overlong UTF-8 slash) | 400 | **500** | **500** |
| `%E0%80%AFevil.example` (3-byte overlong) | 400 | **500** | **500** |
| `%68%74%74%70%3A%2F%2Fevil.example` | 400 | 400 | 302 `http://evil.example` |
| `https%3A%2F%2Fevil.example` | 400 | 400 | 302 `https://evil.example` |
| `https:evil.example` | 400 | 302 `https:evil.example` | 302 `https:evil.example` |

## Non-encoding forms

| payload | fixed | naive | vuln |
|---|---|---|---|
| `javascript:alert(1)` | 400 | 302 `javascript:alert(1)` | 302 `javascript:alert(1)` |
| `javascript%3Aalert(1)` | 400 | 302 `javascript:alert(1)` | 302 `javascript:alert(1)` |
| `//evil.example%00` (NUL) | 400 | **500** | **500** |
| `%5C%5Cevil.example` | 400 | 302 `\\evil.example` | 302 `\\evil.example` |
| `\\evil.example` | 400 | 302 `\\evil.example` | 302 `\\evil.example` |
| `/%09/evil.example` (tab) | 400 | 302 `/\t/evil.example` | 302 `/\t/evil.example` |
| `//evil.example:8080` | 400 | 302 `//evil.example:8080` | 302 `//evil.example:8080` |
| `///evil.example` | 400 | 302 `///evil.example` | 302 `///evil.example` |

## What this says

1. **Every one of the twenty payloads returns 400 on the fixed build.** No partial, mixed-case, double, triple or
   overlong encoding of a slash gets past the fix, and neither does `javascript:`, a NUL, a backslash pair or a tab.
   There is no encoding form in this table that the fixed build mishandles.
2. Therefore "the other encoding forms were not tested" is not a safe sentence to put on screen. The forms are
   handled, and saying they were left untested is the same defect as D1: the app settles it the other way.
3. **The naive and vuln builds crash** on a NUL (`%00`) and on both overlong UTF-8 slashes: HTTP 500, not a redirect
   and not a rejection. That is a real behaviour nobody in the episode has shown, and it is not a bypass - it is an
   unhandled input. If ep1 or ep2 wants an untested thing that is genuinely untested, this is one.
4. `javascript:alert(1)` is echoed into `Location` by both vulnerable builds. That is a live open redirect to a
   `javascript:` URL, and it is on screen nowhere in ep1.
