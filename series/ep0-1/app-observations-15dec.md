# App observations, 15 December - the malformed-input 500s

Measured 2026-12-15 23:47:28 and 23:47:40 on the pinned lab `security-lab-b221158` (git b221158) on localhost:3000,
with `curl -s -o /dev/null -D- -H 'x-lab-build: <build>' 'http://localhost:3000/go?next=<payload>'`.
Full matrix: `ep1-encoding-matrix-2347.md`.

## The observation

Three payloads make the **broken builds throw** rather than redirect or reject:

| payload | fixed | naive | vuln |
|---|---|---|---|
| `//evil.example%00` (a NUL) | 400 | **500** | **500** |
| `%C0%AFevil.example` (2-byte overlong UTF-8 slash) | 400 | **500** | **500** |
| `%E0%80%AFevil.example` (3-byte overlong UTF-8 slash) | 400 | **500** | **500** |

This is not a bypass. It is an unhandled input: the app answers HTTP 500 with an error body instead of a redirect,
and the fixed build answers 400 to the same three.

## Why it is worth keeping

Nothing in ep1 shows this. Every limit the episode states is about a redirect that does get followed; this is the
app falling over instead of redirecting. It is a real, reproducible behaviour on the pinned build, it takes three
requests to demonstrate, and it is the honest half of b13's limits line: malformed input against the broken builds
was never tested on screen.

## What it is not

It is not evidence that the fix is incomplete. The fixed build rejects all three. It is not a redirect to an
attacker origin. It is a crash, and a crash in a demo that is selling "here is how the bug works" is a different
kind of finding from the bug itself.
