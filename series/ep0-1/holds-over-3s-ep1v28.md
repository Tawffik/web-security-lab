# Holds over 3.5 s in ep1 v28, by card - for the renderer lane

Measured by live-gate/1.2.37 (build 4fac7da17ae02d3b) on the delivered master
`web-security-ep1v28.mp4` (sha256 7f983d3de2...), LONGEST FRAME check, v3.2 rule: every frame at 30 fps of
the 1920x1080 grey decode, a run broken when 0.30 per cent of the frame changes or any single region wider
than 20 px or taller than 40 px changes. Bar: a hold must be strictly under 3.5 s.

| # | starts at | runs | what is on screen | whose card |
|---|---|---|---|---|
| 1 | 4:01.57 (241.57 s) | **10.0 s** | b13's gate card, line 1 alone | `ep1-gate` |
| 2 | 4:18.87 (258.87 s) | **7.7 s** | b13's gate card, lines 1-3 | `ep1-gate` |
| 3 | 4:11.57 (251.57 s) | **7.3 s** | b13's gate card, lines 1-2 | `ep1-gate` |
| 4 | 4:26.53 (266.53 s) | **5.0 s** | b13's gate card, all four lines | `ep1-gate` |
| 5 | 2:27.77 (147.77 s) | 4.2 s | b10's report card | `ep1-report` |
| 6 | 2:57.53 (177.53 s) | 3.9 s | b10's report card | `ep1-report` |

Every one of the six has `biggest change inside it 0.000%` - not a slow-moving screen, a frozen one.

## Why this is a renderer finding and not an episode finding

The four b13 holds are the four static states of a card whose only motion is a text line appearing. The reveal
times are 10.0, 17.3, 24.97 and the end at 29.93, so the states run 10.0 / 7.3 / 7.7 / 5.0 s - every one of them
over the bar by construction, whatever the reveal times are, unless something inside a state moves.

The two b10 holds are on a different card and the same shape: a nine-field report card whose fields appear in
groups, leaving 4.2 s and 3.9 s of nothing moving.

Two different cards, one episode, six holds. A fix in the card renderer - a caret, a rule that animates, a slow
field-by-field reveal - breaks all six without changing a word of copy. A fix in the episode would be six
separate edits to two cards' timing, and the next card drawn the same way would fail again.
