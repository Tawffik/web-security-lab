# The binding: which run does this card show

A command card is evidence. A card that does not say which run it shows is not evidence of
anything - it is a picture of a command, and on 15 December 32 of them were pictures of commands no
run had used, including six that showed another episode's endpoints.

So a deck must declare, for every command card, the run that produced it. This file is the rule.

## What a binding names

One entry per command card, keyed by the card's frame id:

```json
{"schema": "command-bindings/1",
 "deck": "s7",
 "lab": {"commit": "ef76c52", "tree_hash": "a765ad0"},
 "entries": {
   "s7-s7-b9-14": {
     "probe": "probe-s7.sh",
     "label": "lamp quote",
     "port": 3813,
     "capture": "captures/s7-2026-12-15.txt",
     "capture_tree_hash": "a765ad0..."
   }
 }}
```

- `probe` - the script that ran, by path in the repository. Not a description of it, the file.
- `label` - the run's own label in that script (`run lamp quote "' OR 1=1 --"`), or the literal
  command's identity where the script has no label.
- `port` - the port the command was sent to. The build follows from the probe's own
  `LAB_MODE=... PORT=...` lines; a binding that names a port the probe never starts is invalid.
- `capture` - the file holding that run's stdout, by path.
- `capture_tree_hash` - the tree the capture was taken from. A capture with no tree identity cannot
  verify anything: on 15 December a capture from e5d0f3b was almost used to regenerate cards
  measured on ef76c52.

`lab` is deck-level: the tree the episode was measured on. A binding inherits it unless it overrides
it, and an override that disagrees with `lab` is a finding, not a convenience.

## What makes a binding valid

All five, or it is not a binding:

1. The probe file exists in the repository at `probe`.
2. The probe starts `port`, and the `LAB_MODE` on that line names the build the card claims.
3. The command rendered from the probe with that run's values - the port and the payload - is
   **byte-identical** to the drawn string, whitespace included.
4. The capture exists and carries a line for that label and port.
5. `capture_tree_hash` equals the deck's `lab.tree_hash`. If it does not, the card was rendered from
   a different tree and the output is not the episode's.

## What the check refuses

`check-bindings.py` fails the deck when:

- a command card has **no entry** - `UNBOUND`;
- the entry names a probe that **does not exist** - `MISSING PROBE`;
- the entry names a port the probe **never starts** - `WRONG PORT`;
- the rendered command **differs from the drawn string** - `DRAWN MISMATCH`, and it prints both;
- the capture is **absent** - `NO CAPTURE`, which makes the output NOT_MEASURED, never a pass;
- the capture's tree **differs from the deck's** - `TREE MISMATCH`.

It reports PASS only when every command card passes all five. A deck with no command cards is
NOT_MEASURED, and that is a property of the deck, not a pass.

## Why this is a spec change and not a field

The failure it prevents is not a typo. A card can drift from its run while every other check
passes, because nothing else in the deck knows the card was ever supposed to correspond to a run.
The binding is the only thing that makes "this card shows what happened" a claim that can be false.

Two rules follow, and they are the reason the field has to be authored rather than inferred:

- **A binding is never derived from the card.** A binding inferred from the drawn string is the card
  checking itself.
- **A binding is never filled in after the fact from memory.** If the run cannot be named, the card
  comes off the deck and the gap is recorded - the same disposition as s7's eighteen and s5b's five.
