#!/usr/bin/env python3
"""Provenance: what an assembly was built from, and whether its record can rebuild it.

Two rules, one module, because they answer one question: can this master be shown to come
from what it claims, and can it be made again.

The takes rule comes from the ep4 lane (`gate_takes.py`). Three changes, each because the
first version refused or passed for a reason other than the rule:

  - inputs are compared by full path and by basename, because an assembly names its inputs
    by name while a manifest may carry a path. A basename that could belong to two lines is
    a refusal, not a match: one consumed file may not satisfy two lines;
  - a malformed manifest is refused with a reason instead of raising KeyError;
  - the record rule reads the value, not the label.

**A value that says the command is not recorded is not a command, however it is
punctuated.** The lane's seventh hole was a value reading "NOT RECORDED for
ep4-master-v3s.wav, known partial: ffmpeg ..." passing as a command, because the test was
equality. The test here normalises first - case, punctuation, hyphenation - and then
matches a token at the start of the value, so "not recorded.", "NOT-RECORDED" and
"unknown" are placeholders too. The lane's fix caught the sentence and not the punctuation.

A record gets two verdicts because there are two questions. REBUILDABLE asks whether a
command is present and is a command. HONEST asks whether the record states what is not true
or not recoverable. A record can be honest and not rebuildable, and that is not a pass.
"""
import json
import os
import re

SECTIONS = [
    ("episode", ["the episode", "episode"]),
    ("tests", ["test", "tests", "testing"]),
    ("cards", ["provenance", "card", "cards"]),
    ("rows", ["row", "rows"]),
    ("channel", ["channel"]),
    ("rules", ["rule", "rules"]),
    ("not_true", ["not true", "not recoverable", "not regenerable"]),
]

# A command that is not a command. Matched at the START of the normalised value, so a
# sentence that begins "not recorded ..." is a placeholder whatever follows it.
PLACEHOLDER_TOKENS = ("not recorded", "not recoverable", "not regenerable", "unknown",
                      "todo", "tbd", "tba", "n a", "na", "none", "pending", "see above")


def _base(path: str) -> str:
    return os.path.basename(str(path).strip().replace("\\", "/"))


def _norm_value(v: str) -> str:
    return re.sub(r"\s+", " ", re.sub(r"[^a-z0-9]+", " ", str(v).lower())).strip()


def is_placeholder(value: str) -> bool:
    """True when a master-command value says nothing a reader could run."""
    low = _norm_value(value)
    if not low:
        return True
    return any(low == t or low.startswith(t + " ") for t in PLACEHOLDER_TOKENS)


def check_takes(takes, consumed, require_all: bool = True):
    """Every consumed input is the winner of its line, and every line has one winner.

    `require_all` is the caller's scope stated out loud: a whole-episode gate expects the
    whole episode's inputs, and a narrower check does not. An uncovered line is a refusal
    under the first and a note under the second.
    """
    reasons, notes = [], []
    if not isinstance(takes, dict):
        return False, ["the takes manifest is not an object of line -> entries"], {}
    if consumed is None:
        return False, ["the manifest names no consumed files, so nothing about the "
                       "assembly was established"], {}
    consumed = [str(c) for c in consumed]
    consumed_names = {_base(c) for c in consumed}

    # one consumed file may not satisfy two lines
    owners: dict[str, list[str]] = {}
    for line in sorted(takes):
        entries = takes[line]
        if not isinstance(entries, list):
            continue
        for e in entries:
            if isinstance(e, dict) and e.get("wav"):
                owners.setdefault(_base(e["wav"]), []).append(line)
    for name in sorted(consumed_names):
        if len(set(owners.get(name, []))) > 1:
            reasons.append(f"the consumed file '{name}' could belong to lines "
                           f"{sorted(set(owners[name]))}: an input name has to identify one "
                           f"line")

    lines = 0
    for line in sorted(takes):
        lines += 1
        entries = takes[line]
        if not isinstance(entries, list) or not entries:
            reasons.append(f"{line}: the manifest carries no entries for this line")
            continue
        bad = [i for i, e in enumerate(entries)
               if not isinstance(e, dict) or not e.get("take") or not e.get("wav")]
        if bad:
            reasons.append(f"{line}: entr{'y' if len(bad) == 1 else 'ies'} "
                           f"{', '.join(str(i) for i in bad)} carries no take or no wav, so "
                           f"the line cannot be judged")
            continue
        superseded = {s for e in entries for s in (e.get("supersedes") or [])}
        unknown = superseded - {e["take"] for e in entries}
        if unknown:
            reasons.append(f"{line}: supersedes names a take that is not on the line "
                           f"{sorted(unknown)}")
            continue
        used = [e for e in entries
                if _base(e["wav"]) in consumed_names or str(e["wav"]) in consumed]
        if not used:
            if require_all:
                reasons.append(f"{line}: the assembly consumed no take of this line")
            else:
                notes.append(f"{line}: not consumed by this assembly")
            continue
        for e in used:
            if e["take"] in superseded:
                reasons.append(f"{line}: assembly used take '{e['take']}' ({e['wav']}), "
                               f"which another take supersedes")
        winners = [e for e in entries if e["take"] not in superseded]
        if len(winners) != 1:
            reasons.append(f"{line}: {len(winners)} takes remain, the line has no single winner")
    return (not reasons), reasons, {"lines": lines, "consumed": len(consumed_names),
                                    "require_all": require_all, "notes": notes}


def split_sections(text: str) -> dict:
    out, cur, buf = {}, None, []
    for line in text.splitlines():
        m = re.match(r"^#{1,6}\s+(.*)$", line)
        if m:
            if cur is not None:
                out[cur] = "\n".join(buf).strip()
            cur, buf = m.group(1).strip().lower(), []
        else:
            buf.append(line)
    if cur is not None:
        out[cur] = "\n".join(buf).strip()
    return out


def _keyword_in(heading: str, keywords) -> bool:
    low = heading.lower()
    for k in keywords:
        if " " in k:
            if k in low:
                return True
        elif re.search(r"\b" + re.escape(k) + r"\b", low):
            return True
    return False


def check_record(text: str) -> dict:
    heads = split_sections(text)
    fails, notes = [], []
    for name, keys in SECTIONS:
        hit = [h for h in heads if _keyword_in(h, keys)]
        if not hit:
            fails.append(f"missing section: {name}")
        elif name == "not_true" and len(heads[hit[0]].strip()) < 40:
            fails.append("section 'not true / not recoverable' is empty or a placeholder")

    def norm(line):
        return re.sub(r"^[-*+]\s+", "", line.strip())

    values = [norm(l).split(":", 1)[1].strip() for l in text.splitlines()
              if norm(l).lower().startswith("master-command:")]
    rebuildable = False
    if not values:
        fails.append("no master-command line: the master cannot be regenerated")
    elif is_placeholder(values[0]):
        notes.append(f"master-command is a placeholder ({values[0][:48]!r}): honest, but "
                     f"not rebuildable")
    else:
        rebuildable = True
    honest = not any(f.startswith("missing section: not_true") or "not true / not" in f
                     for f in fails)
    verdict = ("PASS" if (rebuildable and honest and not fails)
               else ("HONEST-NOT-REBUILDABLE" if (honest and not fails) else "FAIL"))
    return {"rebuildable": rebuildable, "honest": honest, "fails": fails,
            "notes": notes, "verdict": verdict}


def load_manifest(path: str):
    """Accept this module's shape and the shape the ep4 lane shipped."""
    with open(path, encoding="utf-8") as f:
        data = json.load(f)
    if not isinstance(data, dict):
        return None, None, False
    partial = bool(data.get("partial", False))
    if "takes" in data and "consumed" in data:
        return data["takes"], data["consumed"], partial
    if "consumed" in data:
        rest = {k: v for k, v in data.items() if k not in ("consumed", "partial")}
        return rest, data["consumed"], partial
    return data, None, partial


def check(takes_path: str | None, record_path: str | None):
    """Run whichever rule has its input, and say which ran."""
    fails, metrics = [], {"takes": None, "record": None}
    if takes_path:
        try:
            takes, consumed, partial = load_manifest(takes_path)
        except Exception as exc:
            takes, consumed, partial = None, None, False
            fails.append({"check": "provenance", "at": None,
                          "detail": f"the takes manifest could not be read: {exc}",
                          "evidence": takes_path})
        if takes is not None or consumed is not None:
            ok, reasons, m = check_takes(takes, consumed, require_all=not partial)
            metrics["takes"] = m
            for r in reasons:
                fails.append({"check": "provenance", "at": None, "detail": r,
                              "evidence": takes_path})
    if record_path:
        try:
            text = open(record_path, encoding="utf-8", errors="replace").read()
        except Exception as exc:
            text = ""
            fails.append({"check": "provenance", "at": None,
                          "detail": f"the record could not be read: {exc}",
                          "evidence": record_path})
        rec = check_record(text)
        metrics["record"] = {"verdict": rec["verdict"], "rebuildable": rec["rebuildable"],
                             "honest": rec["honest"], "notes": rec["notes"]}
        for f in rec["fails"]:
            fails.append({"check": "provenance", "at": None, "detail": f,
                          "evidence": record_path})
        if rec["verdict"] != "PASS":
            fails.append({"check": "provenance", "at": None,
                          "detail": f"the record is {rec['verdict']}: "
                                    + ("; ".join(rec["notes"]) or "see the reasons above"),
                          "evidence": record_path})
    ran = [n for n in ("takes", "record") if metrics[n] is not None]
    metrics["ran"] = ", ".join(ran) if ran else "nothing"
    metrics["summary"] = ("takes and record checked" if len(ran) == 2 else
                          (f"{ran[0]} checked" if ran else "nothing checked"))
    return (not fails), fails, metrics
