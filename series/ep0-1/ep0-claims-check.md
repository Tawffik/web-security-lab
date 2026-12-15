# ep0 narration-claims check

Method: every narration line of ep0v46 (14 rows) was read and every clause that names an outcome (a status, a redirect, a value, a permission, a count) was extracted. Each claim was then located in the master: the row's declared states give the frame range, and one frame per state was decoded from `/downloads/web-security-ep0v46.mp4` and read with the gate's own OCR module (ara+eng, psm 3, psm 6 fallback). 70 states, 70 frames, text in `ep0-claims-frames.tsv`. Where a claim is a measurement rather than a picture, the measurement file is named.

Verdicts: PROVEN = a frame inside the stated range shows the claim, or the claim is a measurement and the measurement file holds it. UNPROVEN = no frame in the range shows it and no measurement file holds it. CONTRADICTED = our own evidence shows the opposite.

Counts: 24 claims. 15 PROVEN, 6 UNPROVEN, 3 CONTRADICTED.

## CONTRADICTED (3)

All three sit in ep0-r-limits, the sentence "التانية والتالتة مش برة الموقع في الرد، ومجربناش المتصفح. واللي المتصفح بيعمله بـjavascript: لسه مش متجرب. ومفيش حاجة اتجربت على parser متصفح حقيقي." The picture range is 162.033-191.966 s, frames 4861-5759.

| # | narration claim | evidence against it |
|---|---|---|
| X1 | "ومجربناش المتصفح" (we did not try the browser) | `/downloads/ep0-lim-browser-probe.json`: five Chrome chains on localhost:3100. `//evil.example` → 302, Location `//evil.example`, browser lands on `http://evil.example/`; `/\evil.example` → `http://evil.example/`; `https:evil.example` → `https://evil.example/`; control `https://evil.example` (absolute) → lab blocks it, stays on localhost. |
| X2 | "واللي المتصفح بيعمله بـjavascript: لسه مش متجرب" | same file, the javascript chain: `javascript:alert(1)` produces no navigation request and the tab stays `about:blank`. It was tried, and it was recorded. |
| X3 | "ومفيش حاجة اتجربت على parser متصفح حقيقي" | the same probe is a real Chrome parsing and resolving the payloads. The deck also states this claim on a card, limits1c item 03 "مفيش تجربة على parser متصفح حقيقي", so the deck carries it twice: once in the voice, once in writing. |

The honest repairs are two, and which one is the parent's call: either the episode shows the browser (the b8a-p5 re-shoot, now scheduled for ep1) or the words and the card are scoped to what the episode shows ("the episode does not show the browser"), because "we did not try" is false against our own file.

## UNPROVEN (6)

| # | row | claim | range | what the frames show instead |
|---|---|---|---|---|
| U1 | ep0-r2 | "الفرق كله في سطر واحد في الكود" | 8.500-28.033 s, frames 255-841 | the panel and the build listing; no diff, and no frame compares the two lines |
| U2 | ep0-r5 | "الكنترول بيعدي الأول ... شغال في النسختين" | 94.300-113.633 s, frames 2829-3409 | only `x-lab-build:vuln` runs; no frame shows the control on the fixed build |
| U3 | ep0-r5 | "نفس الريكوست بالهجوم، على النسخة المكسورة، وبعدها على المتصلحة" | same | the attack is shown on vuln only (r5-b, frames 3408-3529, Location `//evil.example`); no fixed run with the attack |
| U4 | ep0-r4-b | "افتراض واحد في كل فصل، وكل فصل يقفل بجملة درس" | 71.467-91.967 s, frames 2144-2759 | the habits and the code cards; nothing states the chapter structure |
| U5 | ep0-r6-b | "السؤال المكتوب، واختيار الـsmell، والقراءة التانية للكود، وخطوة الـconfirm، والحدود" | 136.667-144.934 s, frames 4100-4348 | the code card only; the five-part list is not on screen |
| U6 | ep0-r8 | "فيها ثغرة واحدة، وسطر واحد في الكود مسؤول عنها" | 191.967-208.634 s, frames 5759-6259 | the limits table then the gate card; ep1 has no master, so nothing can show ep1's contents yet |

## PROVEN (15)

| # | row | claim | range | what shows it |
|---|---|---|---|---|
| P1 | ep0-r1 | the browser sends one request and the server reads another | 3.127-8.500 s, frames 94-255 | proxy log: `intercept .../go?next=/orders`, `held @.7s`, `change next = http://evil.example/phish`, `forward ... next=http://evil.example/phish` |
| P2 | ep0-r2 | fourteen stations | 28.033-34.900 s, frames 841-1047 | `for s in {1..14}; do curl -s localhost:3000/lab/build/s$s`, then the per-station listing |
| P3 | ep0-r2 | each station has two builds, some a third | 15.833-28.033 s, frames 475-841 | panel: `Build Switch  vuln / naive / fixed` |
| P4 | ep0-r4 | eight talks | 58.866-71.466 s, frames 1766-2144 | card "تمان محاضرات", rows 01-08 |
| P5 | ep0-r4 | 2022 to 2025 | same | the card's year column: 2022, 2023, 2024, 2025 |
| P6 | ep0-r4 | ten habits | 89.252-94.300 s, frames 2678-2829 | card "10 HABITS FROM 8 TALKS" / "عادات عشر" |
| P7 | ep0-r6 | not a new primitive | 119.633-121.633 s, frames 3589-3649 | card "WHAT THIS SERIES CANNOT DO 1", item: primitive |
| P8 | ep0-r6 | not years on one codebase | 123.633-130.233 s, frames 3709-3907 | card "2", item: codebase واحد |
| P9 | ep0-r6 | not vendor negotiation without real disclosure | 130.233-133.900 s, frames 3907-4017 | card "3", item: تفاوض vendor من غير إفصاح حقيقي |
| P10 | ep0-r7 | every episode closes with four sentences, not a summary | 153.999-162.033 s, frames 4620-4861 | card "THE GATE · FOUR SENTENCES", four numbered items |
| P11 | ep0-r-limits | four payloads, all passed on the naive build | 166.243-191.966 s, frames 4987-5759 | list card item 02, then the table's result column 302 on all four; and the lab measured 302 on all four |
| P12 | ep0-r-limits | only one Location is off-site in the response | 172.133-191.966 s, frames 5164-5759 | table: 01 `302 → //evil.example` "برة الموقع"; 02 and 03 "مش برة الموقع" |
| P13 | ep0-r-limits | all of it on localhost | 162.033-191.966 s, frames 4861-5759 | list card item 04, and every URL in every frame is localhost:3000 |
| P14 | ep0-r5 | the control passes on the broken build | 101.701-106.501 s, frames 3051-3195 | `curl -H 'x-lab-build:vuln' ... next=/orders` → `302 Found`, `Location: /orders` |
| P15 | ep0-r6 | the series plants habits that make the work a product, not a certificate | 133.900-136.666 s, frames 4017-4100 | card "عادات تخلي الشغل ده منتج مش شهادة" |

## How to mark one deliberate

Give each UNPROVEN row three fields: `status: unproven`, `deliberate: true|false`, `reason`. The sheet then prints `UNPROVEN 6 (2 deliberate, 4 open)` and names the deliberate ones in one line. Without that, every UNPROVEN looks like a failure and the first person who wants the sheet green will quietly delete the claim instead. My candidates for deliberate, if the parent agrees: U4 and U5 (series structure and the chapter recipe, which ep0's pictures were never meant to carry) and U6 (ep1's contents, which cannot be shown before ep1 exists). U1, U2 and U3 are not deliberate: those are three places where the voice says the episode shows something and the episode does not.

## A separate finding, not a claim verdict

ep0-r8's declared states begin at 199.967 s while its row begins at 191.967 s: eight seconds of the row carry no declared state, and the picture in that span still shows the limits table (a whole-frame change at 198.90 s, then the gate card at about 206.8 s). The gate's rowsum passes it because the state durations sum to the file's length; nothing measures whether a row's states cover the row. I am not calling the plan wrong or the picture wrong — the two disagree and the sheet has no check that would say so.
