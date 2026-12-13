"""Verdict rendering: one block per episode, one table for a directory."""

from __future__ import annotations

CHECK_ORDER = [
    ("duration", "DURATION"),
    ("live", "LIVE RATIO"),
    ("longest", "LONGEST FRAME"),
    ("sync", "NARRATION SYNC"),
    ("lines", "LINE NUMBERS"),
    ("placeholders", "PLACEHOLDERS"),
    ("provenance", "PROVENANCE"),
]
# The mixed-script list is a review, not a check. It was in this order until 13 December,
# which made a check that always passes part of a pass/fail table. It prints below the
# block now, under its own heading, where a list that judges nothing belongs.


# What each check establishes, and what it does not. A verdict is a promise about
# the checks, not about the episode, and these two lines are where that promise
# is written down. Every CANNOT names a property a reader might reasonably
# assume the check covered.
CLAIMS = {
    "duration": {
        "proves": "the file's duration matches the planned timeline within 0.06 s, "
                  "and the timeline names the port the lab actually runs on",
        "cannot": "whether the cut is any good, whether a beat is missing from it, "
                  "or whether the episode teaches anything",
    },
    "live": {
        "proves": "the share of the episode that is the running application rather than "
                  "a card, measured on every state the picture has - the union of the "
                  "plan's segment edges and the change points the hold pass finds at a "
                  "0.25 s step - and reported in seconds",
        "cannot": "whether a live frame is legible, whether a result on screen has a "
                  "control beside it, or whether the steps shown add up to a working exploit",
    },
    "longest": {
        "proves": "how long the longest single held picture runs and when it starts, "
                  "measured on the picture itself rather than on a label",
        "cannot": "whether a held frame is readable, whether a viewer has time to read it, "
                  "whether a frozen frame is a still left up too long or a live shot where "
                  "the application did nothing (the two have different fixes), or whether "
                  "what it holds is worth holding",
    },
    "sync": {
        "proves": "each narration line is voiced where the timeline puts it, within 50 ms, "
                  "and that its words are in the transcript",
        "cannot": "whether the script is correct, whether the voice is intelligible, "
                  "or whether the words describe what the screen is doing",
    },
    "lines": {
        "proves": "the line numbers printed in a code card match the lab file at the path "
                  "the card names",
        "cannot": "whether a claim on screen matches what the frame shows, whether the "
                  "code is correct, or whether it produces the result the card claims",
    },
    "placeholders": {
        "proves": "no undefined, null, NaN, [object Object], lorem, TODO, XXX or empty "
                  "value appears in the text of any card frame",
        "cannot": "whether a claim on screen matches what the frame shows, whether an "
                  "identifier is real, or whether a number on screen is right",
    },
    "provenance": {
        "proves": "every input the assembly consumed is the winning take of its line, and "
                  "the record names the command that produced the master",
        "cannot": "whether the recorded command is the one that ran (only re-running it "
                  "shows that), whether a re-rendered card frame was superseded (a frame "
                  "take has no equivalent field), or whether the cut is right",
    },
    "mixed": {
        "proves": "which card lines mix Arabic and Latin, with timestamps, so a human "
                  "can look at them",
        "cannot": "whether the Arabic reads correctly, whether the bidi order on screen "
                  "is right, or whether the meaning survived the mix",
    },
}

# Said once under a --dir table, because a table of verdicts invites exactly the
# reading these two lines refuse.
TABLE_ESTABLISHES = (
    "What this table establishes: for each episode, its duration against its plan, its "
    "live share in seconds, its longest held picture, the line numbers printed in its "
    "cards, placeholders in its card text, and a list of mixed-script lines to look at.")
TABLE_DOES_NOT = (
    "What it does not establish: whether a frame is legible, whether a result on screen "
    "has a control, whether a claim on screen matches what the frame shows, whether the "
    "cut teaches what it claims, or whether the narration is accurate.")


def _fmt_at(t) -> str:
    if t is None:
        return "     "
    m, s = divmod(float(t), 60)
    return f"{int(m):d}:{s:05.2f}"


def episode_block(res: dict, max_failures: int = 12, max_review: int = 12) -> str:
    out = [f"{res['name']}  {res['episode']}"]
    for key, label in CHECK_ORDER:
        c = res["checks"].get(key)
        if c is None:
            # A path that returns before a check is built must not crash the report: the
            # report is where a verdict is read, and a KeyError here is a crash instead of
            # a verdict. Say the entry is absent rather than inventing one.
            out.append(f"  {label:<13} {'ABSENT':<7} this run produced no entry for this "
                       f"check, so nothing is claimed about it")
            continue
        verdict = c["verdict"].upper()
        out.append(f"  {label:<13} {verdict:<7} {c['summary']}")
        claim = CLAIMS.get(key, {})
        proves = ("nothing: this check did not run"
                  if c["verdict"] == "skipped" else claim.get("proves", ""))
        if proves:
            out.append(f"  {'':<13} {'PROVES':<7} {proves}")
        if claim.get("cannot"):
            out.append(f"  {'':<13} {'CANNOT':<7} {claim['cannot']}")
        for f in c.get("failures", [])[:max_failures]:
            out.append(f"      {_fmt_at(f.get('at'))}  {f['detail']}")
        for note in c.get("notes", []):
            out.append(f"                {note}")
        extra = len(c.get("failures", [])) - max_failures
        if extra > 0:
            out.append(f"      ... {extra} more failure(s), see the JSON report")
    verdict = res["verdict"]
    if res.get("skipped_checks"):
        labels = dict(CHECK_ORDER)
        verdict += ("  (not run: "
                    + ", ".join(labels.get(k, k.upper()) for k in res["skipped_checks"]) + ")")
    out.append(f"  {'VERDICT':<13} {verdict}")
    return "\n".join(out)


def live_timeline(spans: list[dict], width: int = 96, total: float = 0.0) -> str:
    """A one-line map of the episode: L live, C card, ? ambiguous."""
    if not spans or not total:
        return ""
    glyph = {"live": "L", "card": "C", "empty": "E", "ambiguous": "?"}
    cells = [" "] * width
    for sp in spans:
        a = int(width * sp["start"] / total)
        b = min(width - 1, int(width * sp["end"] / total))
        for i in range(a, b + 1):
            cells[i] = glyph[sp["label"]]
    return "".join(cells)


def span_list(spans: list[dict], limit: int = 40) -> str:
    parts = []
    for sp in spans[:limit]:
        parts.append(f"{sp['label']} {_fmt_at(sp['start'])}-{_fmt_at(sp['end'])} ({sp['seconds']:.1f}s)")
    if len(spans) > limit:
        parts.append(f"+{len(spans) - limit} more")
    return " | ".join(parts)


def directory_table(rows: list[dict]) -> str:
    head = (f"{'episode':<26} {'duration':>9} {'live%':>6} {'content%':>8} {'long':>6} "
            f"{'sync':>6} {'lines':>6} {'ph':>5} {'mixed':>6}  verdict")
    lines = [head, "-" * len(head)]
    for r in rows:
        c = r["checks"]
        lines.append(
            f"{r['name'][:26]:<26} {c['duration']['metrics'].get('file_seconds', 0):>9.1f} "
            f"{c['live']['metrics'].get('live_pct', 0):>6.1f} "
            f"{c['live']['metrics'].get('content_pct', 0):>8.1f} "
            f"{c.get('longest', {}).get('metrics', {}).get('longest_seconds', 0):>6.1f} "
            f"{_v(c['sync']):>6} {_v(c['lines']):>6} {_v(c['placeholders']):>5} "
            f"{c['mixed']['metrics'].get('distinct_lines', 0):>6}  {r['verdict']}"
        )
    lines += ["", TABLE_ESTABLISHES, TABLE_DOES_NOT]
    return "\n".join(lines)


def _v(c: dict) -> str:
    if c["verdict"] == "review":
        return "rvw"
    if c["verdict"] == "skipped":
        return "skip"
    return "ok" if c["verdict"] == "pass" else "FAIL"


def review_block(res: dict, max_review: int = 12) -> str:
    """The review list, printed under its own heading.

    It is not a check: it judges nothing and can neither pass nor fail. Printing it here
    rather than in CHECK_ORDER is the difference between a list for a reader and a green
    light nobody earned.
    """
    c = res["checks"].get("mixed") or {}
    out = ["  REVIEW        MIXED SCRIPT  " + c.get("summary", "not run")]
    for r in (c.get("review") or [])[:max_review]:
        out.append(f"      {_fmt_at(r['t'])}  {r['shape']:<12} {r['text'][:96]}"
                   + (f"  (x{r['count']})" if r["count"] > 1 else ""))
    more = len(c.get("review") or []) - max_review
    if more > 0:
        out.append(f"      ... {more} more flagged line(s), see the JSON report")
    return "\n".join(out)
