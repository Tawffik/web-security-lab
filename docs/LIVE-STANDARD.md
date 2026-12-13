# The live standard

What an episode has to be, what a captured take is, how long it may hold, how
each surface is framed, and what share has to be real. Written to be checked,
not admired.

The rule underneath all of it: **if the app does something on screen, the
episode shows the app doing it. A still of a number is not the number.**

**This is a document about what has actually gone wrong, not a set of ideals.**
Every rule in it came from a frame that failed: a take that recorded the wrong
build, a hold that was stretched, a line number that moved under a voice, a font
that drew 80 columns wider than the panel, a tool with two copies. Nothing here
was written because it sounded right.

That is why it is worth reading, and why it will keep growing. The next failure
adds a line. **A rule nobody has been bitten by does not belong in it.**

---

## 1. The viewer test

**Watch the episode once. Then open the lab and try to do what it showed, from
nothing but what the episode put on screen. If you cannot, the episode is not
finished.**

This test sits above every check in this document, and the reason is the gate's
own history. A gate was built that measures whether the frames are real. It did
that job: it found real defects in frames. It also passed five episodes that were
zero per cent live, and it passed a 2:18 episode that covered three findings. It
could not see that a three minute tour teaches nothing, because it was never
asked to. **A gate can only check what it was built to check.**

So the gate answers "are these frames real". This test answers "does this
episode teach". Both have to pass, and when they disagree, this one wins.

It also settles the question of what this series is competing with. A video of
someone exploiting a lab competes with a thousand videos. A video after which
the viewer can do it themselves, on a lab they have, on their own machine, does
not. The lab and the drill are the product; the episode is the instruction for
using them. An episode that cannot be followed by doing is competing on the wrong
field.

---

## 2. The canvas

**Master: 1920 x 1080, 30 fps.** The series is a long form channel and ten
episodes already exist in this shape.

The lever is not the canvas, it is how much of the frame the type occupies, and a
16:9 frame has 1920 pixels of width to spend. A 9:16 master draws the same pixel
1.6 times larger on a phone held upright, and that is real. But the frame it buys
is narrow, so a grid that fits real code uses a small part of it, and a vertical
video on a desktop renders as a strip. The audience is a developer at a wide
screen, which is the one place vertical is worst.

Every figure below is the same arithmetic, and every input to it is measured: the
advance is 19.88 px at the series size (section 3), and the phone is 1080 px wide.

| master | 80 columns shown full width on a 1080 phone | on a 1920 desktop at native size |
|---|---|---|
| 1920 x 1080 | 19.88 x 0.5625 = **11.2 px apparent** | **19.88 px**, drawn 1:1 |
| 1080 x 1920 | **11.2 px apparent**, because the master is already 1080 wide, so 80 columns only fit by drawing them at an 11.2 px advance | 11.2 px apparent, or upscaled and soft |

The aspect ratio does not change the apparent type size on a phone: at a fixed
column count across the width, both orientations give 11.2 px. What the ratio
changes is how much of the screen the frame fills. Portrait fills more of a phone
and less of a desktop, and a portrait master buys its extra phone size only by
drawing fewer columns, which is the grid this series will not bend.

**Judgement:** that the desktop audience decides it, and that series continuity
decides it twice, because a series cannot change shape halfway.

A take is a byte stream and a frame plan, not a video file, so the same recording
re-renders at either layout. A vertical cut for shorts is a second pass, not a
second shoot.

---

## 3. The grid

**Grid 80x20, row step 40 px, panel box 150 to 1030, 1920x1080, 30 fps. One grid
for the whole series. Rows start at 218; the twentieth row ends at 1018. At the
old step of 44 and box 940, twenty rows ended at 1098, so any screen past sixteen
rows drew outside the border, which is what the ep 8 take did and what the
overflow guard now measures.**

**The cell is measured, not derived: a 33 px glyph box with a 7 px gap, on a
40 px row step.** A glyph size and a line height ratio are two numbers that only
multiply correctly if the renderer agrees with both, and it did not: the document
said 40 px at 1.30, which is 52, and the renderer drew 44. The disagreement was a
constant, and every lane that trusted the document drew past the border. State the
step and the box, and state them as they were measured.

**The type, in one place, all of it measured:** DejaVu Sans Mono at font size
33 px, advance 19.88 px, inked glyph box 33 px, row step 40 px, gap 7 px. Eighty
columns at 19.88 px is 1590 px of the 1608 the panel box gives them, which is the
83 per cent this document claims, and it is measured rather than derived.

The font is named because the numbers above belong to it. DejaVu Sans Mono
advances at 0.6023 em: at 33 px that is 19.88 px and eighty columns fill the box.
Ubuntu Mono advances at exactly 0.5 em, so at 33 px eighty columns would be
1320 px and leave 288 px of the box empty, and Ubuntu at the size that fills the
box needs a 47 px line height, which does not fit the 40 px row step. A font size
is not an inked box, and a fill percentage is not a property of the grid: both
come from the face and the size actually used.

**A take passes only if the fullest screen it actually draws sits inside the panel
box, measured on the take and not on a representative frame.** The ep 8 spill
survived three reviews because every frame anyone looked at was a short screen.

Why a series-wide grid rather than a per-episode one: type size that changes
between episodes is worse than either extreme. A viewer learns how much effort a
frame costs and then it changes. So the grid is a property of the series, not of
the episode.

The two numbers that were rejected, and why:

- **54 columns** was too few for real code. A line that wraps is a line the
  viewer cannot copy, and copying it is the whole promise of the format.
- **104 columns at 30 px** was too wide to read on a phone, and it existed only
  because one line of the lab was 98 characters.

**Where a real line exceeds 80 columns, the lab's code gets reformatted.** A 98
character line is bad style in the file, not only in the video, so the fix belongs
in the code. The grid does not bend for it.

**The one declared exception, and the rule that governs it.** The exception is the
**row step**, not the glyph. A tool that needs all twenty rows and still has to show
its own chrome may reduce the row step, and the glyph follows from the column width
at that step. The mitmproxy beat is the case that forced this: it draws twenty rows
of interface, so its step is 34 px rather than 40, and at 80 columns a 34 px step
gives a 25 px glyph. That glyph is below the series size, and it is exactly why the
beat declares its grid on the frame.

The distinction matters because a 34 px glyph cannot be drawn at 80 columns at all.
The column width allows a 33 px glyph, so a 34 px glyph on a 34 px step overlaps the
row above it: the lane built it to see, and measured the highlight of one line
running five pixels into the text of the next. That is not a tight grid, it is a
broken one.

Three conditions hold, and they are what keeps this an exception rather than a
licence:

- the **column count never changes**, so the code and the commands are the same
  width as everywhere else in the series;
- the beat **declares its grid** in the tag, so the exception is visible on the
  frame and in the reference table, not silent;
- the **row step** stays inside the band 34 to 40 px, which is the range that reads
  on a phone at 1x. The band is a band on the step, not on the glyph.

If a tool cannot draw inside a 34 px step at 80 columns, it does not get a bigger
frame. It gets a different framing: a crop of its output, or the app's own window.

**The font is set explicitly in the render config, and the frame is measured.**
A take rendered in the wrong font draws 80 columns about 15 per cent wider than
the panel: the glyph advance stops being 20 px at 40 px, every row runs past the
edge of the box it is drawn in, and nothing looks broken enough to notice. The
check is not a look, it is a measurement: find the widest row of ink in the frame
and confirm it ends at the panel edge, not past it.

This is the same class of failure as a 1728 by 0.6 assumption: a number nobody
measured, doing quiet damage to every frame it touches. The series face, DejaVu
Sans Mono, advances at 0.6023 em: 19.88 px at 33 px, where eighty columns fit the
box, and 24.08 px at 40 px, where eighty columns are 1926 px and run past it.
Ubuntu Mono at 40 px is 20.00 px and looks like a match for a 1600 px box, which
is exactly how the wrong face survived in the document for a night.

**The exception list is closed.** The proxy beat is on it. A second beat that
needs its own grid is a conversation, not a precedent: it does not inherit this
one, and the answer may be that it gets a different framing instead.

Evidence: the advance is measured on the font file, DejaVu Sans Mono at 33 px is
19.88 px, and eighty columns is 1590 px against the 1608 px the panel box gives
them. **Judgement:** that 83 per cent is the right fill.

---

## 4. Length

**A station is four to six minutes. A station with three findings is two
episodes.**

The rule is the same for every episode, station or foundation. There is no
format with a ten minute ceiling, and there is no long station episode: a cut
that comes out at nine minutes is two episodes, not one long one. A foundation
episode earns its length by the number of things a viewer has to be able to do
afterwards, exactly like a station.

There is no target to hit and no ceiling to fill. **Length follows the number of
things a viewer has to be able to do afterwards, and nothing else.** A 2:18
episode covering three findings is a trailer for a lab, not a lesson, and it is
the failure the viewer named first: far too fast to follow.

What a finding costs on screen, at the pace in section 12:

| beat | what it is for |
|---|---|
| the request, intercepted | see the traffic, and that it is yours to change |
| one change, replayed | see the parameter become the attack |
| the response that changed | the finding, on screen |
| the patch that fails | why the obvious fix does not hold |
| the diff that holds | what the code should say |
| the drill line | what to do in the lab, in one sentence |

One finding is about four minutes of voice with the captures under it. Three
findings do not fit in one episode at this pace, and cutting the depth to make
them fit is how the last version got to 2:18 and taught nothing.

---

## 5. Depth

**Every attack shows why the code allowed it: the three lines around it and how
they compose, not one line. Every fix shows the diff, not a status code.**

A status code is not an explanation. `200` versus `400` tells the viewer that
something changed; it does not tell them what they would have to change in their
own code. So:

- The vulnerable lines are on screen, with enough around them to see the
  composition: where the value enters, what is done to it, and what it is pasted
  into. Three lines is the unit, because one line is a fragment and a whole
  function is unreadable at 40 px.
- The fixed version is shown as a diff, on screen, in the same take or the next
  one. Not described.
- The failing patch gets the same treatment, because "the fix that looks right"
  is the most useful thing in the series and it is only useful if the viewer can
  see exactly why it fails.

**The drill must be doable from what the episode showed.** If the viewer has to
invent a request, guess a port, or find a file the episode never named, the
episode is incomplete. Name the request, name the file, name the URL, and leave
the doing to them.

### How a code beat is shown

**A code beat shows a line by search string, never by number, wraps at word
boundaries, and knows its row budget before it draws.**

This is a rule about where the number comes from, and it exists because line
numbers move. Reformatting `s7.js` to 80 columns moved 122 of its 141 line
numbers in one afternoon, and two lanes were shooting against those numbers at
the time. Any episode that quotes a number from a plan breaks the moment someone
tidies a file.

So the beat runs a search, and the number on screen is the number the file has at
that moment:

```
tools/show.sh 'LIKE ?'          ->  src/features/s7.js:61, context 59 to 63
```

**`tools/show.sh` means that path in the repository that holds the lab, which is
not necessarily the repository you are reading this in.** The document and the tool
move separately, so a reader looking for the file should look where the code is.

The match is highlighted, so the anchor is the highlight rather than the count.
Three properties follow, and each of them was a defect found in a frame first:

- **the wrap breaks at a word boundary**, never mid word, keeping the line's own
  indent on the continuation row. A half word reads as a typo and the viewer
  stops reading the code;
- **a token longer than the column** is cut at the column and the next row is
  marked continued, so a continuation is never mistaken for a line of its own;
- **the block counts its rows before it draws**, and narrows the context until
  it fits. If it still cannot fit it refuses. A block that draws first can put
  its most important line half off the bottom of the frame, and the viewer
  cannot tell that from a mistake.

**The usable width is the column count minus the gutter, and the gutter is as
wide as the largest line number in the block plus two.** A 77 character line
inside an 80 column window with a four column gutter folds, because the gutter is
drawn on the same row. So the question a lane asks is never "is this line under
80", it is "is this line under 80 minus whatever the gutter takes", and the
gutter cannot be a constant either, because it grows with the number. The width
is computed from the block, every time.

**A claim about a line's width is a measurement, not an impression.** `wc -L`
reports the longest line in a file and it is one command. A line described as
"exactly at the column limit" had nine columns of headroom, because nobody ran
it. That is the same shape as a 1728 by 0.6 assumption: a number nobody measured,
stated with confidence, and wrong.

**Context rows are chosen to contain the thing being compared, not fixed at two.**
Two is the default. A window that shows a sink needs enough context above it to
include the fix, or the frame asserts a difference it does not show. So the
shape is: two rows by default, as many as the comparison needs, and the
comparison decides.

### The tool refuses an ambiguous match

**A display tool must refuse an ambiguous match. If the pattern names more than one
site in the file, the tool exits non-zero and prints the lines it found, and the
operator chooses a unique pattern.**

A tool that takes the first match silently shows one beat's material inside
another beat's frame. In a series built on reveal order that is a content defect,
not a cosmetic one: the answer appears in the question's beat, or the line the
shot exists to show falls out of the window entirely.

This is a rule about the tool refusing, not about the operator being careful.
Three shots in ep1 were wrong for this one reason, and every one of them was caught
by a person looking at a frame: the pattern `next || '/` matched the same redirect
call inside the naive branch, so that branch's material appeared in the beat meant
to come before it; the pattern `mode ===` matched both branches, so the fixed
branch and the next beat's answer appeared in the failing-branch frame; and the
pattern `safeNext` matched three sites, so the tool narrowed its own context to fit
and cut out the guard chain the shot existed to show. None of the three would have
reached a frame if the tool had refused.

It sits next to the row budget because it is the same class of rule: the tool's job
is to make a wrong shot impossible, not to make a right one convenient. A budget
that clips and a match that guesses are the same mistake in different places.

**The search string is on screen as the command**, so a viewer can reproduce the
shot rather than trust it. That is what makes the take evidence instead of
illustration: the command, the file, the number and the highlighted line are all
visible in one frame, and running the command gets the same frame.

### The voice never says a number

**A number is shown, never spoken, because the picture can be re-shot in a minute
and the voice cannot.**

The voice names the thing: the function, the string, the line that builds the
query, the array that lists the paths. The frame carries the number in the
gutter, where a reformat can move it without touching the audio. A spoken number
is a claim about a file that will change, so every reformat becomes a re-voicing,
and re-voicing is the one step in this pipeline that cannot be done cheaply.

Two rules, one failure: the take reads the number from the file, and the voice
never claims one. Together they mean a reformat costs a re-shoot of the code
beats and nothing else.

---

## 6. The proxy

**Every episode shows interception.** Burp running under Xvfb, or mitmproxy in a
terminal if Burp will not capture cleanly.

The beat is fixed and small: **intercept a request, change one thing, replay it,
watch the response change.** One thing. Not a scan, not a payload list, not a
tutorial in the tool.

Why it is not optional: a web security course that never shows a proxy is not
teaching the craft, it is narrating a result. The proxy is how the work is
actually done, and it is the first thing a viewer will open after the episode.
An episode that shows the finding without the instrument teaches a fact; one
that shows the instrument teaches the job.

The take is a terminal or browser capture like any other, so it follows the same
rules: real session, real bytes, the change visible, the response visible, held
long enough to read.

### What was actually captured on s7

Burp is not installed on this machine and no jar is present, so the beat was
shot with **mitmproxy 11.0.2 in a pty**, replayed through the terminal emulator
like every other terminal take. The sequence, in order, all of it real:

1. the request stops in flight: `GET /api/products/search?q=lamp` shown in red
   with the intercept filter `~u /api/products` in the status bar;
2. the request is held and the query table is opened (`e`, then `6` for the
   query part);
3. the value is replaced with `' OR 1=1 --` and the edit is visible as it is
   typed;
4. the request is resumed and the app answers `200`, `412b`, three rows.

Three rules came out of shooting it, and they are now part of the standard:

- **The proxy beat is the one declared glyph-size exception.** The series grid is
  80 by 20 (section 3), and mitmproxy needs all twenty rows, so the row count is
  no longer the exception it was when the grid was 17. What still differs is the
  glyph size: the beat was shot at 34 px so its twenty rows and both of its
  footer lines fit the panel box. Columns stay 80, the beat declares its grid on
  the frame, and the exception list is closed.
- **The wire edit is typed at speaking pace.** Typed at the recorder's default
  26 characters a second the payload is on screen for a fifth of a second and
  cannot be read. The edit was re-shot at 9.5 characters a second, the same pace
  as the voice, and held 2.6 s on the finished value.
- **End the beat on the intercepted request, not on the status line.** In a
  20-row terminal mitmproxy does not clear the rows it drew for the flow detail
  pane when it returns to the flow list, so the list-with-status frame carries
  the previous frame's body text over the footer. That frame is unusable. The
  beat ends on the held, edited request, and the response is shown in the app's
  own window in the next take, where the rows and the build are legible.

**Measured on this beat:** 40 s of recording for 10.6 s of cut, after nine
abandoned attempts at the key sequence. The attempts are the cost of a TUI beat,
not of the technique: the recipe above is now a config, and a re-shoot is one
recording.

**Judgement:** that one interception per finding is the right dose. More turns
the episode into a tool tutorial; none turns it into a description.

---

## 7. What counts as a live take

A **live take** is a continuous recording of a real process, produced by running
it, not by describing it.

Counts:

- A terminal session recorded in a pty, with the real commands typed and the real
  output arriving, replayed through a terminal emulator.
- A real browser window on a real display, with its real address bar, loading the
  real app over HTTP.
- A proxy's own interface, with a real request passing through it and a real
  change applied to it.
- A real build failing and a real build holding, each in its own take.
- A build switch shown happening on the app's own panel, followed by the
  behaviour changing.

Does not count, whatever it looks like:

- Text typed into a drawn terminal box.
- A screenshot of a result, held, with a voice over it.
- A screen recording of a page whose content was written for the camera rather
  than served by the app.
- A scan's output pasted into a graphic.
- Any frame where the number on screen cannot be reproduced by running the
  command shown (section 11).

The test is mechanical: **can a viewer pause on this frame, run the command or
open the URL visible in it, and get this result?** If no, it is a card.

---

## 8. Holds and cuts

A hold is the time a frame stays still. It is the cheapest thing to get wrong,
because a hold that is too long reads as a card even when the frame is real.

**No still frame holds longer than 3.5 seconds.** If a frame needs longer than
that to be read, the beat is wrong, not the hold. Cut to a closer take: re-render
the same recording at a narrower column window, or crop to the field that
matters, and hold that instead.

Where 3.5 s comes from, shown rather than asserted:

- A 60 character line of code is about 9 words. Prose runs 200 to 250 words a
  minute, so 2.2 to 2.7 s at prose speed.
- Code is read slower than prose. At 1.5 times prose time the same line takes
  3.3 to 4.0 s.
- So a hold long enough to read one code line twice is about 7 s, and a hold long
  enough to read it once is about 3.5 s.

**Judgement:** that a viewer reads once and re-watches rather than reading twice
in place. That is why the cap sits at one read, not two.

| what appeared | hold | why |
|---|---|---|
| one result line (a token, an error, a single row) | 2.5 s | one short line, read once |
| a result block with one field to find | 3.0 to 3.5 s | find and read the field |
| the three lines around the bug | 3.5 s, then a closer take | it is code, and code is read twice |
| a request being typed, a page loading | no hold | it is moving |
| a wrapped evidence line | 3.5 s, then cut closer | two visual lines is already at the cap |

### Transitions: hard cuts only

No dissolves, no fades to black, no dip to colour. **A beat that needs air holds
its own last frame** instead of dissolving through black.

Measured on a rebuilt episode: six fade-to-black transitions at four to four and
a half seconds each, twenty four and a half seconds, thirteen per cent of a three
minute cut. It read as presentation, and the format's whole claim is that it is
one continuous session. A dissolve says a cut has happened and invites the viewer
to stop paying attention; a hard cut between two real screens says the work
continued.

---

## 9. Terminal takes

Framed as a terminal panel on the master canvas, with the station label on the
right and the build tag on the left.

**The series has one source-frame renderer, it is `panel.py`, and a lane that
finds it insufficient changes it rather than building beside it.** The geometry
below is a consequence of that sentence, not a substitute for it: three renderers
existed at once because the document described the geometry and never named the
file that draws it, so every lane was free to draw its own.

- **80 columns, 20 rows, a 33 px glyph box with a 7 px gap on a 40 px row step**,
  DejaVu Sans Mono at font size 33 px. The face and the size are part of the grid
  decision, not a preference: the advance belongs to the face, and eighty columns
  only fill the box at this face and this size. The cell is measured, never derived
  from a glyph size and a line height ratio: section 3 says why.
- The prompt is short (`lab $ `), the panel title names the shell and the host,
  and there is no colour except the cursor, the build tag, and whatever the tools
  themselves colour.
- **The panel box is fixed at 150 to 1030 in every frame, without exception, and a
  short screen draws inside it rather than shrinking it.** A fixed box means every
  terminal frame in every episode has the same edges, so a cut reads as a change
  of content rather than a change of window. A content-fitting box makes the frame
  edge itself a moving element, which means every lane has to agree on the fit
  rule, and agreeing on nothing is what the rest of this document is a record of.
  An empty area below a short screen is also just what a terminal looks like.
- **A screen drawing fewer than ten rows is a transition, not a state, and may not
  be held longer than two seconds.** The slide the old rule was guarding against
  is real, but it is a property of holding a short screen, not of the box. Hold the
  long screen, cut the short one.

Pacing:

- Type at 26 to 30 characters per second. Slower reads as a demonstration of
  typing; faster cannot be followed.
- One command per beat, on one line where it fits. At 80 columns most commands do
  fit, which is part of why the grid is 80.
- Put the thing that changes on its own line, and change only that line between
  takes. The reference sets `B=vuln`, then `B=naive`, then `B=fixed`, and re-runs
  the same curl. The viewer sees one word change and the result change with it.
- Clear the panel between beats (`ctrl-l`) rather than letting the previous
  result scroll off. A scrolled-away result is a claim without its evidence.
- End a command with `; echo` so the prompt returns on its own line.
- When the app's own response is taller than the panel, pipe it through a real
  tool so the evidence fits the frame: `| jq -c .` turns a twenty line body into
  four. Say what you piped through, and never hand-write the result.

**The build must be visible in the take.** In a terminal take it is the header in
the command (`-H "x-lab-build: $B"`), which is also the lesson.

---

## 10. Browser takes

A real browser window, on a real display, with its real chrome. The address bar
is not decoration: in a browser take it is the only thing that says what the app
was asked for.

- **One port: 3000.** Every browser frame in the series reads three thousand,
  because that is what a viewer replaying it will have.
- **The window is 1920 x 990, below a 90 px header band**, device scale 1, page
  zoom 150 per cent, so body text lands at 24 px in the master and the address
  bar stays legible.
- The URL is typed into the omnibox with real keystrokes, so the viewer watches
  the parameter appear. Do not navigate by script and let the address bar jump:
  the jump hides the edit, and the edit is the beat.
- Dismiss Chrome's own furniture before the take (the unsupported flag bar, the
  sign-in bubble, the zoom bubble). It is not part of the app.

### The build switch is material, not dead time

A browser cannot send a per request header, so the build is chosen on the app's
own panel at `/lab`, and the panel is on screen when it happens.

A viewer who watches the panel change the build and then watches the same request
behave differently has been taught something real about how the app decides.
Shoot it:

1. Open `/lab`, hold long enough to read the station's row (3.5 s).
2. Activate the build button. Real activation: focus the button and press Enter,
   or click it. Not a scripted form post.
3. Let the panel come back showing the new build, and hold it (2.5 s).
4. Then the request.

**Judgement:** that a panel visit is worth 6 seconds of a station episode. It is
the only place in the episode where the viewer sees the mechanism rather than its
effect.

---

## 11. Live share, and what has to reproduce

### Live share

**A station episode is at least 70 per cent live.** Live means the pixels came
from a capture: a pty session replayed through a terminal emulator, a real
browser window, or a proxy's own interface. The rest may be graphics, but
graphics carry framing and never carry evidence.

**The hook is the one exception: it may sit at one third live**, on two
conditions, both of which are checked:

1. **One real proof pair.** A control and its attack, against two builds, both
   shown. Not a description of the pair.
2. **One real surface.** The application itself on screen, running. Not a picture
   of it, not a mock of its output.

The reasoning, because a number without one gets argued away: the hook's job is
to pose a question, and a card is a good way to pose a question. Its failure
costs a viewer, who leaves. A station episode's job is to show an answer, and its
failure costs the viewer's trust, because they were told something about a
program they cannot check. Different jobs, different floors.

**Measure the ratio over the part of the hook that makes a claim**, not over the
whole runtime. A four minute hook that spends three minutes on a card and one on
the pair passes the ratio and fails the point.

**The fear, stated so nobody has to rediscover it:** an exception without a
condition becomes the excuse for a deck.

### Reproducibility

The series promises that the viewer can run it and get the numbers in the video.

- **One port for the whole series: 3000.** Not 3029 in one episode and 3031 in
  the next.
- **One server instance per episode**, started with no `LAB_MODE` in the
  environment. `LAB_MODE` overrides the panel and the header, so every build
  answers the same way and nothing on screen says so.
- **Reset on camera, inside the take**, before any beat that creates an id. Not
  between takes: a viewer watching sees the state being cleared and knows why the
  number is what it is. A number that only reproduces if you happened to start
  clean is not reproducible.
- **Two consecutive captures of the same beat must produce the same bytes.**
  Capture the beat twice with a reset in between, and diff.

Which numbers reproduce:

| kind | example | reproduces? |
|---|---|---|
| a total | `total_cents: 12000` | yes, it is a function of the request |
| a seeded row | product 1, `Acme Desk Lamp` | yes, it is a function of the seed |
| an error | `that file is not public` | yes, it is a function of the request |
| a created id | `order 2002` | only with the reset on camera. It is a function of how many rows the database has seen: without a reset the second capture reads 2003. |

So prefer a total, a seeded row, or an error to a created id, and when a beat
needs a created id, the reset is part of the take.

---

## 12. Voice

**Nine and a half characters a second, plus a one second tail hold after each
result.**

This is a measured setting, not a word in a brief. The instruction given to the
voice changes the rate far more than intended:

| instruction | measured rate |
|---|---|
| "fast" | 13.9 characters a second |
| neutral | 9.4 characters a second |
| "unhurried" | 8.0 characters a second |

So "read it faster" produces 13.9 and "read it clearly" produces 8.0, and neither
is what anybody asked for. The setting is the number: **9.5 characters a second**,
which is neutral with a little air, and **one second of tail after each result**
so the frame lands before the next sentence starts.

### The clock is the clip's speech, not the clip's file

**The clip is the clock, and what that means is the clip's speech, not the clip's
file.** The assembler trims each clip to the first and last sample above -45 dB
with a 40 ms margin, inserts the 0.5 s gap from the last speech sample of one clip
to the first of the next, and gives the beat 0.20 s of lead and 0.30 s of tail,
which is what the single-WAV beats already carry.

Why it has to be written down rather than assumed: without the trim, the pause
between two sentences would be the chosen gap plus whatever breath the voice
happened to leave in the file, so the gap would vary sentence to sentence and the
rule would produce a different pause every time. With it, 0.5 s means 0.5 s. Across
seven clips the trims measured 0.43 to 0.79 s and were consistent, which is breath
and not speech.

**The set therefore has two clocks, stated rather than inferred:** assembled beats
are speech-clocked and single-WAV beats are file-clocked. That is acceptable
because a single-WAV beat's picture is built from that same file, and the 0.20 s
lead and 0.30 s tail are what make the two kinds of beat begin and end the same
way.

**A suspected defect that is not one, on the record:** the assembled length of two
beats was checked against the sum of their clip files plus gaps and came out 3.03 s
short. That is the trims, not a defect. The arithmetic above is what turns it from
a rebuild into a two-minute answer, and the rule below is what makes the
arithmetic possible.

### A beat's parts are frame counts, not durations

**Each part of a beat is rendered at an exact frame boundary, and the last part
absorbs the rounding difference, so the parts sum to the beat.** Rounding each part
on its own lets three parts of a four part beat sum to three frames less than the
beat they compose: a tenth of a second of drift inside a single beat, which looks
exactly like a sync fault.

This is the same class as the speech clock: a length that does not add up unless you
know which unit it is counted in, and seconds are the wrong unit for a picture.

**And a false failure is as dangerous as a missed one.** The sync gate's first read
of a rebuilt episode reported a beat at -100 ms. The beat was correct. The timeline
stored a beat start to three decimals, 35.133 where the frame boundary is 35.1333,
so three frames fell out of the span. The fix is that spans snap to the frame grid.
A gate that reports a false failure sends somebody to re-cut a correct file, which
is why this sits beside the gate's own definition rather than in a footnote.

### A beat reports the parts of its length

**Any beat whose length is not obviously the sum of its parts reports the file
total, the kept total, the gaps, and the lead and tail, in a table.** A number
nobody can reconstruct is a number nobody can check.

An earlier version of this document carried 12 characters a second, derived from
the length arithmetic of a re-cut. It was arithmetically convenient and the
episodes it produced were, in the viewer's words, far too fast to follow. Pace is
now a measured setting that the script is written to, not a number derived from
how much time a cut needed to save.

---

## 13. How the standard is enforced, and how the tools lie

A cut is checked, not reviewed:

1. **The viewer test.** Section 1. Done by a person, on the finished episode,
   with the lab open.
2. **Reproducibility.** Capture twice with a reset and diff. Any difference is a
   defect unless it is a created id and the reset is on camera.
3. **Holds.** Longest still frame per take. Over 3.5 s fails.
4. **Live share.** Captured runtime over total runtime. Under 70 per cent fails,
   unless the episode is the hook and carries the two proofs.
5. **The frame's ink is inside the frame.** Measure the widest row of ink in a
   sample of frames and confirm it ends at the panel edge. A wrong font passes
   every other check and quietly overflows.
6. **The fullest screen the take draws is inside the panel box.** Not a
   representative frame: the take's own fullest screen, which is the one that
   spills. Twenty rows must end at or above 1018, and the ep 8 take drew past the
   border on a screen nobody had looked at.

**The failure mode of a check, learned the hard way:** a gate was built that
passed all of its own tests and scored a genuinely live episode at zero per cent
live. The fixtures were drawn by the same code that classified them, so the tests
graded the drawing.

So: **any check that decides whether an episode is acceptable has to be
calibrated on frames taken from the real episodes, and its fixtures have to
include real ones.** A classifier tested only on its own drawings will pass
forever and mean nothing. Every threshold in this document was measured on the
reference cut, not on synthetic frames, and the fixtures for these checks are the
reference takes themselves: one that passes each check, and one that fails each.

### Two copies of the same tool, both correct looking

This one is a failure, not a rule, and it cost a lane a take. A second lane had
built its own `show.sh` before this one existed. Both wrapped at word boundaries,
both highlighted the match, both looked right in a frame. One computed the usable
width from the gutter; the other had 73 baked in as a constant. From the frame
there was no way to tell which one drew it, and the difference only showed up on
a block whose line numbers were three digits wide, where one of them folded a
line the other did not.

The lesson is not "write better tools". It is that a tool every episode depends
on needs one copy, and a way to prove which copy is running that does not rely on
anyone remembering.

**`tools/show.sh --selftest` is that way.** It builds a three digit block, a 74
character line at line 120, and asserts the block draws one row inside the column
count. A copy with a fixed 73 wraps it to two rows and exits non-zero:

```
show.sh: WRONG COPY, three digit block drew 2 row(s), widest 78
show.sh: this copy is not computing its width from the gutter
```

One command, run before the shoot rather than after, and it fails loudly on the
wrong copy. **When `show.sh` changes, every take shot on the previous version is
suspect, and the lane is told in the message that changes it.** Nobody should
discover a tool change from a frame.

And the limit of all four: they measure whether the frames are real and whether
the shape is right. None of them measures whether the episode teaches. That is
section 1, and it is why section 1 is first.

---

## 14. The reference cut, measured

| take | duration | longest still | source |
|---|---|---|---|
| 1 control, vulnerable | 5.46 s | 0.67 s | terminal, 80 cols |
| 2 attack, vulnerable | 5.86 s | 0.67 s | terminal |
| 3 proxy, intercept and edit | 10.60 s | 2.63 s | terminal, 80 by 20 at 34 px, mitmproxy |
| 4 naive patch | 5.93 s | 0.67 s | terminal |
| 5 fixed holds | 12.36 s | 2.80 s | terminal, two commands |
| 6 traversal, vulnerable | 16.94 s | 3.50 s | browser, :3000 |
| 7 traversal, fixed | 17.07 s | 3.50 s | browser, :3000, after a panel flip |
| 8 side by side | 8.59 s | 3.50 s | two takes, stacked in the edit |
| **cut** | **82.8 s** | **3.50 s** | **100 per cent live** |

Browser tails were captured at 5 to 5.3 s and trimmed to 3.5 s in the cut.
Trimming a tail is an edit decision and is allowed; stretching a hold is not.

**How the table maps to the takes.** The takes keep the names they were shot
under, so the numbering differs from the table: `1-v1`, `2-v2`, then
`proxy-intercept/` for the proxy beat, then `3-v3`, `4-v4`, `5-u5`, `6-u6`,
`7-u7`. Renaming them would break the reports that already refer to those names,
so the mapping is written down here instead.

**The takes and the reference cut are held outside this repository.** Media does
not belong in a public repository: git keeps every byte forever, and that is not a
decision to make on the owner's behalf. Every row above is regenerable instead,
which is the stronger claim anyway:

- the cut's takes, `1-v1` to `7-u7`, were recorded against lab commit `e5d0f3b`.
  Each is a byte stream plus a config: `ptyrec.py <take>/rec.json` records the pty
  session, and the series renderer draws the frames from that recording. Both files
  for every take are in `s7-recordings.tar.gz`; the recorder is in the capture kit.
- the code-beat takes, the three-lines and proxy beats, read their numbers from the
  reformatted file: the earlier ones from the tree that became commit `c114964`,
  and the 80 by 20 reference take from `c114964` itself. The numbers on screen come
  from the file, so a different commit would draw different numbers.
- **the cut itself is available on request.** It is not linked here, because a link
  rots and a command that rebuilds the file does not.

A reader who cannot open the video can rebuild it from the lab at a named commit,
and that is the claim the whole series makes: run it and get this.

**Measured against the encode, not the plan:** the assembled timeline is 82.82 s
and the encoded file is 82.80 s. The first encode came out 4.25 s short because
the concat demuxer repeats the final entry; the correction is a documented step
in `cut.py`, and the cut is checked with `ffprobe` after every rebuild rather
than trusted from its plan.

**This cut is still an incomplete reference.** It was shot to the framing rules
and passes every check in section 13, and it now carries a real proxy beat. It
still fails section 1 and section 5: it shows a status code rather than the
three lines around the bug, and it shows no diff. At 83 seconds it is a
demonstration rather than a station. It stays in the kit as the framing
reference, and the next shoot is the first episode built to the shape in
sections 4 to 6.

---

## 15. What is measured and what is judgement

| claim | status |
|---|---|
| 80 columns fill 83 per cent of the panel box | measured: DejaVu Sans Mono at 33 px advances 19.88 px, so eighty columns is 1590 px of 1608 |
| a 16:9 master loses 1.6x on a phone and wins 2x on a desktop, against 9:16 | computed from frame scaling |
| a 60 character code line takes 3.3 to 4.0 s to read once | derived from a 200 to 250 wpm prose rate at 1.5 times for code; the rate is published, the 1.5 is judgement |
| a hold of 3.5 s is enough for one read | judgement, anchored on the line above |
| hard cuts only | judgement, from a measured defect: 24.5 s of fades in a three minute cut |
| 70 per cent live for a station episode | judgement, set so that a card can frame but not carry a beat |
| one third live for the hook, with a proof pair and a real surface | set by the hook's own review; the conditions are load bearing |
| "fast" 13.9, neutral 9.4, "unhurried" 8.0 characters a second | measured on the voice |
| 9.5 characters a second, one second tail | the measured setting, chosen against the viewer's report that the episodes were too fast |
| a beat's length is its speech plus the gaps plus lead and tail, not the sum of its files | measured: trims of 0.43 to 0.79 s across seven clips, and a 3.03 s shortfall against the file sum that is the trims |
| the set has two clocks, speech-clocked assembled beats and file-clocked single-WAV beats | stated, and reconciled by a 0.20 s lead and a 0.30 s tail |
| a beat's parts sum to the beat only if each part snaps to the frame grid | measured: three parts of a four part beat summed three frames short when rounded independently |
| a 34 px glyph cannot be drawn at 80 columns | measured: the column width allows a 33 px glyph, and a 34 px glyph on a 34 px step ran five pixels into the next row |
| a wire edit typed at 26 characters a second is unreadable; 9.5 is legible | measured: the payload was on screen 0.2 s at 26, 1.1 s at 9.5 |
| a proxy's two-pane layout needs all twenty rows | measured: at 80 by 17 the body pane draws over the footer; at 80 by 20 it is clean |
| four to six minutes per episode, station or foundation, with no long station format | judgement, from the beat cost in section 4 at 9.5 characters a second |
| three lines around the bug, and a diff for every fix | judgement, from the viewer's report that the episodes were a tour rather than a lesson |
| one interception per finding | judgement, from the same report: no proxy means not teaching the craft |
| stacked beats side by side on a 16:9 canvas | judgement, from the column arithmetic |
| two captures with a reset produce identical bytes for s7's three beats | measured, three bodies diffed |
| a created order id changes without a reset (2001 to 2002) | measured |
| a check whose fixtures it drew itself will pass and mean nothing | measured, on a gate that scored a live episode at zero |
| a code beat can show a line by search string, with the number read from the file | measured: two takes, `escaped = q.replace` to line 45, `LIKE ?` to line 61 |
| the wrong face or size draws 80 columns outside the panel | measured: DejaVu Sans Mono is 19.88 px at 33 px and 24.08 px at 40 px, so the same grid is 1590 px or 1926 px; the frame was checked by measuring its ink, not by looking |
| a block that counts its rows first cannot clip its own highlighted line | measured: two frames at 7 and 9 rows, inside a grid that now holds 20 |
| a line that fits the file can still fold in the window | measured: a 77 character line folds in an 80 column window with a four column gutter |
| a claim about a line's width is a measurement | `wc -L`, one command; a line called "exactly at the limit" had nine columns of headroom |
