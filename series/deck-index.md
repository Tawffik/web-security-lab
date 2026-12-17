# Which join key each deck carries

`deck-index.json` is the machine copy. The point of the page is the two columns at the right: a gap
that needs a **renderer** and a gap that needs a **recorded run** look identical in a findings list
and need different people to close.

| deck | frames | master here | per-frame time | lab root in payload | binding | drawn in payload | measured tree here |
|---|---|---|---|---|---|---|---|
| s1 | 93 | yes | no | yes, named in the path | n/a (no command cards) | yes | no |
| s14 | 95 | yes | no | no | n/a (no command cards) | no, recovered | no |
| s5b | 78 | yes | no | no | 0 of 5 | no, recovered | no |
| s7 | 55 | yes | no | no | 0 of 7 | no, recovered | no |

s2, s3 and s8 are out of scope: they carry no text to join.

Reading it:

- **No deck carries a per-frame time.** That is a payload-generator fix, and it is the one that
  makes a declared `code.path` joinable at all.
- **Only s1 carries the lab root**, and only by naming the tree inside the path. On s5b and s7 the
  same row can read verified or wrong depending on which `--lab` the run was given.
- **No deck carries a binding.** 12 command cards between s5b and s7 have no record of the run they
  show, and no artefact in the estate can reconstruct one.
- **Three of four payloads carry no drawn record**; theirs were recovered from the masters and are
  marked suspect where the OCR could not tie a word back to the deck's own vocabulary.
- **Every master is on the production box. None of the trees the decks were measured on is**
  (ef76c52 / a765ad0). That is the column that decides who can move: the drawn gap needs a
  renderer, the output gap needs a run on that tree, and they are not the same person.
