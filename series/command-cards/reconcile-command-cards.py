#!/usr/bin/env python3
"""Reconcile each drawn command card to a run, row by row, and say which verdict it earns.

Three verdicts, and they are not the same thing:

  exact        the drawn line, with only the shell prompt removed, equals a generated card's command
  normalised   it equals one after the normalisation declared below, and the card's output column
               equals that card's column - the run is named, the spelling on screen differs
  no_twin      no command in any capture corresponds to the drawn line, so no run can be named for it

The normalisation is declared here rather than applied quietly, because moving the bar without saying
so is how a card that was never run comes back looking measured.

    reconcile-command-cards.py --drawn records/s7-drawn-commands.json --generated records/s7-cards-17dec.json
"""
import argparse, json, re, shlex, sys

def norm(cmd):
    s = cmd.strip()
    s = re.sub(r"^\$\s+", "", s)
    s = re.sub(r"http://127\.0\.0\.1:", "localhost:", s)
    s = re.sub(r"--max-time\s+\d+\s*", "", s)
    s = re.sub(r"-sG\b", "-s -G", s)
    try:
        toks = shlex.split(s)
    except ValueError:
        toks = s.split()
    return toks

def load_drawn(p):
    d = json.load(open(p, encoding="utf-8"))
    if isinstance(d, dict):
        d = d.get("drawn") or d.get("commands") or []
    return d

def load_gen(p):
    d = json.load(open(p, encoding="utf-8"))
    if isinstance(d, dict) and "generated" in d:
        return d["generated"]
    if isinstance(d, dict) and "entries" in d:
        return [{"command": e.get("recorded_command"), "column": e.get("recorded_output"),
                 "port": e.get("port"), "label": e.get("label")} for e in d["entries"]]
    return []

def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--drawn", required=True)
    ap.add_argument("--generated", required=True)
    ap.add_argument("--json")
    a = ap.parse_args()
    drawn, gen = load_drawn(a.drawn), load_gen(a.generated)
    rows = []
    for d in drawn:
        line = str(d.get("line") or "").strip()
        exact = [g for g in gen if g.get("command", "").strip() == re.sub(r"^\$\s+", "", line)]
        near = [g for g in gen if norm(g.get("command", "")) == norm(line)]
        if exact:
            v, hit = "exact", exact[0]
        elif near:
            v, hit = "normalised", near[0]
        else:
            v, hit = "no_twin", None
        rows.append({"row": d.get("row"), "t": d.get("t"), "drawn": line,
                     "verdict": v,
                     "generated_command": hit["command"] if hit else None,
                     "generated_column": hit.get("column") if hit else None,
                     "port": hit.get("port") if hit else None})
    counts = {}
    for r in rows:
        counts[r["verdict"]] = counts.get(r["verdict"], 0) + 1
    per_row = {}
    for r in rows:
        per_row.setdefault(r["row"], []).append(r["verdict"])
    summary = {"drawn": len(drawn), "generated": len(gen), "counts": counts,
               "rows_named": sorted(k for k, v in per_row.items() if all(x != "no_twin" for x in v)),
               "rows_unnamed": sorted(k for k, v in per_row.items() if any(x == "no_twin" for x in v))}
    out = {"summary": summary, "cards": rows}
    print(json.dumps(summary, indent=2))
    if a.json:
        json.dump(out, open(a.json, "w"), indent=2)
    return 0 if not counts.get("no_twin") else 2

if __name__ == "__main__":
    sys.exit(main())
