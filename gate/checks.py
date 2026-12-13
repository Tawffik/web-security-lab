"""The four checks that read frames and files: duration, line numbers,
placeholders, mixed script.
"""

from __future__ import annotations

import difflib
import os
import re
from dataclasses import dataclass, field

from ocr import OcrResult, Word, arabic_ratio, has_arabic, has_latin

CODE_PATH = re.compile(r"([A-Za-z0-9_][A-Za-z0-9_./-]*\.(?:js|mjs|cjs|jsx|ts|tsx|py|json|html|css|sh|sql|md|yml|yaml))\b")
GUTTER_DIGITS = re.compile(r"^[0-9Il|]{1,4}$")

PLACEHOLDER_TOKENS = [
    ("undefined", re.compile(r"\bundefined\b", re.I)),
    ("[object Object]", re.compile(r"\[\s*object\s+object\s*\]", re.I)),
    ("lorem", re.compile(r"\blorem\b", re.I)),
    ("TODO", re.compile(r"\bTODO\b")),
    ("XXX", re.compile(r"\bXXX\b")),
    ("NaN", re.compile(r"\bNaN\b")),
    ("null", re.compile(r"\bnull\b")),
]
EMPTY_SLOT = re.compile(r"[:=]\s*$")


def norm_code(s: str) -> str:
    s = s.replace("’", "'").replace("‘", "'").replace("“", '"').replace("”", '"')
    s = re.sub(r"\s+", "", s)
    return s


@dataclass
class Failure:
    check: str
    at: float | None
    detail: str
    evidence: str = ""

    def as_dict(self) -> dict:
        return {"check": self.check, "at": self.at, "detail": self.detail,
                "evidence": self.evidence}


# ---------------------------------------------------------------- duration

def check_duration(file_seconds: float, planned_seconds: float, tol: float = 0.06) -> tuple[bool, list[Failure], dict]:
    diff = file_seconds - planned_seconds
    ok = abs(diff) <= tol
    failures = [] if ok else [Failure(
        "duration", None,
        f"file is {file_seconds:.3f} s, plan is {planned_seconds:.3f} s, difference {diff:+.3f} s over the {tol:.2f} s tolerance",
        f"ffprobe={file_seconds:.3f} timeline.total_seconds={planned_seconds:.3f}",
    )]
    return ok, failures, {"file_seconds": round(file_seconds, 3),
                          "planned_seconds": round(planned_seconds, 3),
                          "diff_seconds": round(diff, 3), "tolerance": tol}


ROW_SUM_TOL = 0.01  # three decimals per row, thirteen rows: the rounding is this size


def row_lengths(timeline) -> tuple[list[float], list[float]]:
    """Each row's start and its own length, from whichever fields the assembler wrote."""
    import sync as sync_mod

    entries, _shape = sync_mod.timeline_entries(timeline)
    starts, lengths = [], []
    for i, e in enumerate(entries):
        nxt = entries[i + 1].get("start") if i + 1 < len(entries) else None
        start, end = sync_mod.entry_times(e, nxt)
        starts.append(start)
        lengths.append(max(0.0, end - start))
    return starts, lengths


def plan_length(timeline) -> tuple[float, str]:
    """The plan's length, and which quantity it came from.

    A row's `start` is the moment its narration begins and the build opens with a lead
    before the first row (0.20 s in the series). So the last row's start + length is the
    file's length *plus that lead*: on ep1 that read 297.002 s against a 296.799 s file, a
    203 ms failure on a cut 9 ms from its plan. The rows' own lengths sum to the file.

    The sum is used only when the rows cover the plan - they tile without a gap and their
    span accounts for the declared total, with or without the lead. A timeline that
    declares a total and carries rows for part of the episode is not described by its
    rows, and there the declared total stands and the gate says so.
    """
    starts, lengths = row_lengths(timeline)
    if not starts:
        return 0.0, "no rows"
    total = sum(lengths)
    declared = timeline.get("total_seconds") if isinstance(timeline, dict) else None
    if declared is None:
        return total, "sum of rows (no declared total)"
    declared = float(declared)
    tiled = all(abs(starts[i] + lengths[i] - starts[i + 1]) <= 0.002
                for i in range(len(starts) - 1))
    if tiled and abs(total - declared) <= ROW_SUM_TOL:
        return total, "sum of rows (rows are picture starts)"
    if tiled and abs(starts[0] + total - declared) <= ROW_SUM_TOL:
        return total, f"sum of rows (rows are onsets, lead {starts[0]:.3f} s)"
    return declared, "declared total (the rows do not cover the plan)"


def derived_total(timeline) -> float:
    return plan_length(timeline)[0]


def check_timeline(file_seconds: float, timeline, tol: float = 0.06,
                   expected_port: int = 3000) -> tuple[bool, list[Failure], dict]:
    """The episode against its own plan, and the plan against itself.

    Three separate things, and the third is the one that matters most: the
    assembler writes `within_tolerance` about its own work, and a check must
    never take another program's word for whether it passed. It is recomputed
    here from total against muxed, and a disagreement fails whatever the field
    says.
    """
    failures: list[Failure] = []
    planned, length_from = plan_length(timeline)
    diff = file_seconds - planned
    if abs(diff) > tol:
        failures.append(Failure(
            "duration", None,
            f"file is {file_seconds:.3f} s, plan is {planned:.3f} s, difference "
            f"{diff:+.3f} s over the {tol:.2f} s tolerance",
            f"ffprobe={file_seconds:.3f} timeline.total_seconds={planned:.3f}"))

    port = timeline.get("port") if isinstance(timeline, dict) else None
    if port is not None and int(port) != expected_port:
        failures.append(Failure(
            "duration", None,
            f"the timeline says port {port}; the lab runs on {expected_port}, so every "
            f"command in this episode points at a port the viewer does not have",
            f"timeline.port={port} expected={expected_port}"))

    muxed = timeline.get("muxed_seconds") if isinstance(timeline, dict) else None
    if muxed is not None:
        delta = planned - float(muxed)
        if abs(delta) > tol:
            failures.append(Failure(
                "duration", None,
                f"the assembler's own total {planned:.3f} s and muxed {float(muxed):.3f} s "
                f"differ by {delta:+.3f} s, over the {tol:.2f} s tolerance",
                "timeline.total_seconds vs timeline.muxed_seconds"))
        declared = timeline.get("within_tolerance")
        if declared is not None and bool(declared) != (abs(delta) <= tol):
            failures.append(Failure(
                "duration", None,
                f"the timeline says within_tolerance={str(bool(declared)).lower()}, but "
                f"total {planned:.3f} s against muxed {float(muxed):.3f} s is {delta:+.3f} s",
                "within_tolerance recomputed"))
        d = timeline.get("delta_seconds")
        if d is not None and abs(float(d) - delta) > DELTA_RECOMPUTE_EPS:
            failures.append(Failure(
                "duration", None,
                f"the timeline says delta_seconds={float(d):+.3f} but total minus muxed is "
                f"{delta:+.3f}",
                "delta_seconds recomputed"))

    return (len(failures) == 0), failures, {
        "file_seconds": round(file_seconds, 3),
        "planned_seconds": round(planned, 3),
        "diff_seconds": round(diff, 3),
        "tolerance": tol,
        "plan_length_from": length_from,
        "port": port,
        "muxed_seconds": muxed,
        "within_tolerance_declared": (timeline.get("within_tolerance")
                                      if isinstance(timeline, dict) else None),
    }


# ------------------------------------------------------------ line numbers

@dataclass
class CodeCard:
    t: float
    frame: str
    source: str | None
    rows: list[tuple[int, str]]
    notes: list[str] = field(default_factory=list)
    unreadable: list[tuple[str, str]] = field(default_factory=list)
    verified: list[str] = field(default_factory=list)
    prose_ratio: float = 0.0


def find_source_path(text: str, lab_root: str | None) -> str | None:
    for m in CODE_PATH.finditer(text):
        cand = m.group(1).lstrip("./")
        if lab_root and os.path.exists(os.path.join(lab_root, cand)):
            return cand
    for m in CODE_PATH.finditer(text):
        cand = m.group(1).lstrip("./")
        base = os.path.basename(cand)
        if lab_root:
            for root, _dirs, files in os.walk(lab_root):
                if base in files:
                    return os.path.relpath(os.path.join(root, base), lab_root)
    m = CODE_PATH.search(text)
    return m.group(1).lstrip("./") if m else None



# ---------------------------------------------------------------- the line-number check's numbers
DELTA_RECOMPUTE_EPS = 0.001     # the timeline writes three decimals; a declared delta that
                               # differs by more than this is a different number, not rounding
GUTTER_MAX_GAP = 5             # a gutter steps by one line; five allows a skipped line in an
                               # excerpt, while a status-code list steps by hundreds
SINGLE_GUTTER_MAX_LEFT = 0.40  # no stated reason: a single numbered line must sit left of this
                               # share of the widest word to count as a gutter
SAME_CARD_WINDOW = 0.01        # a card frame and the OCR sample of it are the same frame to 2 dp
NULL_EXEMPT_RATIO = 0.8        # no stated reason: how close a card line must be to a verified row
LINE_TEXT_MIN_RATIO = 0.85     # no stated reason: how close a card line must be to the file's line
PREFIX_MIN_CHARS = 12          # a truncated card line is accepted by its opening characters

MAX_LINE_NUMBER = 5000
# a numbered column over mostly-Arabic rows is a list, not a listing: the lab's
# source is Latin, so a code listing cannot be Arabic prose
PROSE_ARABIC = 0.35


def _plausible_line_numbers(values: list[int]) -> bool:
    """A gutter is source line numbers: ascending, no repeats, in range.

    This is what keeps an HTTP transcript from reading as a listing. A live
    terminal shows 302, 302, 400; a code excerpt shows 19, 20, 21. A repeated
    number is the tell, and so is a number over the largest file anyone teaches
    from.
    """
    values = [v for v in values if v >= 1]  # a zero is an unreadable row, not a number
    if len(values) < 2:
        return False
    if any(v > MAX_LINE_NUMBER for v in values):
        return False
    if not all(b > a for a, b in zip(values, values[1:])):
        return False
    return all(b - a <= GUTTER_MAX_GAP for a, b in zip(values, values[1:]))


def find_gutter(res: OcrResult, allow_single: bool = False) -> list[Word]:
    """A column of line numbers: digits stacked at a consistent left edge."""
    digits = [w for w in res.words if GUTTER_DIGITS.match(w.text.replace(" ", ""))]
    digits = [w for w in digits if len(w.text.strip()) <= 4]
    best: list[Word] = []
    for anchor in digits:
        col = [w for w in digits
               if abs(w.left - anchor.left) <= max(8, anchor.height // 2)
               and w.height > 0]
        col.sort(key=lambda w: w.top)
        if len(col) <= len(best) or len(col) < 2:
            continue
        values = [int(re.sub(r"[^0-9]", "", w.text)) for w in col
                  if re.sub(r"[^0-9]", "", w.text)]
        if _plausible_line_numbers(values):
            best = col
    if best or not allow_single or not digits:
        return best
    # a card showing a single numbered line has no column, but it is still a
    # gutter if the card names its source and the number sits left of the code
    widest = max((w.right for w in res.words), default=1)
    for w in sorted(digits, key=lambda d: d.left):
        if w.left > SINGLE_GUTTER_MAX_LEFT * widest:
            continue
        beside = [o for o in res.words
                  if o is not w and o.left >= w.right - 1
                  and abs(o.ycenter - w.ycenter) <= w.height * 0.6]
        if beside:
            # a zero is kept here so it can be reported as an unreadable read
            # rather than disappearing
            return [w]
    return []


def read_code_cards(card_frames, ocr_by_path, lab_root: str | None,
                    frames_meta: dict | None = None) -> list[CodeCard]:
    out = []
    skipped = 0
    for sample in card_frames:
        # only frames the classifier called a card: a live terminal is evidence,
        # not a listing, and its status codes are not line numbers
        if getattr(sample, "label", "card") != "card":
            skipped += 1
            continue
        res: OcrResult = ocr_by_path[sample.path]
        source = find_source_path(res.text, lab_root)
        gutter = find_gutter(res, allow_single=bool(source))
        if not gutter:
            # the code panel is a smaller, cleaner crop: OCR it on its own before
            # giving up on finding a gutter
            try:
                import probe as probe_mod
                import ocr as ocr_mod
                box = probe_mod.find_panel(sample.path)
                if box:
                    import tempfile
                    import hashlib
                    tag = hashlib.md5(sample.path.encode()).hexdigest()[:10]
                    tmp = os.path.join(tempfile.gettempdir(), f"panel-{tag}.png")
                    ocr_mod.crop(sample.path, box, tmp)
                    res = ocr_mod.run_ocr(tmp, psm=6)
                    gutter = find_gutter(res, allow_single=bool(source))
                    ocr_by_path[sample.path] = res
            except Exception:
                pass
        source = find_source_path(res.text, lab_root)
        if source is None and frames_meta:
            meta = frames_meta.get("by_time", {}).get(round(sample.t, 1))
            if meta:
                source = meta.get("file") or meta.get("path")
        rows: list[tuple[int, str]] = []
        notes: list[str] = []
        unreadable: list[tuple[str, str]] = []
        if gutter:
            for g in gutter:
                same_line = [w for w in res.words
                             if w is not g and abs(w.ycenter - g.ycenter) <= g.height * 0.6]
                right = [w for w in same_line if w.left >= g.right - 1]
                left = [w for w in same_line if w.right <= g.left + 1]
                # a code gutter has its text to the right; a numbered Arabic list
                # is right-aligned, so its sentence sits to the left of the number
                words = right if sum(len(w.text) for w in right) >= sum(len(w.text) for w in left) else left
                words.sort(key=lambda w: w.left)
                text = " ".join(w.text for w in words).strip()
                if re.match(r"^(HTTP/|Location:|\d{3}\b)", text):
                    continue  # a transcript line, not source
                num = re.sub(r"[^0-9]", "", g.text)
                if not num:
                    continue
                if int(num) < 1:
                    # a highlight bar or a stray mark read as a zero. A card
                    # claiming line zero is not a defect in the card, so this is
                    # reported as a failed read, not compared with the file.
                    unreadable.append((g.text.strip(), text))
                    continue
                rows.append((int(num), text))
            if not rows and not unreadable:
                notes.append("gutter numbers found but no code text beside them")
        prose_ratio = 0.0
        if rows:
            prose_ratio = sum(arabic_ratio(t) for _, t in rows) / len(rows)
            if prose_ratio >= PROSE_ARABIC:
                # a numbered list of sentences: the numbers are an enumeration,
                # not line numbers, so nothing here is compared with the lab
                out.append(CodeCard(t=sample.t, frame=sample.path, source=source,
                                    rows=[], notes=[], unreadable=[],
                                    prose_ratio=prose_ratio))
                continue
        out.append(CodeCard(t=sample.t, frame=sample.path, source=source, rows=rows,
                            notes=notes, unreadable=unreadable, prose_ratio=prose_ratio))
    return out


def check_line_numbers(cards: list[CodeCard], lab_root: str,
                       min_ratio: float = LINE_TEXT_MIN_RATIO) -> tuple[bool, list[Failure], dict]:
    """Compare what each card shows against the lab, and say what was established.

    A card that resolved its source and had rows compared line by line has passed
    this check. One stray read from a corner of that frame does not overturn it:
    it is a note. A card where nothing verified has established nothing, and that
    is a failure. The difference between "five rows verified and one unreadable"
    and "no rows verified" is the whole point of the check.
    """
    failures: list[Failure] = []
    notes: list[str] = []
    checked = 0
    lists_skipped = 0
    unreadable_noted = 0
    for card in cards:
        if card.prose_ratio >= PROSE_ARABIC:
            lists_skipped += 1
            continue
        card_failures: list[Failure] = []
        if not card.rows:
            for n in card.notes:
                card_failures.append(Failure("line numbers", card.t,
                                             f"code card at {card.t:.1f} s: {n}", card.frame))
        elif not card.source:
            card_failures.append(Failure(
                "line numbers", card.t,
                f"card at {card.t:.1f} s carries gutter numbers {[r[0] for r in card.rows]} "
                f"but no source path on screen, so they cannot be verified against the lab. "
                f"If this is a numbered table and not a code listing, the card should not "
                f"carry a gutter: a number nobody can check is not a number that passed",
                card.frame))
        else:
            path = os.path.join(lab_root, card.source)
            if not os.path.exists(path):
                card_failures.append(Failure(
                    "line numbers", card.t,
                    f"code card names {card.source}, which is not in the lab checkout at {lab_root}",
                    card.frame))
            else:
                with open(path, encoding="utf-8", errors="replace") as f:
                    file_lines = f.read().splitlines()
                for num, card_text in card.rows:
                    checked += 1
                    card_n = norm_code(card_text)
                    if not card_n:
                        continue  # a blank line inside an excerpt is normal
                    if num < 1 or num > len(file_lines):
                        card_failures.append(Failure(
                            "line numbers", card.t,
                            f"{card.source}: card says line {num}, the file has {len(file_lines)} lines",
                            card_text))
                        continue
                    file_text = file_lines[num - 1]
                    file_n = norm_code(file_text)
                    ratio = difflib.SequenceMatcher(None, card_n, file_n, autojunk=False).ratio()
                    prefix_ok = (len(card_n) >= PREFIX_MIN_CHARS
                                 and file_n.startswith(card_n.rstrip("…")))
                    if ratio >= min_ratio or prefix_ok:
                        card.verified.append(card_text)
                        continue
                    best, best_ratio = None, 0.0
                    for i, fl in enumerate(file_lines, start=1):
                        r = difflib.SequenceMatcher(None, card_n, norm_code(fl), autojunk=False).ratio()
                        if r > best_ratio:
                            best, best_ratio = i, r
                    hint = ""
                    if best and best_ratio >= min_ratio:
                        hint = f"; that text is at {card.source}:{best} (file has {best})"
                    card_failures.append(Failure(
                        "line numbers", card.t,
                        f"{card.source}: card says line {num} = \"{card_text.strip()[:90]}\", "
                        f"the file has \"{file_text.strip()[:90]}\"{hint}",
                        f"{card.source}:{num}"))

        for raw, text in card.unreadable:
            msg = (f"gutter read as \"{raw}\" at {card.t:.1f} s beside "
                   f"\"{text.strip()[:60]}\": an unreadable read, not a line number")
            if card.verified:
                unreadable_noted += 1
                notes.append(f"{msg}; {len(card.verified)} row(s) on this card verified against "
                             f"{card.source}, so it is noted, not failed")
            else:
                card_failures.append(Failure(
                    "line numbers", card.t,
                    msg + ", and no row on this card verified, so nothing was established",
                    card.frame))
        failures.extend(card_failures)

    return (len(failures) == 0), failures, {
        "cards": len(cards),
        "numbered_rows_checked": checked,
        "numbered_lists_skipped": lists_skipped,
        "unreadable_noted": unreadable_noted,
        "notes": notes,
    }


def _arabic_majority(line: str) -> bool:
    """True when a line is mostly Arabic script.

    The empty-value rule looks for a label whose colon is followed by nothing.
    An Arabic line read by OCR comes back in visual order, so its colon lands at
    the end of the string even when the value sits before it on the card: the
    rule then fires on a card that is complete. The rule is kept as it is and
    only the read is narrowed, because a label ending in a colon with nothing
    after it is still a placeholder when the label is Latin.
    """
    ar = sum(1 for ch in line if "\u0600" <= ch <= "\u06ff")
    la = sum(1 for ch in line if ch.isascii() and ch.isalpha())
    return ar > la


# ------------------------------------------------------------ placeholders

def check_placeholders(card_frames, ocr_by_path, frames_meta: dict | None = None,
                       cards: list[CodeCard] | None = None) -> tuple[bool, list[Failure], dict]:
    failures: list[Failure] = []
    hits = 0
    for sample in card_frames:
        res: OcrResult = ocr_by_path[sample.path]
        for line in res.lines:
            for name, rx in PLACEHOLDER_TOKENS:
                if not rx.search(line):
                    continue
                if name == "null" and _null_is_verified_code(line, sample, cards):
                    continue
                hits += 1
                failures.append(Failure("placeholders", sample.t,
                                        f"\"{name}\" on a card at {sample.t:.1f} s: {line.strip()[:120]}",
                                        sample.path))
            if EMPTY_SLOT.search(line.strip()) and not _arabic_majority(line):
                hits += 1
                failures.append(Failure("placeholders", sample.t,
                                        f"empty value where one is expected at {sample.t:.1f} s: {line.strip()[:120]}",
                                        sample.path))
    if frames_meta:
        for frame_id, meta in frames_meta.get("by_id", {}).items():
            for k, v in (meta.get("values") or {}).items():
                if isinstance(v, str) and not v.strip():
                    hits += 1
                    failures.append(Failure("placeholders", meta.get("t"),
                                            f"frame {frame_id} field \"{k}\" rendered empty",
                                            "frames metadata"))
    return (hits == 0), failures, {"hits": hits}


def _null_is_verified_code(line: str, sample, cards: list[CodeCard] | None) -> bool:
    """`null` inside a code excerpt that the line-number check just verified.

    A card that says `null` in a sentence or a table cell is a placeholder that
    escaped. A card showing `return null;` is showing the app's own code, and the
    proof is that the same row was read off the card, resolved to a file in the
    lab, and matched that file's line. Without that proof there is no exemption:
    a card with no source path gets its `null` counted, because nothing has shown
    that the word belongs there.
    """
    if not cards:
        return False
    for card in cards:
        if abs(card.t - sample.t) > SAME_CARD_WINDOW or not card.verified:
            continue
        line_n = norm_code(line)
        for verified in card.verified:
            v = norm_code(verified)
            if not v:
                continue
            if v in line_n or difflib.SequenceMatcher(None, v, line_n, autojunk=False).ratio() >= NULL_EXEMPT_RATIO:
                return True
    return False


# ------------------------------------------------------------ mixed script

def check_mixed_script(card_frames, ocr_by_path) -> tuple[list[dict], dict]:
    """Flag, never judge. Returns the review list; this check cannot fail."""
    flags: list[dict] = []
    for sample in card_frames:
        res: OcrResult = ocr_by_path[sample.path]
        for line in res.lines:
            if has_arabic(line) and has_latin(line):
                flags.append({"t": round(sample.t, 1), "text": line.strip(),
                              "shape": _script_shape(line),
                              "arabic_ratio": round(arabic_ratio(line), 2)})
    uniq: dict[str, dict] = {}
    for f in flags:
        key = re.sub(r"\s+", " ", f["text"])
        if key in uniq:
            uniq[key]["count"] += 1
            uniq[key]["last_t"] = f["t"]
        else:
            uniq[key] = {"t": f["t"], "last_t": f["t"], "text": f["text"],
                         "shape": f["shape"], "arabic_ratio": f["arabic_ratio"], "count": 1}
    review = sorted(uniq.values(), key=lambda d: d["t"])
    return review, {"flagged_lines": len(flags), "distinct_lines": len(review)}


def _script_shape(line: str) -> str:
    """Describe the run order of the scripts: AR→LAT→AR means Arabic, then a
    Latin run, then Arabic again. It is a description, not a verdict."""
    runs: list[str] = []
    for ch in line:
        if has_arabic(ch):
            kind = "AR"
        elif ch.isalpha():
            kind = "LAT"
        else:
            continue
        if not runs or runs[-1] != kind:
            runs.append(kind)
    return "→".join(runs)


# ------------------------------------------------------------ longest frame

# What a lane has to do about a long hold depends on what is on screen, so the
# report names the kind in words rather than the classifier's bare label.
KIND_WORD = {"live": "live hold", "card": "card", "empty": "blank hold"}

# The standard's own number, in one place. A limit that lives in two places drifts, and
# the drift is silent because the check keeps passing: this one sat at 15 s against a
# 3.5 s bar and reported PASS on every episode it saw (main, 13 Dec).
HOLD_BAR_SECONDS = 3.5


def check_longest_frame(spans: list[dict], max_seconds: float = HOLD_BAR_SECONDS,
                        target_seconds: float = HOLD_BAR_SECONDS,
                        sample_every: float = 2.0,
                        change_pct: float | None = None) -> tuple[bool, list[Failure], dict]:
    """How long the longest single held frame is, where it starts, and how many
    frames run past the target.

    The spans must be held spans measured on the picture (probe.held_spans), not
    runs of one classification: a live run of continuous typing is not a held
    frame, and a live shot that stops moving is. A cold viewer called us out on
    how long a single frame sat there, so this is a failing check at the hard
    line, not a note. Durations come from sampling every `sample_every` seconds,
    so each is accurate to about half that, which the report says out loud.
    """
    if not spans:
        return False, [Failure("longest", None,
                               "no frames were measured, so the longest frame is unknown",
                               "spans=[]")], {"frames": 0}
    longest = max(spans, key=lambda sp: sp["seconds"])
    over = [sp for sp in spans if sp["seconds"] >= target_seconds]
    over.sort(key=lambda sp: -sp["seconds"])
    fails = []
    if longest["seconds"] >= max_seconds:
        fails.append(Failure(
            "longest", round(longest["start"], 2),
            f"longest frame runs {longest['seconds']:.1f} s from {longest['start']:.1f} s, "
            f"over the {max_seconds:g} s limit",
            f"span {longest['start']:.2f}-{longest['end']:.2f} s, {longest['label']}, "
            f"{longest['seconds']:.2f} s, sampled every {sample_every:.1f} s"))
    metrics = {
        "frames": len(spans),
        "longest_seconds": round(longest["seconds"], 2),
        "longest_start": round(longest["start"], 2),
        "longest_end": round(longest["end"], 2),
        "longest_label": longest["label"],
        "target_seconds": target_seconds,
        "max_seconds": max_seconds,
        "frames_over_target": [{"start": round(sp["start"], 2), "end": round(sp["end"], 2),
                                "seconds": round(sp["seconds"], 2), "label": sp["label"]}
                               for sp in over],
        "sample_every": sample_every,
        "change_pct": change_pct,
        "held_spans": [dict(sp) for sp in spans],
    }
    return (not fails), fails, metrics
