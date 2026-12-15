# ep1 narration-claims check

Master read: /downloads/web-security-ep1v24.mp4, 269.633 s, 8,089 frames, md5 50034adc182d7097f05572bf8f82c5de.
Narration read: /home/sandbox/work/prod/ep1-narration.json, 13 entries. Plan read: /downloads/timeline-states-ep1v23.json, 34 rows.
Frames read: decoded from the master at the times named in each row below, OCR ara+eng psm 6, one frame per named time; the b8a and b8b beats were sampled at nine and four points across their spans because a single mid-beat frame showed two different surfaces.
App behaviour: measured live at 15:26-15:31 on the pinned lab b221158, `curl -sD- -o /dev/null -H 'x-lab-build: <naive|vuln|fixed>' 'localhost:3000/go?next=<payload>'`.

Three things are reported per claim and then the disagreements: what the NARRATION says, what the PICTURE says, what the APP does.

## The app, measured (the reference column)

| payload | naive | vuln | fixed |
|---|---|---|---|
| /orders | 302 Location /orders | 302 Location /orders | 302 Location /orders |
| //evil.example | 302 Location //evil.example | 302 Location //evil.example | 400, no Location |
| /\evil.example (%5C) | 302 Location /\evil.example | 302 Location /\evil.example | 400, no Location |
| %2F%2Fevil.example | 302 Location //evil.example | 302 Location //evil.example | 400, no Location |
| https:evil.example | 302 Location https:evil.example | 302 Location https:evil.example | 400, no Location |
| https%3A%2F%2Fevil.example | 400, no Location | 302 Location https://evil.example | 400, no Location |

## Claims, by beat

| # | beat | narration says | picture shows | app says | verdict |
|---|---|---|---|---|---|
| 1 | b2 | the line that uses `next` takes it as it is | 30.0 s: "URL + FOUR PARTS" card (scheme/host/port/query); 40.0 s: "ORIGIN + SCHEME + HOST + PORT" card. No frame in the beat shows the line | s1.js:36-48 uses `next` unvalidated on vuln; the fixed branch adds safeNext | UNPROVEN as a picture (true of the app, absent from the picture) |
| 2 | b3 | `/orders` returns 302 and Location `/orders`, in both builds | 54.6 s: "302 Found / Location: /orders / # control, vulnerable build ... # control, naive build" | all three builds: 302 Location /orders | PROVEN |
| 3 | b4 | 302, Location `//evil.example`; the browser reads the two slashes as a host | 73.0 s: 302 Found, Location: //evil.example | vuln: 302 Location //evil.example. Browser probe (ep0-lim-browser-probe.json): lands on http://evil.example/ | PROVEN |
| 4 | b5 | the server asks "does it start with a slash", the browser asks "what origin", both right alone, the gap is the bug | 83.5 s: "TWO READERS, ONE VALUE", URL parse panel, origin = evil.example for // | naive rejects https:// (400) and passes // (302): the two questions really do differ | PROVEN |
| 5 | b6 | the query parser decodes the percent-encoding before the line reads it, so the line sees `//evil.example`, not what was sent | 107.5 s: request `o?next=//evil.example` (encoded), 302, Location: //evil.example | vuln: %2F%2Fevil.example returns 302 Location //evil.example | PROVEN |
| 6 | b7 | the first fix rejects URL shapes: the correct shape is rejected, `https` with one slash passes, `//evil.example` passes too | 112.5 s: s1 lines 41-43, comment "It stops https://evil.example and lets //evil.example straight through, because a scheme-relative URL does not look like one" | naive: https://evil.example 400; https:evil.example 302; //evil.example 302 | PROVEN |
| 7 | b8a | the fixed build: three of them, all 400 - `//evil.example`, the inverted one, and the third the same as the first but encoded | 121.5-124.5 s: the code card (s1 41-43). 128.0-144.5 s: the control terminal, vuln 302 /orders then naive 302 /orders. No frame in the beat shows the fixed build or a 400 | fixed: 400 on all three | UNPROVEN as a picture (the claim is true of the app; the beat that should show it does not) |
| 8 | b8b | the thing that must work: same control request, 302, Location `/orders`; the fix is not confined | 148.5-151.5 s: "# the patch everyone writes first: naive build ... shape 1: //evil.example ... 302"; 154.5 s: vuln control, 302 Location /orders | fixed: /orders 302 Location /orders | PROVEN |
| 9 | b9 | four sentences: the line, the control, what was not tested, what is next | 160.9 s: fixed control, 302 Location /orders; 168.0 s: naive build, `next=http://evil.example`, 400 Bad Request | fixed: /orders 302 Location /orders; naive: http://evil.example 400 | PROVEN |
| 10 | b13 | what you did not test: the rest of the redirect routes in the app and the encoded variants left for you; `javascript:` is introduced as the next subject, not carried as an untested item | 248.0 s: "THE GATE + FOUR SENTENCES" | s4.js:57 redirects to `/go?next=` with a caller-supplied `next`, and s5.js:22 builds `/login?next=`; neither is exercised in ep1. So "the rest of the redirect routes" is true | PROVEN for the route sentence |

## b13's third sentence, re-recorded 15 Dec 2026

Row 10 above described the delivered take. In the delivered audio sentence three names no
`javascript:` at all and sentence four introduces it as the next subject, so the claim column now
reads that way rather than counting the word as an untested item.

The delivered sentence is
`واللي ما اختبرتوش: باقي مسارات الـredirect في التطبيق، والشكل المتشفّر اللي سبتها لك.`

Three replacement texts have existed for it and only the third is grounded, so the history is here rather
than only in the takes' sidecars:

1. `واللي ما اختبرناهوش: باقي أشكال التشفير زي الـdouble encoding.` - 62 characters. Rendered and spliced
   into the row at 27.480 s. **Withdrawn 15 Dec 23:47**: double encoding is tested. The pinned lab against
   the fixed build returns 400 on `%252F%252Fevil.example`. Same defect as the sentence it replaced, in a
   narrower form.
2. `... أشكال التشفير التانية، زي الـdouble encoding` - 66 characters, the same claim worded for b9-p2.
   Rendered and spliced. Withdrawn for the same reason.
3. The twenty-payload table (15 Dec 23:48, run by the ep0-1 lane against the pinned lab): `%2F/` with one
   slash encoded, `/%2F`, mixed-case hex, partial double encoding, overlong UTF-8, triple encoding, an
   encoded scheme, NUL, backslash, tab and a port, twenty payloads in all. **Every one returns 400 on the
   fixed build.** So nothing in the encoding space is untested, and "partial and mixed encoding" would have
   been the same false claim in a fourth form. The lane declined to write it.

The table itself is `series/ep0-1/ep1-encoding-matrix-2347.md`, committed by that lane, and it should be
cited rather than summarised.

What it supports besides killing the encoding claim is a different kind of sentence. `//evil.example%00`,
`%C0%AFevil.example` and `%E0%80%AFevil.example` return **HTTP 500 on both the naive and the vuln build**,
and 400 on the fixed build. The lane's own reading is that this is a real behaviour shown nowhere in the
episode and that it is "an untested thing that is genuinely untested". So the second half of the replacement
sentence is defensible, with one distinction kept in view: it is untested as coverage, meaning this
walkthrough never tried it and nothing in the app handles it, and it is not untested as a question about
the app, because the table is the test. The stronger sentence available is the crash itself rather than the
gap, and that is main's call, not one to settle here.

The routes half stands on its own ground: s4.js:57 and s5.js:22 are not exercised anywhere in ep1, which is
checkable inside the episode rather than in the app.

Both rebuilt rows stay on hold until the new text exists as a take.

## The disagreements

D1. b8a against b13, inside the narration. b8a says the third case, "the same as the first but encoded", was run on the fixed build and returned 400. b13 says the encoded variants were left untested. Both sentences are in the delivered v24. The app settles which sentence is true: the encoded variant WAS tested and returns 400, so b8a is right and b13's "the encoded variants I left you" is false unless it means encodings other than %2F%2F, which the sentence does not say.

D2. b8a, picture against narration. The narration's three 400s are not on screen anywhere in the beat; the beat shows the naive patch's code and then the control request. The claim is true of the app and absent from the picture. That is the b8a-p5 re-shoot, which is authorised and not done.

## Counts

ep1: 10 claims examined. 7 PROVEN, 2 UNPROVEN (b2's line and b8a's three 400s, both true of the app and absent from the picture), 1 CONTRADICTED (b13's encoded-variants sentence against b8a's, with the app supporting b8a).

ep0 (from /downloads/ep0-claims-check.md, unchanged, 14 rows and 70 states): 24 claims. 15 PROVEN, 6 UNPROVEN, 3 CONTRADICTED. The three contradicted are all the limits sentence "we did not try the browser / javascript: was not tried / nothing was tried on a real browser parser", against /downloads/ep0-lim-browser-probe.json.

## What is not in this count

Claims with no outcome in them (questions, framing, instructions such as "change next to //evil.example, let it pass") are not counted as claims and are not in the denominators. b1, b3b and b9's closing sentence are of that kind.

## What `javascript:` does, measured

`javascript:alert(1)` returns `Location: javascript:alert(1)` on both vulnerable builds. The line does not
reject the scheme, it hands it back as a redirect target. Reported by main on 15 Dec 23:48 from the
ep0-1 lane's measurement of the pinned lab.

This belongs to b13's fourth sentence, which introduces JavaScript as the next subject, and not to the
untested-item sentence: an app that will emit `javascript:` in a Location header is a fact about the app,
not a gap in the walkthrough. It also answers the note that had been open about what `javascript:` does.
One limit kept with it: this is what the server sends. Whether a browser navigates on a `javascript:`
Location is a separate question and is not measured here, so the episode should not claim it does.
