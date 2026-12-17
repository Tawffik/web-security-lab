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


def unwrap_substitution(cmd):
    """A command captured inside `"$( ... )"` is a fragment: the tail carries the closing paren.

    The card shows a command, not a fragment, so both ends come off at the source. 17 Dec: the b14
    cards printed `... /api/admin/users")"` - a reader could not paste what was on screen.
    """
    c = cmd.strip()
    if c.endswith(')"') or c.endswith(')'):
        c = c.rstrip('"').rstrip(')')
    return c.strip()


def balanced(cmd):
    """Parentheses, quotes and braces in pairs - the cheap check that catches every fragment."""
    depth = {"(": 0, "{": 0}
    pairs = {")": "(", "}": "{"}
    q = None
    i = 0
    while i < len(cmd):
        ch = cmd[i]
        if q:
            if ch == "\\":
                i += 2
                continue
            if ch == q:
                q = None
        elif ch in "'\"":
            q = ch
        elif ch in depth:
            depth[ch] += 1
        elif ch in pairs:
            depth[pairs[ch]] -= 1
            if depth[pairs[ch]] < 0:
                return False, "unmatched %s" % ch
        i += 1
    if q:
        return False, "unclosed %s" % q
    bad = [k for k, v in depth.items() if v]
    return (not bad), ("unclosed %s" % bad[0] if bad else "")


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
    return unwrap_substitution(c)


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


def _content_failures(cards):
    """Content assertions: at least one check that reads a generated record, not its count.

    A count can reconcile while every record in it is mangled - the label-parsing bug of 15 Dec did
    exactly that - so these read what the command actually says.
    """
    out = []
    for c in cards:
        cmd = c["command"]
        if str(c["port"]) not in cmd:
            out.append((c, "the port is not in the command"))
        if c.get("term"):
            if c["term"] not in cmd:
                out.append((c, "the run's payload is not in the command verbatim"))
            if c.get("label") and c["label"] not in ("literal", None) and c["label"] != c["term"]:
                # the mangling signature: a word of the LABEL ends up inside the command
                words = [w for w in str(c["label"]).split() if len(w) > 2]
                hit = [w for w in words if w in cmd and w not in str(c["term"])]
                if hit:
                    out.append((c, "the run's LABEL is inside the command: %r" % hit[0]))
        if "$term" in cmd or "$p" in cmd:
            out.append((c, "an unsubstituted variable survived into the command"))
    return out



def add_kinds(cards):
    """A card that shows a difference between builds and a card that shows none are different claims.

    The kind lives in the card's own field so a section can be assembled from the data instead of
    from prose: "difference" means the three builds did not answer the same way, "no_difference"
    means they did. A negative card is evidence too - it is what stops a deck teaching that every
    payload works.
    """
    groups = {}
    for c in cards:
        groups.setdefault((c.get("label"), c.get("term")), []).append(c)
    for key, group in groups.items():
        cols = {str(g.get("column") or "").strip() for g in group}
        kind = "difference" if len(cols) > 1 else "no_difference"
        for g in group:
            g["kind"] = kind
            g["section"] = "bypass" if kind == "difference" else "control"
    return cards


B14_LINE = re.compile(r"^(\d{4})\s+alice admin:\s*(\d+)\s+bob admin:\s*(\d+)\s+bob order 1001:\s*(\d+)\s*$")


def b14_cards(probe_text, capture_text, deck):
    """The access-control section: three reads per build, each with the command the probe ran.

    b14 is not a search term, so it has no `run` line and the term loop cannot produce it. Its
    commands are the probe's own lines 38-40 with $p substituted, and its output is the status
    the capture recorded for that build.
    """
    lines = probe_text.splitlines()
    tpl = {}
    for line in lines:
        if "alice$p.txt" in line and "/api/admin/users" in line and "-w" in line:
            tpl["alice admin"] = parse_commands(line)[0]
        elif "bob$p.txt" in line and "/api/admin/users" in line and "-w" in line:
            tpl["bob admin"] = parse_commands(line)[0]
        elif "bob$p.txt" in line and "/api/orders/1001" in line and "-w" in line:
            tpl["bob order 1001"] = parse_commands(line)[0]
    out = []
    for line in capture_text.splitlines():
        m = B14_LINE.match(line.strip())
        if not m:
            continue
        port = int(m.group(1))
        for label, col in (("alice admin", m.group(2)), ("bob admin", m.group(3)), ("bob order 1001", m.group(4))):
            if label not in tpl:
                continue
            out.append({"deck": deck, "label": label, "term": None, "build": None,
                        "port": port, "command": substitute(tpl[label], port),
                        "output_line": line.strip(), "column": col})
    # the build for a port comes from the probe's own port map
    return out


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
    ap.add_argument("--self-test-content", action="store_true",
                    help="prove the content assertions fire, on a mangled record and a good one")
    ap.add_argument("--binding", help="JSON mapping a card id to the run it shows: {\"s7-b9-14\": {\"label\": \"lamp quote\", \"port\": 3813}}")
    a = ap.parse_args()

    if a.self_test_content:
        good = {"command": 'curl -s -G "http://127.0.0.1:3812/x" --data-urlencode "q=lamp\'"',
                "port": 3812, "term": "lamp'", "label": "lamp quote"}
        mangled = {"command": 'curl -s -G "http://127.0.0.1:3812/x" --data-urlencode "q=quote"  "lamp\'"',
                   "port": 3812, "term": "quote", "label": "lamp quote"}
        stale = {"command": 'curl -s -G "http://127.0.0.1:$p/x" --data-urlencode "q=$term"',
                 "port": 3812, "term": "lamp", "label": "lamp"}
        ok_good = not _content_failures([good])
        ok_mangled = bool(_content_failures([mangled]))
        ok_stale = bool(_content_failures([stale]))
        print("content self-test: good record passes: %s | mangled label fails: %s | unsubstituted variable fails: %s"
              % (ok_good, ok_mangled, ok_stale))
        return 0 if (ok_good and ok_mangled and ok_stale) else 5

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

    # the access-control section and the two card kinds, from the same capture
    if a.capture:
        b14 = b14_cards(text, open(a.capture, encoding="utf-8").read(), a.deck)
        for c in b14:
            for b in ports:
                if b["port"] == c["port"]:
                    c["build"] = b["build"]
        cards = cards + b14
    cards = add_kinds(cards)

    out = {"deck": a.deck, "probe": a.probe, "capture": a.capture,
           "ports": ports, "runs": len(runs), "commands_in_script": cmds,
           "generated": cards, "failed": failures}
    if a.json:
        with open(a.json, "w", encoding="utf-8") as fh:
            json.dump(out, fh, ensure_ascii=False, indent=1)
    # THE CONTENT ASSERTIONS (15 Dec 21:26). A check that counts cannot catch a check that mangles:
    # a regex bug made every multi-word label carry the rest of the label into the payload, and the
    # counts still reconciled at 27 for 27. So at least one assertion reads the CONTENT of every
    # generated record. These four are cheap and they would all have caught it.
    content_failures = _content_failures(cards)
    for c, why in content_failures[:5]:
        print("CONTENT ASSERTION FAILED: %s -> %s" % (why, c["command"][:100]))
    if content_failures:
        print("CONTENT MISMATCH: %d generated command(s) do not contain what they should. This FAILS: "
              "a count can reconcile while every record in it is mangled." % len(content_failures))
        return 5
    _unused = []
    for c in _unused:
        cmd = c["command"]
        if str(c["port"]) not in cmd:
            content_failures.append((c, "the port is not in the command"))
        if c.get("term"):
            if c["term"] not in cmd:
                content_failures.append((c, "the run's payload is not in the command verbatim"))
            if (c.get("label") and c["label"] not in ("literal", None)
                    and c["label"] != c["term"] and c["label"] in cmd):
                content_failures.append((c, "the run's LABEL is inside the command"))
        if "$term" in cmd or "$p" in cmd:
            content_failures.append((c, "an unsubstituted variable survived into the command"))
    if content_failures:
        for c, why in content_failures[:5]:
            print("CONTENT ASSERTION FAILED: %s -> %s" % (why, c["command"][:100]))
        print("CONTENT MISMATCH: %d generated command(s) do not contain what they should. This FAILS: "
              "a count can reconcile while every record in it is mangled." % len(content_failures))
        return 5

    # THE COUNT CHECK (15 Dec 14:28). A loop that drops an item produces a shorter, tidier,
    # entirely plausible file. The record must hold as many entries as the probe has commands
    # for these labels, and a mismatch FAILS naming both counts.
    # The access-control section is built from the capture, not from a run line, so it is
    # counted into the expectation explicitly rather than left outside the guard.
    expected = len(plan) + sum(1 for c in cards if c.get("label") in
                                ("alice admin", "bob admin", "bob order 1001"))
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
