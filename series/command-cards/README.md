# Command cards: generated, never typed

A terminal card that draws a command is evidence of a run. On 15 December 32 of them across two
decks were found drawing commands the run never used, and one deck was drawing another episode's
endpoints. This directory holds the generator, the two checks that stop it happening again, and the
records they produce.

## The rule

A command card's command line comes from the probe script that ran, with the run's own variable
values substituted; its output comes from that run's capture. If either is missing the generator
**fails and names the row**. It does not fall back to the episode document, to a previous card, or
to a human. There is no manual escape hatch, because a manual escape hatch is how the hand-written
cards got there in the first place.

## The three scripts

    gen-command-cards.py    the generator. Emits cards and `command-records/1`.
    check-command-cards.py  drawn against generated, exact including whitespace.
    check-bindings.py       every command card must declare which run it shows.

Run them like this:

    python3 gen-command-cards.py --probe probe-s7.sh --capture s7-capture.txt --deck s7 \
        --json out.json --records records/s7-command-records.json --drawn drawn-s7.json

    python3 check-command-cards.py --drawn drawn-s7.json --generated records/s7-command-records.json
    python3 check-command-cards.py --self-test

    python3 check-bindings.py --deck s7 --frames frames-s7.json --bindings bindings-s7.json

Exit codes are the verdict: `0` pass, `2` fail, `3` NOT_MEASURED, `4` the generator's count check
failed. **NOT_MEASURED is never a pass.** A check that measured nothing has not measured anything.

## The two laws behind the checks

**A generator's own bugs look exactly like a clean result.** A loop that drops an item produces a
shorter, tidier, entirely plausible file. The generator therefore reconciles its output count
against the count its input implies, and exits 4 naming both numbers when they disagree. On its
first run that check caught a dropped command - 24 entries where the probe implied 48 - which is
why the statement cards are in the s7 records at all.

**A hand-written command string is the transcription defect in a new file.** This is why the two
payloads no s7 run ever sent have no command string anywhere: the generator will not emit a command
it cannot source.

## What is here

    records/s7-command-records.json          27 entries; output_state present 26 / empty 1; 0 bound
    records/s5b-command-records.json          6 entries; output side named missing on all six
    records/s7-card-removal.json             55 frames before, 18 removed, 37 after
    records/s5b-card-removal.json            78 frames before, 5 removed, 73 after
    records/s7-capture-15dec.txt             a real capture, tree hash 31a8b89a, NOT the measured tree
    records/s7-payload-gaps.json             the two payloads no run ever sent
    records/s7-gap-payloads-provisional.json both payloads run on the wrong tree, labelled as such
    records/terminal-command-audit.json      every terminal frame in four decks, with counts
    plans/                                   s1, s5b, s7, s14 - four-field plans, projected from frames
    VERSIONS.md                              the drawn-against-recorded record, removals and holds

## What these records say about the decks today

- **s7 is held.** Its argument is safe-on-fixed against not-on-vulnerable, and every one of its 12
  build-labelled cards called port 3812 - the naive build - while labelling itself vuln or fixed.
  The comparison was never made. Claim UNPROVED, not disproved. It comes back when it can be
  generated from runs against 3811 and 3813 on the tree the episode was measured on (ef76c52,
  tree a765ad0), which is not held on the production machine.
- **s5b's five command cards are off** for the same reason: no capture on the measured tree.
- **s1 and s14 draw no command on any terminal frame** (35 and 14 of them), so the property that
  made s7 dangerous is absent from them by construction. That is a finding with a count behind it.
- **No binding exists for any card, on any deck.** Nothing in a deck says which run a card shows,
  and no artefact in the estate records it. That is the third join key, after per-frame time and
  the lab root, and it is why 32 cards could drift.

The video and the masters stay on the production machine, as `series/README.md` says. What is here
is the part that has to survive the machine.

## Generator rules for this series

**A count is not a check.** Every generator here must assert on the CONTENT of at least one
generated record, not only on how many there are. The count is the cheapest check available and it
is the one that lies.

The incident that wrote this rule: the s7 generator's run parser matched `\S+` before its quoted
alternatives, so `run "quote or 1=1" "' OR 1=1 --"` parsed as label `"quote` with the term
swallowing the rest of the label. Every multi-word label in the records was mangled, and the count
still reconciled at 27 for 27 - the file looked tidier than the truth. It was found by reading one
generated command and seeing the label mashed into the payload.

`gen-command-cards.py` now carries three content assertions and a self-test that proves each fires:

- the port the command was sent to appears in the command;
- the run's payload appears in the command verbatim;
- no word of the run's label appears in the command (the mangling signature);
- no unsubstituted `$term` or `$p` survives.

    python3 gen-command-cards.py --probe probe-s7.sh --deck s7 --self-test-content

It exits 5 on a content failure and 4 on a count failure. A generator that passes both has said
something about what it produced, not only about how much of it.
