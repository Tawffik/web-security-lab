#!/usr/bin/env python3
"""The binding check: every command card must declare which run it shows.

The third join key. A deck that does not say which probe run a command card shows cannot have
that card checked against anything, and a card with no binding can drift while every other check
still passes - which is how 32 cards drifted today.

    check-bindings.py --deck s7 --frames frames-s7-deck.json --bindings bindings-s7.json

Binding file, schema `command-bindings/1`:

    {"schema": "command-bindings/1",
     "deck": "s7",
     "entries": {"s7-s7-b9-14": {"probe": "probe-s7.sh", "label": "lamp quote", "port": 3813,
                                  "capture": "s7-capture-15dec.txt"}}}

Every command card in the deck must appear as a key. A card with no entry FAILS; a card bound to a
probe that does not exist FAILS; a binding that names no capture is reported as UNBOUND-OUTPUT and
is not a pass.

Verdicts: PASS every command card bound to an existing probe, FAIL otherwise,
NOT_MEASURED the deck draws no command card at all (which is a property, not a pass).
Exit: 0 pass, 2 fail, 3 not measured.
"""
import argparse, json, os, sys
from collections import defaultdict

COMMAND_PREFIXES = ("$ curl", "$ wget", "curl ", "wget ")


def drawn_lines(frame):
    """The drawn text of a frame, from the renderer's own tokens."""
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


def command_cards(frames, ocr_dir=None):
    """Every frame whose drawn text carries a command line, from tokens or from OCR."""
    cards = []
    for f in frames:
        lines = drawn_lines(f)
        if not lines and ocr_dir:
            fid = f.get("id", "")
            cands = [os.path.join(ocr_dir, fid + ".png"),
                     os.path.join(ocr_dir, fid.replace("-" + fid.split("-")[0] + "-", "-", 1).lstrip("-") + ".png")]
            p = next((c for c in cands if os.path.exists(c)), None)
            if p:
                import subprocess
                lines = subprocess.run(["tesseract", p, "stdout", "-l", "eng+ara", "--psm", "6",
                                        "--tessdata-dir", "/downloads/tessdata"],
                                       capture_output=True, text=True).stdout.splitlines()
        for ln in lines:
            if ln.strip().startswith(COMMAND_PREFIXES) or "curl " in ln or "wget " in ln:
                cards.append(f.get("id"))
                break
    return cards


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--deck", required=True)
    ap.add_argument("--frames", required=True)
    ap.add_argument("--bindings")
    ap.add_argument("--ocr-dir")
    ap.add_argument("--drawn", help="a file of drawn commands with row ids, for decks whose payload carries no tokens")
    a = ap.parse_args()

    frames = json.load(open(a.frames, encoding="utf-8"))["frames"]
    if a.drawn:
        d = json.load(open(a.drawn, encoding="utf-8"))
        items = d.get("drawn") if isinstance(d, dict) else d
        cards = sorted({str(x.get("row") or x.get("frame") or x.get("id")) for x in items if (x.get("row") or x.get("frame") or x.get("id"))})
    else:
        cards = command_cards(frames, a.ocr_dir)
    if not cards:
        print("NOT_MEASURED: %s draws no command card on any of its %d frames" % (a.deck, len(frames)))
        return 3

    entries = {}
    if a.bindings and os.path.exists(a.bindings):
        entries = (json.load(open(a.bindings, encoding="utf-8")) or {}).get("entries") or {}

    unbound = [c for c in cards if c not in entries]
    bad_probe, unbound_output = [], []
    for c, ref in entries.items():
        if c not in cards:
            continue
        probe = ref.get("probe")
        if not probe or not os.path.exists(probe):
            bad_probe.append((c, probe))
        if not ref.get("capture"):
            unbound_output.append(c)

    print("%s: %d command card(s), %d bound, %d unbound, %d to a missing probe, %d with no capture"
          % (a.deck, len(cards), len(cards) - len(unbound), len(unbound), len(bad_probe), len(unbound_output)))
    for c in unbound[:10]:
        print("   UNBOUND: %s" % c)
    for c, p in bad_probe[:5]:
        print("   MISSING PROBE: %s -> %s" % (c, p))
    if unbound or bad_probe or unbound_output:
        print("FAIL")
        return 2
    print("PASS")
    return 0


if __name__ == "__main__":
    sys.exit(main())
