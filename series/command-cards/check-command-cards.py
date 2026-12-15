#!/usr/bin/env python3
"""The build check for command cards: drawn text against generated text, exactly.

A card's command must equal the string the generator produced from the run that made it -
character for character, whitespace included. There is no tolerance, because the defect this
catches is invisible: `curl -sG` works, and `-b 'sid=bob'` looks like a cookie.

    check-command-cards.py --drawn s7-drawn-commands.json --generated /tmp/s7-gen.json

Verdicts:
  PASS          every drawn command has a generated twin and they are identical
  FAIL          at least one differs, or a drawn command has no generated twin
  NOT_MEASURED  nothing could be compared (no generated cards, or no drawn text), which is
                never a pass: a check that measured nothing has not measured anything

Exit: 0 pass, 2 fail, 3 not measured.
"""
import argparse, json, sys


def load_drawn(path):
    """Drawn commands: [{"row","t","line"}], from payload tokens or from OCR of the master."""
    with open(path, encoding="utf-8") as fh:
        d = json.load(fh)
    if isinstance(d, dict):
        d = d.get("drawn") or d.get("commands") or []
    out = []
    for x in d:
        line = str(x.get("line") or x.get("text") or "").strip()
        if not line:
            continue
        # the shell prompt is chrome, not part of the command; strip it and nothing else
        for pre in ("$ ", "\u200e$ ", "\u200f$ "):
            if line.startswith(pre):
                line = line[len(pre):]
                break
        out.append(line.strip())
    return out


def load_generated(path):
    """Generated commands: either the generator's own output (generated[].command) or a
    command-records/1 file (entries[].recorded_command). One schema, two files."""
    with open(path, encoding="utf-8") as fh:
        d = json.load(fh)
    if d.get("entries"):
        return [e["recorded_command"].strip() for e in d["entries"] if e.get("recorded_command")]
    return [c["command"].strip() for c in (d.get("generated") or [])]


def compare(drawn, generated):
    exact = [d for d in drawn if d in generated]
    missing = [d for d in drawn if d not in generated]
    return exact, missing


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--drawn")
    ap.add_argument("--generated")
    ap.add_argument("--self-test", action="store_true")
    a = ap.parse_args()

    if a.self_test:
        # The canary: the check must pass a pair that is equal and fail a pair one space apart.
        good = 'curl -s -b /tmp/s5b4402 -o /dev/null -w \'%{http_code}\' "http://127.0.0.1:4402/api/orders/1001"'
        drawn = [good]
        exact, missing = compare(drawn, [good])
        ok_equal = (len(exact) == 1 and not missing)
        near = good.replace(" -o /dev/null", "  -o /dev/null")     # one extra space
        exact2, missing2 = compare([near], [good])
        ok_near = (len(exact2) == 0 and len(missing2) == 1)
        print("self-test: identical pair passes: %s | one space apart fails: %s" % (ok_equal, ok_near))
        return 0 if (ok_equal and ok_near) else 2

    if not a.drawn or not a.generated:
        print("NOT_MEASURED: needs both --drawn and --generated")
        return 3
    drawn = load_drawn(a.drawn)
    generated = load_generated(a.generated)
    if not drawn:
        print("NOT_MEASURED: the drawn file carries no command line")
        return 3
    if not generated:
        print("NOT_MEASURED: the generator produced no card (see its own failure list), so there is nothing to compare %d drawn command(s) against" % len(drawn))
        return 3

    exact, missing = compare(drawn, generated)
    print("drawn %d, generated %d, exact %d, unmatched %d" % (len(drawn), len(generated), len(exact), len(missing)))
    for m in missing[:20]:
        print("   NO TWIN: %s" % m)
    if missing:
        print("FAIL")
        return 2
    print("PASS")
    return 0


if __name__ == "__main__":
    sys.exit(main())
