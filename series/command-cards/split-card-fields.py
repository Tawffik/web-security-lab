#!/usr/bin/env python3
"""Split a card frame's command and output out of its headline into their own fields.

The headline was carrying three things in one prose string: the frame's title, the command, and the
run's output. This splits them, and where the frame's declared port and term match a run, the command
field is the probe's own command with that run's values - not the shortened form that was typed into
the headline. A frame whose declared values match no run keeps its title and gets no command field.

    split-card-fields.py --spec spec-s7.json --cards s7-cards-17dec.json --out spec-s7-runs.json
"""
import argparse, json, re

TERM = re.compile(r"--data-urlencode\s+(?:'([^']*)'|\"([^\"]*)\"|(\S+))")
PORT = re.compile(r"localhost:(\d+)")

def split_frame(f, index):
    h = f.get("headline", "")
    title, _, _rest = h.partition(" curl ")
    m_t, m_p = TERM.search(h), PORT.search(h)
    out = {"id": f["id"], "title": title.strip()}
    if m_t and m_p:
        raw = next(g for g in m_t.groups() if g is not None)
        term = raw[2:] if raw.startswith("q=") else raw
        key = (int(m_p.group(1)), term)
        card = index.get(key)
        if card:
            out.update({"command": card["command"], "output": card["column"],
                        "run": {"port": card["port"], "build": card["build"], "term": term},
                        "replaces": {"typed_in_headline": h[len(title):].strip()}})
            return out
        out["no_run"] = {"port": int(m_p.group(1)), "term": term,
                         "why": "no run in the capture for this port and term"}
        return out
    if " curl " in h and m_p:
        # the access-control section: no term, so it is matched on its path and whose jar it used
        port = int(m_p.group(1))
        if "/api/admin/users" in h:
            label = "alice admin" if "alice" in h else ("bob admin" if "bob" in h else None)
        elif "/api/orders/1001" in h:
            label = "bob order 1001"
        else:
            label = None
        card = index.get((port, label)) if label else None
        if card:
            named = [b for b in ("vuln", "naive", "fixed") if re.search(r"\b%s\b" % b, h)]
            if named and card.get("build") and named[0] != card.get("build"):
                # the frame names a build and the port it draws belongs to another one: that is a
                # defect in the card, not something to substitute around
                out["conflict"] = {"names_build": named[0], "port": port,
                                   "port_is": card.get("build"),
                                   "why": "the card's title names one build and its command draws another"}
                return out
            out.update({"command": card["command"], "output": card["column"],
                        "run": {"port": port, "build": card["build"], "label": label},
                        "replaces": {"typed_in_headline": h[len(title):].strip()}})
            return out
        out["no_run"] = {"port": port, "label": label, "why": "no run for this path on this port"}
        return out
    if " curl " in h:
        out["no_run"] = {"why": "a command with no q= term and no known path"}
        return out
    out["plain"] = True
    return out

def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--spec", required=True); ap.add_argument("--cards", required=True)
    ap.add_argument("--out", required=True)
    a = ap.parse_args()
    spec = json.load(open(a.spec, encoding="utf-8"))
    cards = json.load(open(a.cards, encoding="utf-8"))["generated"]
    index = {(c["port"], (c.get("term") or "").strip()): c for c in cards if c.get("term")}
    for c in cards:
        if c.get("label") in ("alice admin", "bob admin", "bob order 1001"):
            index[(c["port"], c["label"])] = c
    frames = [split_frame(f, index) for f in spec["frames"]]
    n_run = sum(1 for f in frames if "command" in f)
    n_no = sum(1 for f in frames if "no_run" in f)
    n_conf = sum(1 for f in frames if "conflict" in f)
    doc = {"schema": "card-frames/2", "source_spec": a.spec, "cards": a.cards,
           "frames": frames,
           "counts": {"frames": len(frames), "with_a_run": n_run, "without_a_run": n_no, "build_conflicts": n_conf,
                      "plain": len(frames) - n_run - n_no}}
    json.dump(doc, open(a.out, "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    print(json.dumps(doc["counts"], indent=1))
    for f in frames:
        if "conflict" in f:
            print("  CONFLICT:", f["id"], f["conflict"])
    for f in frames:
        if "no_run" in f:
            print("  no run:", f["id"], f["no_run"].get("term") or f["no_run"].get("why"))

if __name__ == "__main__":
    main()
