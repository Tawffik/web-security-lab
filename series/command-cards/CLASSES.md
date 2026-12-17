# Two classes worth keeping

## A field read from prose can be right in count and wrong in every row

On 17 Dec the split read *whose* read a card shows from the frame's headline. The headline carries the
card's title and, underneath it, the JSON body the run returned - and that body names both alice and bob.
So bob's frame was given alice's command. The count was 24 either way, the ports were right, and the
output column was a real number from a real run: the record reconciled perfectly while every affected row
named the wrong user.

The fix is to read a field from the thing that declares it, never from the prose around it: the who comes
from the frame's title, the build comes from the title too, and the port is looked up from the build.

The general shape: a count reconciles the number of items, not the identity of each one. Where an item's
identity is parsed out of free text, the parse needs its own assertion against the declaring field, or the
record is only as true as the string it was scraped from.

## The renderer refuses what the layout was about to do

The first version of the card patch wrapped a long command in CSS (`white-space:pre-wrap` with a hanging
indent). Sixteen of twenty-four frames came back refused, with the reason the renderer gives:

    TERMINAL LINE WRAPPED: "$ curl ..." drew 54.0 px where one line is 27 px;
    shorten the line rather than break a token across two rows

The template's contract is one line per `div`, and it checks that a line's measured height is one line's
height. So the layout stacks the command as separate lines, each one whole, and the patch needs no
stylesheet change at all: the geometry stays honest, and the join back to the exact command is asserted in
the generator (`wrap()` reproduces the command byte for byte over all 51 commands).

The general shape: when a template publishes a contract about geometry, a layout that satisfies the eye can
still violate the contract. Read the contract before designing the layout, and let the refusal message name
the fix.

## A checker that reports a uniform failure across every row is describing itself

Twice in one session a check came back with every row failing and every row was fine.

First: joining a drawn row's tokens with `""` instead of by their x geometry. `curl -s --max-time 3 -G`
became `curl-s--max-time3-G`, and 24 of 24 commands reported as differing from the run. The artefact was
right; the join was wrong.

Second, the same day, in the other direction: the count guard on the generator said 60 produced against 51
expected and refused the file - correctly, because the access-control section was new and the expectation
had not been told about it. The refusal was the guard working, but the number was the instrument's.

The rule that comes out of it: when a check fails uniformly - every row, the same way - read it as a
statement about the check before reading it as a statement about the data. A real defect scatters. A
uniform one usually means the join, the key, the units or the expectation is wrong, and the fix belongs in
the instrument, not in the artefact.

Both examples are in this lane's own history: `check-drawn-vs-run.py` carries the geometry join and the
comment that says why, and the generator's count expectation now counts the access-control section
explicitly instead of being widened by hand.
