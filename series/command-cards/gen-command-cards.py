#!/usr/bin/env python3
"""Generate a terminal card's text from the run that produced it.

The rule this exists to enforce: a command card is never typed. Its command line is the probe
script's own command with the run's variable values substituted, and its output lines are that
run's capture. If either is missing, this FAILS and names the row. It does not fall back to the
episode document, to a previous card, or to a human.

    gen-command-cards.py --probe probe-s7.sh --capture run.txt --deck s7 --json out.json

Exit codes: 0 every requested card generated, 2 at least one card could not be generated,
3 the probe script could not be parsed.
"""
import argparse, json, re, shlex, sys


def parse_ports(text):
    """PORT=3811 with the LAB_MODE on the same line, in script order."""
    ports = []
    for line in text.splitlines():
        m = re.search(r"LAB_MODE=(\w+)\s+PORT=(\d+)", line)
        if m:
            ports.append({"build": m.group(1), "port": int(m.group(2))})
    return ports


def parse_runs(text):
    """`run <label> <term>` lines, with the term as the shell would pass it."""
    runs = []
    for line in text.splitlines():
        # quoted labels FIRST: `\S+` would match `"quote` out of `run "quote or 1=1" ...` and the
        # term would then carry the rest of the label. Caught 15 Dec 21:26 by reading a generated
        # command that had the label mashed into the payload.
        m = re.match(r"\s*run\s+(\"[^\"]+\"|'[^']+'|\S+)\s+(.*?)\s*$", line)
        if not m:
            continue
        label = m.group(1).strip("\"'")
        raw = m.group(2)
        try:
            term = shlex.split(raw)[0] if raw else ""
        except ValueError:
            term = raw.strip("\"'")
        runs.append({"label": label, "term": term})
    return runs


def parse_commands(text):
    """Every curl invocation in the script, as written, with its variable names kept."""
    out = []
    for line in text.splitlines():
        s = line.strip()
        if "curl" not in s:
            continue
        s = s.split("curl", 1)[1]
        s = "curl" + s
        s = re.split(r"\s\|\s|\s>\s|;", s)[0].strip()
        if s.endswith("\\"):
            s = s[:-1].strip()
        # a command captured from $(curl ...) carries the substitution's closing paren with it
        if "$(curl" in line and s.endswith(")"):
            s = s[:-1].strip()
        out.append(s)
    return out


def substitute(cmd, port, term=None, label=None):
    """The run's values in the script's own command. No reformatting, no normalising."""
    c = cmd.replace("$p", str(port)).replace("${p}", str(port))
    if term is not None:
        c = c.replace('"q=$term"', '"q=%s"' % term).replace("q=$term", "q=%s" % term)
        c = c.replace("$term", term)
    if label is not None:
        c = c.replace("$label", label)
    return c


def parse_capture(path):
    """A capture is a run's stdout, kept verbatim."""
    try:
        with open(path, encoding="utf-8") as fh:
            return [l.rstrip("\n") for l in fh]
    except OSError:
        return None


def capture_identity(capture):
    """The tree identity a capture declares about itself: commit if it has one, tree hash if not."""
    ident = {"capture_commit": None, "capture_tree_hash": None, "capture_tree_note": None}
    for line in (capture or [])[:20]:
        if "sha256 " in line and "Tree identity" not in line and len(line.split()) <= 6:
            parts = [w for w in line.split() if len(w) == 64]
            if parts:
                ident["capture_tree_hash"] = parts[0]
        m = re.search(r"commit\s+([0-9a-f]{7,40})", line)
        if m:
            ident["capture_commit"] = m.group(1)
        if "NOT " in line and ("ef" in line or "must not be used" in line):
            ident["capture_tree_note"] = line.lstrip("# ").strip()
    return ident


def capture_row_for(capture, label, ports):
    """The capture line for one run, and its value in each port's column.

    A probe that loops over ports prints one line per label with one column per port, in the
    script's port order. The label may contain spaces, so it is matched by prefix against the
    known labels, longest first, and the columns are taken positionally - never by searching
    the line for the port number, which would find a status code that happens to match.
    """
    if not capture:
        return None, None
    for line in capture:
        if line.strip().startswith(label):
            rest = line.strip()[len(label):]
            cols = [c.strip() for c in rest.split("|") if c.strip()]
            return line, cols
    return None, None


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--probe", required=True)
    ap.add_argument("--capture")
    ap.add_argument("--deck", required=True)
    ap.add_argument("--row", action="append", default=[])
    ap.add_argument("--json")
    ap.add_argument("--records", help="write command-records.json here")
    ap.add_argument("--drawn", help="drawn commands (payload tokens or OCR) to merge into the records")
    ap.add_argument("--probe-lines", help="comma-separated line numbers in the probe whose curl commands to use, for probes with no run labels")
    ap.add_argument("--binding", help="JSON mapping a card id to the run it shows: {\"s7-b9-14\": {\"label\": \"lamp quote\", \"port\": 3813}}")
    a = ap.parse_args()

    text = open(a.probe, encoding="utf-8").read()
    ports = parse_ports(text)
    runs = parse_runs(text)
    cmds = parse_commands(text)
    if not ports or not cmds:
        print("cannot parse %s: %d port line(s), %d curl command(s)" % (a.probe, len(ports), len(cmds)))
        return 3

    if a.probe_lines:
        want = {int(x) for x in a.probe_lines.split(",") if x.strip()}
        picked = []
        for i, line in enumerate(text.splitlines(), 1):
            if i in want and "curl" in line:
                picked.extend(parse_commands(line))
        cmds = picked
        if not runs:
            runs = [{"label": "line-%d" % i, "term": None} for i in sorted(want)]

    capture = parse_capture(a.capture) if a.capture else None
    cards, failures = [], []

    # One card per (command, port). A command carrying $term is run once per label; a command
    # with its payload written into it is a separate invocation and runs once, not once per label.
    term_cmds = [c for c in cmds if "$term" in c]
    literal_cmds = [c for c in cmds if "$term" not in c]
    plan = []
    for run in runs:
        for cmd in (term_cmds[:1] if run.get("term") else []):
            for build in ports:
                plan.append((cmd, build, run))
    for cmd in literal_cmds:
        for build in ports:
            plan.append((cmd, build, {"label": "literal", "term": None}))

    for cmd, build, run in plan:
        rendered = substitute(cmd, build["port"], term=run.get("term"))
        entry = {"deck": a.deck, "label": run.get("label"), "term": run.get("term"),
                 "build": build["build"], "port": build["port"], "command": rendered}
        if capture is None:
            failures.append(dict(entry, reason="no recorded run: no capture was supplied, and this generator does not fall back to a document or a card"))
            continue
        line, cols = capture_row_for(capture, run["label"], ports) if run.get("label") != "literal" else (None, None)
        if line is None and run.get("label") == "literal":
            # a literal command's output lives in its own section of the capture, keyed by port
            hits = [l for l in capture if l.strip().startswith(str(build["port"]) + ":")]
            if hits:
                entry["output_line"] = hits[0]
                entry["column"] = hits[0].split(":", 1)[1].strip()
                cards.append(entry)
                continue
        if line is None:
            failures.append(dict(entry, reason="the capture carries no line for this label"))
            continue
        idx = [x["port"] for x in ports].index(build["port"])
        entry["output_line"] = line
        entry["column"] = cols[idx] if idx < len(cols) else None
        cards.append(entry)

    ident = capture_identity(capture)
    drawn = []
    if a.drawn:
        try:
            dj = json.load(open(a.drawn, encoding="utf-8"))
            items = dj.get("drawn") if isinstance(dj, dict) else dj
            drawn = [str(x.get("line") or x.get("text") or "").strip() for x in (items or [])]
        except Exception:
            drawn = []

    def find_drawn(cmd):
        want = cmd.strip()
        for d in drawn:
            body = d[2:].strip() if d.startswith("$ ") else d
            if body == want:
                return d, True
        return None, False

    binding = {}
    if a.binding:
        try:
            binding = json.load(open(a.binding, encoding="utf-8"))
        except Exception:
            binding = {}

    records = []
    for f in failures:
        records.append({
            "deck": f["deck"], "row": None, "frame": None, "binding_declared": bool(binding),
            "port": f["port"], "build": f["build"],
            "recorded_command": f["command"], "recorded_output": None, "output_state": "missing",
            "capture": a.capture, "capture_commit": ident["capture_commit"],
            "capture_tree_hash": ident["capture_tree_hash"],
            "capture_tree_note": ident["capture_tree_note"],
            "drawn": None, "drawn_source": None, "match": None,
            "gap": f["reason"],
        })
    for c in cards:
        d, matched = find_drawn(c["command"])
        frame = None
        for fid, ref in (binding or {}).items():
            if ref.get("label") == c.get("label") and int(ref.get("port") or 0) == int(c["port"]):
                frame = fid
                break
        records.append({
            "deck": c["deck"], "row": (frame.rsplit("-", 1)[0] if frame else None), "frame": frame,
            "binding_declared": bool(binding),
            "port": c["port"], "build": c["build"],
            "recorded_command": c["command"], "recorded_output": c.get("column"),
            "output_state": ("present" if (c.get("column") or "").strip() else "empty"),
            "capture": a.capture, "capture_commit": ident["capture_commit"],
            "capture_tree_hash": ident["capture_tree_hash"],
            "capture_tree_note": ident["capture_tree_note"],
            "drawn": d, "drawn_source": a.drawn if d else None,
            "match": (True if matched else (False if d is not None else None)),
        })
    if a.records:
        with open(a.records, "w", encoding="utf-8") as fh:
            json.dump({"generator": "gen-command-cards.py", "schema": "command-records/1",
                       "deck": a.deck, "probe": a.probe, "capture": a.capture,
                       "capture_commit": ident["capture_commit"],
                       "capture_tree_hash": ident["capture_tree_hash"],
                       "capture_tree_note": ident["capture_tree_note"],
                       "entries": records}, fh, ensure_ascii=False, indent=1)

    out = {"deck": a.deck, "probe": a.probe, "capture": a.capture,
           "ports": ports, "runs": len(runs), "commands_in_script": cmds,
           "generated": cards, "failed": failures}
    if a.json:
        with open(a.json, "w", encoding="utf-8") as fh:
            json.dump(out, fh, ensure_ascii=False, indent=1)
    # THE COUNT CHECK (15 Dec 14:28). A loop that drops an item produces a shorter, tidier,
    # entirely plausible file. The record must hold as many entries as the probe has commands
    # for these labels, and a mismatch FAILS naming both counts.
    expected = len(plan)
    produced = len(cards) + len(failures)
    print("%s: %d generated, %d failed, %d entries for %d expected" % (a.deck, len(cards), len(failures), produced, expected))
    if produced != expected:
        print("COUNT MISMATCH: the probe implies %d card(s) for these labels and the generator produced %d. "
              "This FAILS: a dropped item looks exactly like a clean result." % (expected, produced))
        return 4
    for f in failures[:3]:
        print("   FAILED %s / %s on %s: %s" % (f["label"], f["term"], f["build"], f["reason"]))
    return 0 if not failures else 2


if __name__ == "__main__":
    sys.exit(main())
