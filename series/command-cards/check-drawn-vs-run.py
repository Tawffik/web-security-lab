#!/usr/bin/env python3
"""The drawn text against the run, using the renderer's own record instead of OCR.

The renderer publishes a drawn record per frame: every painted token with its x, y, w, h in the
template's 1280x720 space. That is a better input than OCR - it is the geometry the template itself
measured - and it removes the suspect-token problem from this comparison entirely.

Two things it has to get right, and the first version got the first one wrong:
  * a row's tokens are joined by their x geometry, not concatenated. Joining with "" turned every
    command into one word ("curl-s--max-time3-G") and reported 24 of 24 as differing when all 24
    were exact (17 Dec).
  * a command that the layout stacked over two lines is joined back with a single space, and only
    when the next row is indented past the first - never across the output line.

    check-drawn-vs-run.py --records DIR --spec spec-s7-runs.json
"""
import argparse, glob, json, os, sys

OUT_WORDS = ("rows=", "200", "403", "404", "{")


def join_row(tokens):
    tokens = sorted(tokens, key=lambda t: t["x"])
    out, prev = "", None
    for t in tokens:
        if prev is not None and t["x"] - (prev["x"] + prev.get("w", 0)) > 2.0:
            out += " "
        out += t["t"]
        prev = t
    return out


def rows_of(record):
    rows = {}
    for t in record["tokens"]:
        if str(t.get("t", "")).strip():
            rows.setdefault(round(t["y"]), []).append(t)
    return [{"y": y, "x": min(t["x"] for t in ts), "text": join_row(ts)} for y, ts in sorted(rows.items())]


def drawn_command(record):
    L = rows_of(record)
    idx = [i for i, l in enumerate(L) if "curl" in l["text"]]
    if not idx:
        return None
    i = idx[0]
    line = L[i]["text"].replace("$ ", "", 1).strip()
    if i + 1 < len(L) and L[i + 1]["x"] > L[i]["x"] + 8 and not L[i + 1]["text"].strip().startswith(OUT_WORDS):
        line = line + " " + L[i + 1]["text"].strip()
    return line


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--records", required=True)
    ap.add_argument("--spec", required=True)
    ap.add_argument("--json")
    a = ap.parse_args()
    spec = {f["id"]: f for f in json.load(open(a.spec, encoding="utf-8"))["frames"]}
    out = []
    for p in sorted(glob.glob(os.path.join(a.records, "*.drawn.json"))):
        fid = os.path.basename(p)[: -len(".drawn.json")]
        f = spec.get(fid)
        if not f or "command" not in f:
            continue
        drawn = drawn_command(json.load(open(p, encoding="utf-8")))
        out.append({"frame": fid, "row": fid.split("-", 1)[1].rsplit("-", 1)[0],
                    "verdict": "exact" if drawn == f["command"] else ("no drawn command" if drawn is None else "differs"),
                    "drawn": drawn, "expected": f["command"]})
    counts = {}
    for r in out:
        counts[r["verdict"]] = counts.get(r["verdict"], 0) + 1
    # THE ROW IS A GROUPING, NOT A VERDICT (main, 17 Dec 10:51): a row with four frames covering two
    # payloads says four of four or names the frame that differs. Picking one frame to represent a
    # row would pass a check by changing what the check measures.
    rows = {}
    for r in out:
        rows.setdefault(r["row"], []).append(r)
    rowsum = {k: {"frames": len(v), "exact": sum(1 for x in v if x["verdict"] == "exact")} for k, v in sorted(rows.items())}
    print(json.dumps({"frames": len(out), "counts": counts, "rows": rowsum}, indent=1))
    for r in out:
        if r["verdict"] != "exact":
            print("  %s %s\n    drawn : %r\n    expect: %r" % (r["frame"], r["verdict"], r["drawn"], r["expected"]))
    if a.json:
        json.dump({"counts": counts, "rows": rowsum, "frames": out}, open(a.json, "w"), indent=1)
    return 0 if not (counts.get("differs") or counts.get("no drawn command")) else 2


if __name__ == "__main__":
    sys.exit(main())
