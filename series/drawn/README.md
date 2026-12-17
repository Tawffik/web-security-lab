# Drawn records recovered from the masters

`frames-s14-drawn.json` is the drawn record s14's payload never carried. `frames-s14-deck.json` has
no `drawn` on any of its 95 frames, so the gate's drawn-text and placeholders checks had nothing to
read on that deck - which is one of the two FAILs s14 has been carrying.

This is **not** the deck's declaration and it does not edit the payload. It is evidence read off the
master: tesseract 4.1.1 (eng+ara, psm 6) over a frame taken at each state's midpoint, one token per
OCR word with its box, in the `{drawn: {tokens: [...]}}` shape the gate's loader already accepts.

    95 frames, 95 carrying tokens, 2,192 tokens

Limits, stated in the file's own provenance block as well:

- token positions are OCR word boxes, not the renderer's layout;
- a word the OCR misreads is a word this record misreports - on s1 the same pipeline read `s1.js`
  as `sl.js`, which is why s1's code cards need the declared path rather than the OCR text.

So it answers "what does the picture say" for a deck that never recorded it, and it cannot answer
"what did the renderer draw". A deck that needs the second needs its renderer to emit `drawn`.

## s7, with suspect tokens marked

`frames-s7-drawn.json` is the same recovery for s7: 55 frames, 55 carrying tokens, 2,436 tokens.

s7 is where a misread matters most, because its cards draw SQL and shell, so this file marks rather
than passes: **501 of 2,436 tokens (20.6%) are `suspect: true`** - a token longer than two
characters that does not appear in the deck's own vocabulary (its headline, body, say, kicker and
sentence text, its code lines, its table cells and its narration, 441 distinct words). A suspect
token is not corrected and not dropped; it is labelled, so a reader can see that the record does
not vouch for it.

That ratio is the honest cost of reading Arabic and code off a 1920x1080 frame: one word in five
cannot be tied back to anything the deck itself declares.

**The conclusion, one line, so nobody chases it:** a suspect-heavy deck is a known limit of reading
pictures for text, not a defect to be fixed by a better OCR - the fix is for the renderer to emit
`drawn`, and until it does, a recovered record is the best available input and it says so.

## s5b

`frames-s5b-drawn.json`: 78 frames, 78 carrying tokens, 2,998 tokens, **685 suspect (22.8%)**, vocab
454 words. Same rule, same limits.
