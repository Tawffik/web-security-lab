# What the two rebuilt rows do to the card timings, 16 Dec 2026

The rows are built and measured. This file is the handover to whoever re-times the cards: the new row
lengths, the sentence onsets inside them, and the state times that follow. Nothing here is a prediction.

## b13

- row audio: `takes/ep1-b13-row-15dec-v4.flac`, 29.942 s, sha256
  `74869062aa7ca25657350fe054a60ef0c5c51de94d27ef5f7ea72af18fde2400`
- card v26 was built against the withdrawn row (`takes/ep1-b13-row-15dec.flac`, 27.48 s), so its four state
  times are tied to audio that is no longer in the row.
- sentence three's onset is unchanged at 17.320 s, against 17.3277 in v26, because the splice starts at the
  same cut and the lead is untouched. **rv3 needs no change.**
- sentence three now ends at 23.772 s and sentence four starts at 24.970 s. v26 turns rv4 at 22.5 s, which
  was the old sentence four onset mapped through the old tail offset. The same mapping through the new
  sentence gives 17.270 + 6.552 + (23.986 - 22.840) = 24.968, and the measured onset is 24.970. **rv4 moves
  from 22.5 s to 24.970 s.**
- clip length: **898 frames** at 30 fps against 824 in v26, which is 29.933 s against 29.942 s of audio, the
  9 ms coming off the 319 ms of trailing silence.

## b9-p2

- row audio: `takes/ep1-b9p2-row-15dec-v2.flac`, 7.466 s, sha256
  `ffccd89661a430d3337eb423959098c8575c546be0c201437275f814a5ee3967`
- there is no b9-p2 card in `src/`, so nothing to re-time here by name. Whatever carries b9-p2's states
  needs the row 2.456 s longer; its first speech is still at 0.070 s because the row keeps 0.02 s of lead.

## The episode

266.590 s to 271.508 s. Rows between b9-p2 and b13 shift 2.456 s later. Rows after b13 shift 4.918 s later.
The frame count should come from the builder rather than from arithmetic: the 8,013 reported earlier came
from the timeline, not from seconds times 30.
