# ep1's 34 rows, transcribed from the master

Built 15 Dec 2026, 23:40, from the delivered master rather than from the takes, because 32 of the 34 takes
are not in the estate (see `GAP-ep1-take-set.md`). This is a machine transcript. It is here to say what each
row says, not how it is spelled.

## Provenance

- master: `web-security-ep01.mp4`, 23,004,518 B, sha256 `06e86e52e2f5b74cdd00cbdd505cb0e99eb95a7c6bcbc119fee03d83bbb1af63`, 269.633 s, 30 fps
- segmentation: `spec-ep1-v24.json` from bounty-targets f52bd4d, cumulative `src[].share`, which sums to 269.630 s against the master's 269.633
- method: the row's window cut from the master's audio to 24,000 Hz mono pcm_s16le, then faster-whisper `small`, int8, language ar, beam 5, no VAD, no conditioning - the settings `series/ep0-1/tools/transcribe-rows.py` already uses
- 34 rows, 269.63 s of audio

## The rows

`read` is a judgement about whether the row can be used, not about the row's audio. **clean** reads as a sentence;
**suspect** has one or more corrupted tokens, named; **unreadable** cannot be reconstructed from the transcript at
all. 7 clean, 21 suspect, 6 unreadable. A suspect row is where a re-voiced beat would silently say something else.

| row | start | dur | read | text as transcribed |
|---|---|---|---|---|
| `ep1r-b1-p1` | 0.00 | 6.78 | suspect | فتسؤال العلقة كلها وهو لنك جوة تطبيق ممكن يطلع المستقدم بر الموقع |
| `ep1r-b1-p2` | 6.78 | 3.98 | suspect | والإجابة مش رأي صطر الوجهة فرد |
| `ep1r-b1-p3` | 10.76 | 5.94 | unreadable | لو طلع منه حاجة برا يبقى ايوه ازغر سؤال ورقة مواضح |
| `ep1r-b2-p1` | 16.70 | 7.98 | suspect | بص على الأساسيات اللنك 4 أجزاء البروتكول والدومين والمصار والاستعلام |
| `ep1r-b2-p2` | 24.68 | 8.94 | suspect | الارجن هو البروتكول والدومين والبورت وهو اللي بيقرر حاجة واحدة انت لسه جو الموقع ولا لا |
| `ep1r-b2-p3` | 33.62 | 4.98 | suspect | واللي هم هنا حاجة واحدة قيمة واحدة بتعد على قرئين |
| `ep1r-b2-p4` | 38.60 | 9.66 | suspect | في السرور بيأخدها نص وبيحطها في صطر الواجهة والبراوزر بيقر الصطر ده لنكي جديد نفس القيمة وقرأتين مختلفتين |
| `ep1r-b3-p1` | 48.26 | 3.06 | unreadable | الخطوة 5. الكنترول |
| `ep1r-b3-p2` | 51.32 | 6.62 | suspect | البراميطر بيسوي slash orders و الرض تلتميهو تنين على slash orders |
| `ep1r-b3-p3` | 57.94 | 2.90 | suspect | وعلى النسخةين اللي تنين |
| `ep1r-b3b` | 60.84 | 5.94 | suspect | نفس ركوزت الكنترول بس واقف slash slash evil dot example سيبو يعدي |
| `ep1r-b4-p1` | 66.78 | 3.58 | clean | نفس الريكوست بالهجوم على المكسورة |
| `ep1r-b4-p2` | 70.36 | 5.34 | suspect | والوقهة Evil.example من غير HTTPS خالص |
| `ep1r-b4-p3` | 75.70 | 3.70 | suspect | الموقع والفر صطر واحد |
| `ep1r-b5-p1` | 79.40 | 8.14 | unreadable | والتنين صح التشك اللي المطور بيكتبه بقار النص بيبدأ بسلاش يبقى مصر عندنا |
| `ep1r-b5-p2` | 87.54 | 9.54 | suspect | والبروزر بيعمل حاجة تانية بيفك الإيمة ويشوف slash slash يبقى دومين مش مصار والدومين ده مش موقعنا |
| `ep1r-b5-p3` | 97.08 | 7.26 | clean | من نفس القيمة وحكمين مختلفين وكل واحد مبني على قاعدة صحة وده مكان الثغرة |
| `ep1r-b6-def` | 104.34 | 6.46 | clean | ومتشفر يعني ايه؟ يعني الحرف مكتوب بشكل تاني والسيرفر بيفكوا قبل ما يقرى |
| `ep1r-b7-p1` | 110.80 | 10.10 | unreadable | الفحص فكر إن أي حاجة مش بتبدأ بحاجة زي Http.2.slash دي مصار عندنا Http.s.slash |
| `ep1r-b7-p2` | 120.90 | 3.38 | clean | بس بسلاش واحدة |
| `ep1r-b7-p3` | 124.28 | 3.58 | clean | من غير HTTPS خلص |
| `ep1r-b8a-p1` | 127.86 | 4.74 | suspect | وعلى المتصلحة 3 وكلهم 400 |
| `ep1r-b8a-p2` | 132.60 | 4.58 | clean | في الأول evil.example |
| `ep1r-b8a-p3` | 137.18 | 3.98 | suspect | وبصفو الصطر اللي بيقارن الأصل |
| `ep1r-b8a-p4` | 141.16 | 4.98 | clean | تاني www.evil.example.com |
| `ep1r-b8a-p5` | 146.14 | 5.82 | unreadable | يمكنك أن تخبرها بشكل جيد. تقوم بعملها بشكل جيد. |
| `ep1r-b8b-p1` | 151.96 | 4.10 | suspect | والحاجة للازم تشتغل نفس الريكوست الكنترول |
| `ep1r-b8b-p2` | 156.06 | 4.10 | suspect | الرادي تلتومية وتنين وعلى slash orders |
| `ep1r-b8b-p3` | 160.16 | 2.37 | suspect | الفيكس مكسر هاش |
| `ep1r-b9-p1` | 162.53 | 10.02 | suspect | وقفل باربع قمل مش تلخيص الصطر اللي في الثغرة الكنترول اللي أزبت ان العادي شغل اللي ما اختبرتوش و اللي بعده |
| `ep1r-b9-p2` | 172.55 | 6.06 | suspect | و اللي ما اختبرتوش الشكل المتشفر و نفس الأولى بس متشفرين |
| `ep1r-b9-p3` | 178.61 | 9.18 | unreadable | نجاح لو المتصلحة رجعت ربع مي علي يبقى بتفوق قبل متقارن جربوا وانتعرف الشرط |
| `b10` | 187.79 | 52.37 | suspect | وبنكتب التقرير هنا والشغل الشغال بالشكل اللي العميل بيستلموا تسع خانات بنقولهم وحنا بنملة العنوان Open redirect Go والEndpoint Get على Slash Go والمدخل البرامتر Next والحدود التشكي اللي كان المفروض يكون قبل الريداركت والControl Next Yousave Slash Orders الرد تلتمية وتنين وعلى Slash Orders والهجوم نفس الريكوست بسلاش سلاش evil.example والأثر باللغة صاحب المدجر أي لنك على موقعك يقدر يودي عميلك على صفحة الدخول مزائفة بتجب صفحتك وتأخذ الباسورد والفيكس safe next والحدود بأي مصرات الريض ايركت متفحصتش والتاريخ مكتوب فوق التقارير |
| `b13` | 240.16 | 29.47 | suspect | والجات أربع قمل الساطر الري داي راكت بياخد next من الكويري من غير أي تحقق والكونترول next you say we slash orders بيرجعت 3200 على slash orders في كل النسخ والما اختبرتوش بأي مصارات الري داي راكت في التطبيق والشكل المتشفر اللي سبتهالك واللي بعده الجافة سكريبت جهز |

### What each suspect and unreadable row got wrong

- `ep1r-b1-p1` - suspect - الحلقة as العلقة, المستخدم as المستقدم
- `ep1r-b1-p2` - suspect - the clause does not parse
- `ep1r-b1-p3` - unreadable
- `ep1r-b2-p1` - suspect - المسار as المصار
- `ep1r-b2-p2` - suspect - الأوريجن as الارجن
- `ep1r-b2-p3` - suspect - بتعدي على قارئين as بتعد على قرئين
- `ep1r-b2-p4` - suspect - السيرفر as السرور, سطر as صطر
- `ep1r-b3-p1` - unreadable - reads as a step number and a label, not a sentence
- `ep1r-b3-p2` - suspect - 302 as الرض تلتميهو تنين
- `ep1r-b3-p3` - suspect - النسختين as النسخةين
- `ep1r-b3b` - suspect - ريكوست as ركوزت
- `ep1r-b4-p2` - suspect - الوجهة as والوقهة
- `ep1r-b4-p3` - suspect - the episode's own line, والفرق سطر واحد, as والفر صطر واحد
- `ep1r-b5-p1` - unreadable
- `ep1r-b5-p2` - suspect - الإيميل and المصار corrupted
- `ep1r-b7-p1` - unreadable - the Latin shapes are not recoverable
- `ep1r-b8a-p1` - suspect - the count and the 400 are there, the sentence around them is not
- `ep1r-b8a-p3` - suspect - بيقارن الأصل garbled
- `ep1r-b8a-p5` - unreadable - comes back as modern standard Arabic that says nothing
- `ep1r-b8b-p1` - suspect - والحاجة اللي لازم garbled
- `ep1r-b8b-p2` - suspect - 302 garbled
- `ep1r-b8b-p3` - suspect - الفيكس garbled
- `ep1r-b9-p1` - suspect - أربع جمل as اربع قمل, أثبت as أزبت
- `ep1r-b9-p2` - suspect - reads, but see the note below: it repeats a claim the claims check attributes to b13
- `ep1r-b9-p3` - unreadable
- `b10` - suspect - 52 s, mostly readable, يساوي as Yousave and the Latin shapes corrupted
- `b13` - suspect - 302 as 3200, الجافاسكريبت as الجافة سكريبت; the delivered take's own row

## Two things to know before using this table

**The orthography is not stable.** The same audio comes back as `الـ redirect` from one pass and
`الريدايركت` from another, and `الـ JavaScript` from one and `الجافاسكريبت` from another. So a
transcript is evidence that a row says a word once or twice, and never evidence of how it is
spelled. Anyone checking a re-voiced beat against this table should compare words, not letters, or
they will correct a spelling and call it a finding.

### Rule: the pace is per-utterance, not per-voice

Same voice (Charon), same instruction string, four sentences of different length, measured on the files:

| characters | duration | rate | file |
|---|---|---|---|
| 252 | about 23.4 s (derived, file not on this box) | 10.79 ch/s | the ep0 limits render, 15 Dec 11:43 |
| 126 | 10.400 s | 12.12 ch/s | `speech-20261215-194717` |
| 66 | 4.440 s | 14.86 ch/s | `speech-20261215-214409` |
| 62 | 4.640 s | 13.36 ch/s | `speech-20261215-213831` |

A shorter sentence comes back faster, from about 10.8 ch/s at 250 characters to 13 to 15 ch/s under 70.
So a take's length can be budgeted from its character count for a sentence of similar length, and never
from the episode's average, which is 11 to 12 ch/s and would under-budget every short sentence.

**The ordering is not reliable at the short end.** 66 characters came back faster than 62, so between
two short sentences the length does not predict which is quicker, and the spread there is about 1.5 ch/s,
or a fifth of a second on a four-second sentence. Budget a short sentence to about ±10 per cent and do
not quote a rate to two decimal places as if it were a property of the voice.

## b10's garbled token, read rather than guessed

b10's not-tested clause transcribes as "الحدود باقي مصرات الريض ايركت متفحصتش". The question was whether
`مصرات` is ports or routes. Read against the two places the same voice uses the words unambiguously:

- `ep1r-b2-p2`: "الأوريجين هو البروتوكول، والدومين، وال بورت" - port is said as `بورت`, a loanword.
- `ep1r-b5-p1`: "بيقارن نص بيبدأ بسلاش يبقى مسار عندنا" - a path is said as `مسار`.

Transcribed again on its own, b10's clause reads "والحدود باقي مسارات الـ redirect ماتفحصتش والتاريخ مكتوب
فوق التقرير". So it is **routes**, not ports: the same voice says `بورت` for port and `مسارات` for routes,
and the whisper transcript dropped the س as it does everywhere else in this table.

## Rule: a claim about what was not tested is stored wherever the episode summarises itself

This is not a note about b13. It is a class of defect that the episode's shape guarantees, and it is the
finding from tonight that outlives the episode.

A sentence about what was *not* tested is not a fact about one row. It is a claim about the whole episode,
so it is written wherever the episode summarises itself, and an episode summarises itself more than once.
Here it is written in three places, in three different sentences:

- `ep1r-b9-p2`: "what you did not test: the encoded form, and the same as the first but encoded".
- `b10`: "and the limits: the rest of the redirect routes were not tested, and the date is written above
  the report".
- `b13`: "and what was not tested in any of the redirect routes in the app, and the encoded form I left
  you".

b13 was the row re-recorded first. Its sentence was replaced, and the replacement is itself on hold as of
23:47 (see below), so neither the old sentence nor the new one was ever sourced from a measurement. The
effect of that first fix was to make b9-p2 the only row still asserting the encoded form was untested: the fix, correctly aimed at the row it
was meant for, left the episode contradicting itself. The three rows had agreed with each other and all
three were wrong, so agreement between rows was worth nothing as evidence, and a row-by-row read cannot
find this class of defect at all because each row is internally consistent.

How to apply it: before changing any sentence that summarises, grep the whole episode for the claim rather
than the row you found it in, and read the set again after the fix, because the fix changes which row is
now the outlier.

The same claim appears a fourth time, as a question rather than a statement, and the question and its
answer straddle a row boundary. `ep1r-b9-p1` ends by asking what was not tested and what comes after it,
and `ep1r-b9-p2` opens by naming it. Checked in the audio rather than in the transcripts on 15 Dec 23:46,
with a window cut across the boundary from 171 to 179 s: "and the one after it? and what did you not test?
the encoded form. and the same as the first but encoded." So the two row transcripts carry the phrase
twice because the episode says it twice, question then answer, and an edit to the answer row alone has to
leave the question still answerable. The rebuilt b9-p2 does: the question asks what was not tested and the
new answer names the other encoding forms.

## The head of b9-p3 is not narration

`ep1r-b9-p3` opens at 178.61 s with a click, an electronic chime and a synthesised female voice saying
"success", and narration starts at 179.05 s. The row transcript records the synthesised word as the row's
first word, which makes it read as though the narrator said it; it is the demo's own success sound sitting
inside the delivered row. Anything that trims the head of b9-p3 deletes it, and deletes a word the
transcript has counted as spoken, so the first 0.45 s of the row is not spare.

The corollary, which cost more tonight than the original defect: a copy pass run after a fix is a
proofread, not a copy pass. A proofread confirms the sentence you changed. A copy pass asks what the
episode now says.

A second, unrelated instance of the same shape, reported by main at 23:45 and owned by the card lane: the
card's item 2 carries `يربجع` where it should be `بيرجع`, in the line about 302, and it has been on screen
in every render. It survived because every pass over this episode read transcripts instead of looking at
the picture. A transcript is evidence that a word is there; it is never evidence of how the word is
spelled or drawn.

## b9-p2, settled

`ep1r-b9-p2` says "what you did not test: the encoded form, and the same as the first but encoded".
The claims check attributes that contradicted claim to b13, and b8a says the encoded variant was tested
and returned 400. Checked on 15 Dec 23:42 rather than left as a question: two independent transcriber
passes agree on b9-p2 ("واللي ما اختبرتوش الشكل المتشفر ونفس الأولى بس متشفرين"), two agree on b8a's
first row ("وعلى المتصلحة 3 وكلهم 400"), and the claims check read b8a independently as "three of them,
all 400 - //evil.example, the inverted one, and the third the same as the first but encoded". The app
settles which is true: the fixed build returns 400 on %2F%2F. So the contradicted claim is in TWO rows,
b9-p2 and b13, the re-record fixed one of them, and the class of defect is that a claim survives a
row-level fix because nobody read the episode as a set. b8a's own 400s are still not on screen, which
stays the separate UNPROVEN-as-a-picture item.

The replacement for b9-p2 is `takes/ep1-b9p2-replacement.txt`:
`واللي ما اختبرناهوش: أشكال التشفير التانية، زي الـdouble encoding.` - 66 characters, the same claim as
b13's new sentence and worded differently, so the episode does not say one sentence twice sixty-eight
seconds apart. Both sentences are on hold as of 23:47; see below. b8a is untouched: it is right, and its missing pictures are a separate item.

## On hold: the sentence in both rebuilt rows, 15 Dec 23:47

The rows stand. The sentence does not.

Both rebuilt rows are measurements and stay committed as measurements: the takes, the splices, the
durations and the frame counts are real, and each sidecar records what the text said at the moment it was
measured. What does not stand is the claim inside the new text, and it must not be read as settled by
anyone who opens this file next.

The claim on hold, in both rows:

- `b13`, v3, 62 characters (`takes/ep1-b13-replacement-final.txt`): "what we did not test: the rest of the
  encoding forms, like double encoding."
- `ep1r-b9-p2` (`takes/ep1-b9p2-replacement.txt`): "what we did not test: the other encoding forms, like
  double encoding."

Double encoding is tested. The ep0-1 lane measured the pinned lab against the fixed build and
`%252F%252Fevil.example` returns 400. The claim is true of the three payloads the episode shows and false
of the app, which is the same shape as the claim it replaced: a summary of what was not tested,
contradicted by a status code, in the place where the episode summarises itself.

The sequence, because it is the lesson and not an aside: b8a's transcript contradicted the original claim,
so the sentence was reworded; the app contradicts the reworded sentence. Both were reasoned from what
seemed likely, and neither came from a measurement. The lane is now measuring the partial and mixed forms,
`%2F/` with one slash encoded, `/%2F`, mixed-case hex, `%252F%252F` with only the first slash
double-encoded, and an overlong UTF-8 slash if the lab takes it. If any of them returns 302 the episode has
a finding instead of a sentence. If all return 400 the untested claim is partial and mixed encoding, and
the wording comes from that table.

Settled at 23:49, on the coverage form rather than the crash. The sentence both rows will carry:

- `b13` sentence 3, 94 characters, `takes/ep1-b13-replacement-v4.txt`:
  "what we did not test: the rest of the redirect routes in the app, and malformed inputs on the broken
  builds."
- `ep1r-b9-p2`, 95 characters, `takes/ep1-b9p2-replacement-v2.txt`:
  "what we did not test yet: other routes for the redirect inside the app, and malformed input on the broken
  builds."

Both halves come from a measurement. The routes half: b10's own limits field, plus s4.js:57 and s5.js:22 not
being exercised anywhere in ep1. The malformed-input half: `//evil.example%00`, `%C0%AFevil.example` and
`%E0%80%AFevil.example` return 500 on the naive and vuln builds and 400 on the fixed one, in
`ep1-encoding-matrix-2347.md`, whose own note calls that "an untested thing that is genuinely untested".

The crash was available and was not taken, deliberately: "malformed inputs on the broken builds" names an
input class and where it was not tried, while "the app crashes" would be a claim about behaviour the episode
never shows. A sentence about coverage and a sentence about behaviour are different sentences, and only one
of them is backed by what the episode puts on screen.

Neither text was shortened to fit a frame count. At 94 and 95 characters both rows grow past their delivered
slots, and the ruling was that a card can be re-timed and a clip rebuilt against the real number, whereas a
sentence clipped to fit a slot is written for the frame rather than for the viewer.

## Both rows rebuilt, 16 Dec 00:00

Measured rather than predicted, since the predictions had a range and the render had one value.

| | take | trimmed | row before | row now | vs delivered | pace |
| `b13` sentence 3 | 7.000 s | 6.552 s | 27.480 s | 29.942 s | +0.97 s on the share | 13.43 ch/s |
| `ep1r-b9-p2` | 6.760 s | 6.346 s | 5.010 s | 7.466 s | +1.41 s | 14.05 ch/s |

The episode goes from 266.590 s to 271.508 s, +4.918 s. Both rows are cards, so the length is absorbed by
re-timing the cards rather than by trimming the sentences.

Voice: median F0 113.2 Hz and 124.4 Hz, inside the recorded Charon band of 112 to 137. The cosine figure is
quoted against a calibration rather than against the 0.989 recorded for v3, because that implementation was
not available tonight and could not be reproduced even between files known to be the same voice. Under one
fixed method the known-good files score 0.957 to 0.987 against each other and the new takes score 0.9647 and
0.9852 against the delivered take.

The b13 row transcribed end to end after the splice and reads as written, running straight on into the
JavaScript sentence. The b9-p1 to b9-p2 pair keeps 0.961 s of pause across the join against the delivered
0.89 s, so the answer still arrives after the question.

The b9-p2 words are confirmed as well, but not by transcribing the row. Five attempts at the whole take
returned only the English recogniser, which heard the single word "Redirect", and the concatenated pair file
came back empty twice. The take was then split at its own two internal pauses into pieces of 1.230, 2.230 and
2.150 s, and each piece transcribed alone came back in Arabic on the first attempt, joining to the text file
word for word: "what we did not test yet: other routes for the redirect inside the app, and malformed input on
the broken builds". The only differences were orthographic, ثانية for تانية and the loanword spelled in Arabic
letters rather than as the Latin token the text file carries.

That is a method worth keeping: when a whole take transcribes as the wrong language, split it at its own
pauses rather than re-rendering it. A re-render tests the pipeline and leaves the file in the estate still
unconfirmed; the split tests the file that is actually there.

## Rule: a sentence about what was not tested comes from a status code

The harder rule, which this one sentence needed twice: a claim about what was not tested cannot be reasoned
to. It is a report of a measurement, so it is written from a status code or it is not written at all. Two
consecutive attempts at this sentence were each contradicted, the first by b8a and the second by the app
itself, and both were fluent, plausible and in the right register. Fluency is not evidence, and a sentence
that fits the episode's voice is exactly the kind that gets waved through.
