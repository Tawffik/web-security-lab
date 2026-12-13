# What a live-first episode costs

Measured on the s7 reference: eight takes in the cut, 82.8 seconds of finished
material, shot twice because the canvas and the grid changed mid-build. Every
number below is wall clock on the machine that shot it.

---

## 1. The machine cost of a take

| work | measured | notes |
|---|---|---|
| terminal take, one command | 5.6 to 6.1 s record, 5 to 8 s render | pty session, replayed through the emulator |
| terminal take, two commands | 12.9 s record, 22 s render, 22 s compose | take 4, control then attack |
| browser take with a panel visit | 18.5 s capture, plus 5 s Chrome start | includes opening `/lab`, flipping the build, and the request |
| stacked two-build beat | 10 s to composite from the two takes | aligned on their last nine seconds |
| proxy take, intercept and edit | 30 s record, 12 s render, 9 s compose | mitmproxy in a pty, 80 by 20; ten attempts to land the key sequence |
| cut, 83 s of video | about 70 s encode, plus a second pass to correct the length | single pass from composed frames |

**Total machine time for the reference, eight takes: about eight minutes**,
including one full re-shoot when the grid moved from 54 columns to 80 and one
when the canvas moved from portrait to landscape.

The proxy beat is the exception to "a re-shoot is cheap". Its machine time is
small, 50 seconds for the take that shipped, but it took **ten attempts** to find
the key sequence through mitmproxy's interface, and each attempt is a full
record-render-inspect cycle. Two of the ten looked correct on playback and were
wrong on inspection: one ended inside a pane that draws over its own footer, one
typed the payload too fast to read. That is the shape of a TUI beat: the
recording is cheap and the *key sequence* is the work, so the second time this
beat is shot it costs one config and no thinking.

That is the number that matters for planning. A re-shoot is cheap: changing the
grid cost two minutes of machine time and no human rethinking, because the takes
are configs and the recording is a byte stream.

---

## 2. The cost that actually bites

The first rebuild ran **2:58 against the original 7:01**, and the review found
that **four minutes of teaching had gone with the cards rather than being
replaced by captures**.

That is the real bill, and it is not on the clock. Removing a card does not leave
a gap that a capture fills. Each card was doing a job: naming the idea, holding a
comparison, stating the consequence. A capture does none of that on its own. The
beat has to be re-argued: what is the control, what is the attack, which build
fails, which holds, what the viewer is looking at when the result appears.

So the cost of a live-first episode, honestly:

- **Machine time: about seven minutes.** Not the problem.
- **Authoring: the real cost.** Each beat needs a command that fits 80 columns,
  a build switch that changes one word, and a result that is legible at 40 px
  without a zoom. That is thinking, and it happens before the recorder starts.
- **Retakes: front-loaded, and mostly setup.** This build needed four retakes,
  all defects of the lane rather than of the performance: a recorder that dropped
  Enter on a combined step, a stale frames directory, an attack take that ran
  with an empty query and looked like it worked, and a build flip that clicked
  the panel without submitting the form. Every one was found by looking at a
  frame, not by watching the video. Expect the first episode of a new lane to
  cost two to three times the second.
- **The teaching that does not come back for free.** Four minutes per episode of
  explanation has to be rebuilt as beats or it is simply lost.

---

## 3. What the rebuild looks like, per episode

A station episode is about eleven beats. At the measured rate:

| step | per beat | per episode |
|---|---|---|
| author the take (command, build switch, hold) | 2 to 4 min | 25 to 45 min |
| shoot the take | 45 s | 8 min |
| compose | 15 s | 3 min |
| cut and check | | 15 min |

So roughly **an hour to an hour and a half of work per episode**, of which about
eleven minutes is machine time. Eleven episodes is two to three working days,
most of it authoring.

**Judgement:** the 2 to 4 minutes of authoring per beat is my own rate on this
lane, after the tooling existed. Budget double for the first two episodes.

The browser beats cost more than the terminal ones: a panel visit adds about six
seconds of runtime and one more thing to get right, and it is worth it because it
is the only place the viewer sees the mechanism rather than its effect.

---

## 4. Where the time is not

Cards are cheap to render and were never the cost. In this pipeline a still card
is one composed frame and a hold, under a fifth of a second. Rendering is noise
on both sides.

| | card-first | live-first |
|---|---|---|
| machine time per episode | seconds | about 11 min |
| authoring per beat | writing the card text | writing the command and the build switch |
| what a wrong beat costs | a re-render | a re-take, plus a reproducibility check |
| what the viewer can do with it | believe it | run it |

The last row is the argument. The second to last row is why reproducibility is a
check rather than a hope: a live take that does not reproduce costs more than a
card, because it makes a promise and breaks it.

---

## 5. Cheapest path to a rebuild that holds

1. One port, one server per episode. A port that drifts costs a whole episode's
   numbers and is found by a viewer, not a reviewer.
2. Reset on camera before any beat that creates an id, and diff two captures of
   the same beat. Seconds of work, and the only thing between the series and a
   broken promise.
3. Author the beat first, then record. Every retake here came from setup.
4. Trim tails in the cut, never stretch holds. A 5 s hold on a result is a card
   wearing a terminal's clothes.
5. Look at frames, not at videos. All four retakes in this build were found by
   reading a single frame at full resolution.
