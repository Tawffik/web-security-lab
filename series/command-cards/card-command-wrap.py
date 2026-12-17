#!/usr/bin/env python3
"""Wrap a command card's command to the frame, without changing the text.

The card's command must stay equal to the command that ran, character for character. A wrap is a
layout fact, not a text edit, so this splits only AFTER a space and adds no marker: joining the
lines back together gives the original string exactly, and the assertion below is what proves it.
"""
import json, sys
from PIL import ImageFont

FONT = ImageFont.truetype("/usr/share/fonts/truetype/dejavu/DejaVuSansMono.ttf", 19)
ADV = FONT.getlength("M")                 # 11.4375 px per char at 19px
USABLE = 1280 - 64 - 64 - 18 - 18         # frame - stage margins - term padding = 1116 px
PROMPT = "$ "                             # drawn on the first line, amber
INDENT = "  "                             # hanging indent on continuations, visual only

def fits(n): return n * ADV <= USABLE

def wrap(cmd):
    first = int(USABLE // ADV) - len(PROMPT)
    cont = int(USABLE // ADV) - len(INDENT)
    lines, cur, cap = [], "", first
    rest = cmd
    while rest:
        if len(rest) <= cap:
            lines.append(cur + rest); rest = ""
            break
        cut = rest.rfind(" ", 0, cap + 1)
        if cut <= 0:
            cut = cap
        else:
            cut += 1                      # keep the space on the end of the line
        lines.append(cur + rest[:cut])
        rest = rest[cut:]
        cur, cap = INDENT, cont
    return lines

def check(cmd, lines):
    joined = "".join(l[len(INDENT):] if i else l for i, l in enumerate(lines))
    assert joined == cmd, (joined, cmd)
    return joined == cmd

def load(p, key):
    d = json.load(open(p))
    return [g["command"] for g in d["generated"]] if key == "gen" else d

if __name__ == "__main__":
    s7 = [g["command"] for g in json.load(open("/tmp/wsl/series/command-cards/records/s7-cards-17dec.json"))["generated"]]
    s5b = [g["command"] for g in json.load(open("/tmp/wsl/series/command-cards/records/s5b-cards-17dec.json"))["generated"]]
    allc = s7 + s5b
    rows = []
    for c in allc:
        L = wrap(c)
        rows.append({"chars": len(c), "px": round(FONT.getlength(c), 1), "lines": len(L), "cmd": c, "wrapped": L})
    rows.sort(key=lambda r: -r["chars"])
    print("usable width", USABLE, "px; chars per first line", int(USABLE // ADV) - 2, "; per continuation", int(USABLE // ADV) - 2)
    print("commands:", len(allc), "one line:", sum(1 for r in rows if r["lines"] == 1),
          "two:", sum(1 for r in rows if r["lines"] == 2), "three+:", sum(1 for r in rows if r["lines"] >= 3))
    for r in rows[:5]:
        print(f'  worst {r["chars"]:3d} chars {r["px"]:7.1f} px -> {r["lines"]} lines')
    json.dump(rows, open("/tmp/cardlayout/wrap-table.json", "w"), indent=1)
    # assertion over every command, not a sample
    bad = [r["cmd"] for r in rows if not check(r["cmd"], r["wrapped"])]
    print("join-reproduces-command:", "ALL", len(rows), "ok" if not bad else f"FAILED {len(bad)}")
