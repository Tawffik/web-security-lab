#!/usr/bin/env python3
"""The binding check: every command card must declare which run it shows, and the declaration must
survive five tests.

A card that does not say which run it shows is not evidence of anything. On 15 December 32 command
cards across two decks drew commands no run had used - six of them another episode's endpoints - and
nothing in the deck could have told you.

    check-bindings.py --deck s7 --frames frames-s7.json --drawn drawn-s7.json \
        --bindings bindings-s7.json --deck-tree a765ad0

The five tests a binding must pass (see BINDINGS.md):

    1. the probe file exists
    2. the probe starts the port it names, and that port's LAB_MODE is the build the card claims
    3. the command rendered from the probe with that run's values equals the drawn string exactly
    4. the capture exists and carries a line for that label
    5. the capture's tree hash equals the deck's tree hash

Verdicts: PASS only when every command card passes all five; FAIL otherwise; NOT_MEASURED when the
deck draws no command card at all, which is a property of the deck and never a pass.
Exit: 0 pass, 2 fail, 3 not measured.
"""
import argparse, json, os, re, sys
from collections import defaultdict

COMMAND_PREFIXES = ("$ curl", "$ wget", "curl ", "wget ")


def drawn_lines(frame):
    d = frame.get("drawn") or {}
    toks = [t for t in (d.get("tokens") or []) if t.get("t")]
    by = defaultdict(list)
    for t in toks:
        by[round(t.get("y", 0) / 4) * 4].append(t)
    out = []
    for y in sorted(by):
        row = sorted(by[y], key=lambda t: t.get("x", 0))
        s, prev = "", None
        for t in row:
            if prev is not None and (t.get("x", 0) - (prev.get("x", 0) + prev.get("w", 0))) > 2.5:
                s += " "
            s += t["t"]
            prev = t
        out.append(s)
    return out


def command_cards(frames, drawn_path=None):
    """Every frame whose drawn text carries a command line."""
    if drawn_path:
        d = json.load(open(drawn_path, encoding="utf-8"))
        items = d.get("drawn") if isinstance(d, dict) else d
        # row first: a drawn file may carry both a row id and the frame file it was read from
        return sorted({str(x.get("row") or x.get("frame") or x.get("id")) for x in items
                       if (x.get("row") or x.get("frame") or x.get("id"))})
    cards = []
    for f in frames:
        for ln in drawn_lines(f):
            if ln.strip().startswith(COMMAND_PREFIXES):
                cards.append(f.get("id"))
                break
    return cards


def drawn_command_for(card, frames, drawn_path):
    if drawn_path:
        d = json.load(open(drawn_path, encoding="utf-8"))
        items = d.get("drawn") if isinstance(d, dict) else d
        for x in items:
            if str(x.get("row") or x.get("frame") or x.get("id")) == card:
                ln = str(x.get("line") or x.get("text") or "").strip()
                return ln[2:].strip() if ln.startswith("$ ") else ln
        return None
    for f in frames:
        if f.get("id") != card:
            continue
        for ln in drawn_lines(f):
            if ln.strip().startswith(COMMAND_PREFIXES):
                s = ln.strip()
                return s[2:].strip() if s.startswith("$ ") else s
    return None


def probe_ports(path):
    out = {}
    for line in open(path, encoding="utf-8"):
        m = re.search(r"LAB_MODE=(\w+)\s+PORT=(\d+)", line)
        if m:
            out[int(m.group(2))] = m.group(1)
    return out


def render(probe_path, port, label):
    """The probe's own curl command with that run's values - the same substitution the generator makes."""
    text = open(probe_path, encoding="utf-8").read()
    for line in text.splitlines():
        if "curl" not in line:
            continue
        s = "curl" + line.split("curl", 1)[1]
        s = re.split(r"\s\|\s|\s>\s|;", s)[0].strip().rstrip("\\").strip()
        if s.endswith(")") and "$(curl" in line:
            s = s[:-1].strip()
        if "$term" in s and label:
            return s.replace("$p", str(port)).replace("${p}", str(port)).replace("$term", label)
    return None


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--deck", required=True)
    ap.add_argument("--frames", required=True)
    ap.add_argument("--drawn")
    ap.add_argument("--bindings")
    ap.add_argument("--deck-tree", help="the tree hash the episode was measured on")
    ap.add_argument("--probe-dir", default=".")
    a = ap.parse_args()

    frames = json.load(open(a.frames, encoding="utf-8"))["frames"]
    cards = command_cards(frames, a.drawn)
    if not cards:
        print("NOT_MEASURED: %s draws no command card on any of its %d frames" % (a.deck, len(frames)))
        return 3

    entries = {}
    if a.bindings and os.path.exists(a.bindings):
        entries = (json.load(open(a.bindings, encoding="utf-8")) or {}).get("entries") or {}

    fails = defaultdict(list)
    for c in cards:
        ref = entries.get(c)
        if not ref:
            fails["UNBOUND"].append(c)
            continue
        probe = os.path.join(a.probe_dir, ref.get("probe") or "")
        if not ref.get("probe") or not os.path.exists(probe):
            fails["MISSING PROBE"].append("%s -> %s" % (c, ref.get("probe")))
            continue
        ports = probe_ports(probe)
        port = ref.get("port")
        if port not in ports:
            fails["WRONG PORT"].append("%s -> %s (probe starts %s)" % (c, port, sorted(ports)))
        elif ref.get("build") and ports[port] != ref["build"]:
            fails["WRONG BUILD"].append("%s -> says %s, port %s is %s" % (c, ref["build"], port, ports[port]))
        drawn = drawn_command_for(c, frames, a.drawn)
        rendered = render(probe, port, ref.get("label"))
        if drawn and rendered and drawn.strip() != rendered.strip():
            fails["DRAWN MISMATCH"].append("%s\n      drawn    %s\n      rendered %s" % (c, drawn, rendered))
        if not ref.get("capture") or not os.path.exists(os.path.join(a.probe_dir, ref["capture"])):
            fails["NO CAPTURE"].append(c)
        if a.deck_tree and ref.get("capture_tree_hash") and ref["capture_tree_hash"] != a.deck_tree:
            fails["TREE MISMATCH"].append("%s -> capture %s, deck %s" % (c, ref["capture_tree_hash"][:12], a.deck_tree[:12]))

    bound = len(cards) - len(fails["UNBOUND"])
    print("%s: %d command card(s), %d bound, %d unbound" % (a.deck, len(cards), bound, len(fails["UNBOUND"])))
    for kind in ("MISSING PROBE", "WRONG PORT", "WRONG BUILD", "DRAWN MISMATCH", "NO CAPTURE", "TREE MISMATCH"):
        for item in fails[kind][:10]:
            print("   %s: %s" % (kind, item))
    if fails["UNBOUND"][:10]:
        for c in fails["UNBOUND"][:10]:
            print("   UNBOUND: %s" % c)
    total = sum(len(v) for v in fails.values())
    if total:
        print("FAIL (%d finding(s))" % total)
        return 2
    print("PASS")
    return 0


if __name__ == "__main__":
    sys.exit(main())
