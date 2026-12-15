# Two join keys the frames payload does not carry

One finding each, written once, with the decks that show it as instances. Both are properties
of what generates the payload, not of any one deck, and the count is expected to rise with each
plan built.

## Finding 1 - no frame in the payload carries a time

The gate joins a card to its declaration by time: `frames_meta["by_time"][round(t, 1)]`, built
from `it.get("t", it.get("start"))`. No frame in any payload checked here carries `t` or
`start`, so `by_time` comes back EMPTY while `by_id` is full.

    deck  frames  with t/start  by_time entries
    s1      93        0              0
    s5b     78        0              0
    s7      55        0              0

Consequence: a declared `code.path` cannot be joined to a card by time, so a reader that takes
the declared path still finds nothing - which is the mechanism behind "source: null on 43 of
45" on s1, and it survives the 1.2.8/1.2.9 reader fix on its own.

The gate lane resolved 8 sources on s1, so their run had a time-keyed map that these payloads do
not contain. That map is the open question. Adding `t` to the payloads by hand is ruled out: a
payload edited to satisfy a reader is the reader being tested against itself. If it is fixed, it
is fixed in whatever generates the payload, as a versioned change with the gate reading the new
version.

## Finding 2 - the payload does not record which lab tree the run was pointed at

The declared path is the second join key, and its form differs between decks:

    s1    names the tree explicitly   lab/lab/src/features/s1.js:43, lab92/lab/src/features/s1.js:48
    s5b   names no tree               src/features/s5.js:116
    s7    names no tree               src/features/s7.js:53

With no tree in the payload, the join depends entirely on the `--lab` root the run was given,
and nothing records it per row. So the same row can read verified or wrong depending on an
input nobody wrote down:

    s5b b9b  s5.js:116  MATCH under lab92/lab   differs under lab/lab (line 116 is another statement)

That is the second missing join key after time.

## What reading the code rather than the sheet has found

Both defects found today came from checking declared lines against the trees, not from any
check sheet:

    s1  b9c   declares s1.js:48 = "if (again.origin !== base) return null;"
              line 48 of 9ab2f77 is "} catch {"; the statement is at 51.  A factual error in a
              security lesson, on both of the card's frames, at 202.700 and 205.567 s.
    s5b b9b   resolves only under lab92/lab (Finding 2 above).

Clean on the same test: s1 b4, b6, b9a; s5b b4, b5, b6, b9; s7 b3, b4, b8.

## Decks out of scope, so nobody reopens it as unfinished

s2, s3 and s8 are excluded from this work by the parent's ruling: they carry no text, so there
is nothing for either join key to join. That is a property of those three decks, not a gap in
the plans, and it does not change when the generator is fixed.
