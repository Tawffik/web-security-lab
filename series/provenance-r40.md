# Provenance against r40, deck by deck

Version of record: `frame-r40-l-7bdd6039.html`, md5 `c9df4e6cd320e44ef70845dc50610d97`, sha256
`822979f6…`, 66,860 B. Present on the working box and checked against the todo's own numbers before
anything below was written.

The standard for "proved": every frame of the deck re-rendered on r40 and md5-identical to the picture
the deck ships, or a named instrument that measures the same thing. A deck that cannot be compared says
which of the three inputs is missing - the render payload, the shipped pictures, or the renderer.

Searched for each deck's material: this box's working directory, the web-security-lab tree, and the
file trees of all 113 clones of the account's repositories (no blobs needed to list a tree). Only
`Tawffik/security-youtube-channel-plan` holds anything named ep01/ep02, and those are a different series
(LLM and prompt-injection episodes), not this set.

| deck | verdict | why |
|---|---|---|
| ep00 (remaining sets) | nothing left to compare | The only ep0 payload in the repo is v47, which is the set already proved by two independent instruments (615 of 615 ink columns, and an eye at full size on the card cell). v46 is described in VERSIONS-ep0.md but its pictures are not in the repo and not on this box, so there is no second set to compare. |
| ep01 | cannot compare | No render payload: the repo holds ep1v28's row starts, timeline states, gate sheets and hold list, and no frames payload. No pictures: no ep1 PNGs in the repo and no ep1 master on this box. No renderer identity: nothing committed names the page that drew ep1v28, so the comparison has no left-hand side to re-render. |
| ep02 | cannot compare | Nothing for ep02 in any repository tree and nothing on this box: no payload, no pictures, no renderer identity. This is not a gap to fill by guessing; the deck's material is in another lane's workspace. |
| ep05 | cannot compare | Same as ep02. The box holds `ep05-cut-dc8ff5a6.json`, which is a cut decision for a take row, not a card payload. |
| ep06 | cannot compare | Same as ep02: nothing in any tree, nothing on the box. |
| ep08 | cannot compare yet, and the missing input is a payload, not a re-render | `series/ep8.frames.json` commits 211 frames with the renderer's own drawn record - every token with geometry at 1920x1080 - so ep8 can be proved frame by frame the moment a render payload exists. What is missing is that payload: the committed file is a record of what was painted, not something r40 can be asked to paint. No ep8 pictures in any repo and no ep8 master on this box. Its gate sheet names the gate build and says `commit: unversioned`, so the deck's own renderer is unnamed as well. |
| ep09 | out of scope by construction, with a caveat | ep9 builds its card rows through its own page, `/downloads/zoom-342b567d.html`, named in `ep9_row_build.py`, not through the canonical template - the same footing as ep07. The caveat is that this page is committed nowhere and is not on this box, so the claim cannot be checked from the repository; it rests on the builder's own source line. |

Nothing in this list was rebuilt: no deck had a picture that moved, because none of the six could be
re-rendered to move one.


## The finding under the table

Six decks - ep01, ep02, ep05, ep06, ep08 and ep09 - have no render payload, no pictures, and in three
cases no committed renderer anywhere in the account's 113 repositories or on this box. Their card
material exists only as delivered video. If any of them ever needs a card changed, the source is gone
rather than misplaced, and the difference matters: "we have not got round to proving them" is the wrong
reading and it is the reading a future reader will take unless this line is here.

## ep08, the one case that looked reconstructable, and what it actually holds

ep08 was the cheapest because `series/ep8.frames.json` commits 211 frames with the renderer's own drawn
record. Examined field by field, that record carries:

- the copy, in `plan` (one string per state) - recoverable;
- the kicker, as the painted `.label` tokens joined - recoverable;
- the token geometry of the Latin text at 1920x1080 - recoverable;
- the chrome boxes for `.frame` and `.label` only.

What it does not carry is anything that fixes the card's side: r40's card body reads `F.say`, `F.kicker`,
`F.ltr`, `F.side` and `F.foot`, and `side` flips the card from one half of the frame to the other. The
Arabic copy produces no tokens in the record at all, so its position cannot be read back either.

A payload derived from the record would therefore be complete for the copy and the kicker and a guess for
the side. Rendering it and comparing would report differences that are the reconstruction's, not the
renderer's - the uniform-failure class again, arriving from the payload side this time. So ep08 is not
reconstructable from what is committed, and the missing input is named: the card's side per state, or the
original payload, or one frame rendered by the deck's own renderer to anchor it.

Nothing was derived, and no comparison was claimed.

What would change the six lines, in order of cheapness: ep08 needs a render payload derived from its
committed record (its drawn geometry is already the reference). ep01 needs its renderer page committed
and its pictures found. ep02, ep05 and ep06 need their lanes to say where the payload and the pictures
are. ep09 needs `zoom-342b567d.html` committed, which would also let its construction claim be checked.
