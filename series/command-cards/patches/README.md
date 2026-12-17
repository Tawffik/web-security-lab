# The frame.html patch, unmerged

`frame-card-command-fields.patch` is the change that lets a terminal card draw a `command` and an
`output` from those fields instead of from the `headline` prose, and lets a command longer than the
frame wrap after a space with a two-space hanging indent.

It applies to `frame-r47-l-4e4e49c5.html` (sha256 b789537ce8f2db5232f66b8292071439dd6e68f6b6a3d4c7fa26aaf820329fcc), which is the frame build the
s7 and s5b decks were drawn on. That file lives on the working box and is not in this repository; the patch
names it so it can be applied to the right one and not to a neighbour.

Two hunks, both inside that one file:

1. The stylesheet, after `.term div`: adds `.term div.wrap{white-space:pre-wrap;padding-left:calc(18px + 2ch);text-indent:-2ch}`.
   The first line pulls back two characters to the normal text edge; continuations sit two characters in.
   No marker character is added, so the drawn text is still the command that ran, character for character.
2. The `terminal` body in the frame map: when a frame carries `command`, it draws that command in the
   wrapping class with the amber prompt, then `output` as an `out` line; otherwise it falls back to the
   existing `F.lines` path unchanged, so every card that does not carry the new fields renders exactly as
   before.

Nothing else in the frame is touched. It is not merged, and it stays unmerged until the renderer stop lifts.
