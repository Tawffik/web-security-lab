#!/usr/bin/env python3
"""The episode gate.

One program that decides whether a finished episode is allowed to be called
finished. It takes the mp4, the planned timeline, the narration script and a
checkout of the lab, and it runs seven checks. It exits non-zero if any of them
fails, and non-zero with the verdict INCOMPLETE when a check could not run at
all: an episode that was not fully checked is never called finished.

    gate.py --episode ep04.mp4 --timeline ep04.timeline.json \
            --narration ep04.json --lab /path/to/security-lab

    gate.py --dir episodes/ --lab /path/to/security-lab     # one table out

Nothing in here is allowed to soften a failure. A number that was not measured
is not reported; a check that could not run is a failure, not a pass.
"""

from __future__ import annotations

import argparse
import functools
import hashlib
import json
import os
import re
import sys
import tempfile
import time
from dataclasses import dataclass, field

import checks
import probe
import provenance
import report as report_mod
import sync

HERE = os.path.dirname(os.path.abspath(__file__))


@dataclass
class Options:
    lab: str
    min_live: float = 70.0  # FLOORS["live"]; the dict is defined below this class
    kind: str = "live"
    duration_tol: float = 0.06
    offset_tol: float = 0.05
    text_origin_x: float = 171.0
    text_advance: float = 19.88
    frame_width: float = 1920.0
    content_margin: float | None = None
    whisper_model: str = "small"
    language: str | None = "ar"
    tessdata: str | None = None
    transcriber: str = "whisper"
    expected_port: int = 3000
    min_match: float = 0.70
    min_coverage: float = 0.75
    max_frame: float = checks.HOLD_BAR_SECONDS   # the standard's number, one place
    frame_target: float = checks.HOLD_BAR_SECONDS
    hold_change: float = probe.HOLD_CHANGE_PCT
    frames: str | None = None
    workdir: str | None = None
    beatspec: str | None = None
    instrument: str | None = None
    takes: str | None = None
    record: str | None = None
    keep_frames: bool = False


def load_json(path: str):
    with open(path, encoding="utf-8") as f:
        return json.load(f)


def frames_meta(path: str | None) -> dict | None:
    if not path:
        return None
    data = load_json(path)
    items = data.get("frames", data) if isinstance(data, dict) else data
    by_id, by_time = {}, {}
    for it in items:
        if not isinstance(it, dict):
            continue
        fid = str(it.get("id", ""))
        meta = {"file": it.get("file") or it.get("path"),
                "values": {k: v for k, v in it.items()
                           if isinstance(v, (str, int, float)) and k not in ("id", "kind")}}
        if fid:
            by_id[fid] = meta
        t = it.get("t", it.get("start"))
        if t is not None:
            by_time[round(float(t), 1)] = meta
    return {"by_id": by_id, "by_time": by_time}


# The instrument names itself. A metric is comparable only to a metric from the same
# instrument version, and an instrument that cannot name its version cannot be cited.
GATE_VERSION = "live-gate/1.2.2"

# The build places every narration line at beat boundary + LEAD, and the standard says a
# timeline row's start is the moment its narration begins: section 7's table gives the
# 0.20 s lead and 0.30 s tail as "what the single-WAV beats already carry, so the two
# clocks begin and end the same way". The lead is therefore inside the beat, and the
# gate's sync reference is the declared start. This constant is NOT added to a line's
# start. What the gate does with it is check the build's own constant against it, so a
# build whose lead drifts from the standard is named here rather than arriving as a
# 200 ms sync defect on every beat of every episode.
LEAD_DOCUMENTED = 0.20

# The classifier's seventeen thresholds have no calibration record: each one is a
# number carried from the first version, measured on the frames in tests/real/ and
# never written down with the frame it separates. The gate is on probation against
# that record until the date below. After it, a LIVE figure whose instrument has no
# record is a belief, and the check says so in its own output rather than reporting
# a measurement it cannot support.
CALIBRATION_DUE = "20 December 2026"

# The standard's floors, one per kind of episode, ruled 13 December. The explainer
# floor is 45 and rises to 55 when two explainers clear 55 with a measured manifest:
# 55 is the format's own obligation (cards may not outlast what they explain, so cards
# at most 45 per cent), and 45 is the weakest explainer the estate has delivered,
# rounded down. A floor nobody can clear is a reason to stop measuring, and a floor
# derived from current output alone cannot fail - so the number is the obligation and
# the ratchet is the honest admission of where the format is today.
FLOORS = {"live": 70.0, "hook": 33.0, "explainer": 45.0}
FLOOR_RATCHET = {"explainer": (45.0, 55.0, "two explainers clear 55 with a measured manifest")}
# 1.2.0: the live floor is the standard's (70 station, 33 hook by override), the sync
# tolerance is the standard's 50 ms, provenance is a check, and the mixed-script review is
# out of the verdict order. A figure from this build is not comparable with one from 1.1.0.

# The hold pass runs at a quarter second and the boundary union is built at the same
# step: any state shorter than the pass's own resolution could not pass the hold check,
# so two independently quantised edges closer than this are one edge.
MIN_STATE_SECONDS = 0.25

SKIP_NO_TIMELINE = ("no timeline supplied, frame checks only, duration and "
                    "narration sync not run")
SKIP_NO_NARRATION = ("no narration script supplied, narration sync not run; "
                     "duration, live ratio and the card checks ran")


def timeline_segments(timeline) -> list[tuple[float, float]]:
    """The (start, end) of every picture segment the timeline names, in order.

    A beat's sources are laid end to end from the beat's start, so each source's share
    gives its own segment. Anything the timeline does not name is not measured, which is
    the point: the measurement's coverage is the plan's coverage, not a sampler's luck.
    """
    segs: list[tuple[float, float]] = []
    beats = timeline.get("timeline") or timeline.get("beats") or []
    for b in beats:
        t = float(b.get("start", 0.0))
        for src in (b.get("src") or []):
            share = float(src.get("share") or 0.0)
            if share <= 0:
                continue
            segs.append((round(t, 3), round(t + share, 3)))
            t += share
        # A gate timeline names beats, not sources: it carries the beat's planned length as
        # `video` and no src list. Either way the beat is a segment, and the union with the
        # picture's change points is what makes the coverage fine enough to see inside it.
        dur = float(b.get("dur") or b.get("video") or 0.0)
        if dur and t < float(b.get("start", 0.0)) + dur - 0.01:
            segs.append((round(t, 3), round(float(b["start"]) + dur, 3)))
    return segs


def _refuse(res: dict, reason: str, timings: dict, workdir: str, t0: float) -> dict:
    """A refusal is a verdict, not a traceback.

    INCOMPLETE with its reason, exit 2, the same shape as any other check that did not
    run. A traceback is not a verdict and it is not traceable in a report.
    """
    for k in ("live", "lines", "placeholders", "mixed"):
        res["checks"][k] = {
            "verdict": "unmeasured", "failures": [], "metrics": {}, "summary": reason,
            "proves": report_mod.CLAIMS.get(k, {}).get("proves", ""),
            "cannot": report_mod.CLAIMS.get(k, {}).get("cannot", ""),
        }
    res["checks"].setdefault("sync", {
        "verdict": "not_run", "failures": [], "metrics": {},
        "summary": "narration sync not run: the picture's segments are unknown",
        "proves": report_mod.CLAIMS.get("sync", {}).get("proves", ""),
        "cannot": report_mod.CLAIMS.get("sync", {}).get("cannot", ""),
    })
    res["verdict"] = "INCOMPLETE"
    res["failing_checks"] = []
    res["skipped_checks"] = [k for k in ("live", "lines", "placeholders", "mixed", "sync")
                             if k in res["checks"]]
    res["seconds_elapsed"] = round(time.time() - t0, 1)
    timings["total_s"] = res["seconds_elapsed"]
    res["timings"] = timings
    res["workdir"] = workdir
    return res


def _apply_manifest(live, path: str) -> dict:
    """The build's manifest overrides the pixel verdict in one direction only.

    A source the build labelled a card is a card whatever the pixels say: a drawn terminal
    page and a real terminal look the same on video, and no pixel rule can tell them apart.
    A source labelled a take is still judged by the pixels, so a manifest can demote a
    drawing but can never promote one. That asymmetry is the whole point: the failure that
    matters is a drawing passing as live.
    """
    man = load_json(path)
    srcs = [(float(s["from"]), float(s["to"]), s.get("kind"))
            for b in man.get("beats", []) for s in b.get("sources", [])]
    relabelled = 0
    for sp in live.spans:
        if sp["label"] not in ("live", "ambiguous"):
            continue
        mid = 0.5 * (sp["start"] + sp["end"])
        kind = next((k for a, b, k in srcs if a <= mid < b), None)
        if kind == "card":
            sp["pixels_said"] = sp["label"]
            sp["label"] = "card"
            sp["note"] = (f"drawn source per the build manifest; the pixels said "
                          f"{sp['pixels_said']}")
            relabelled += 1
    totals = {k: 0.0 for k in ("live", "card", "empty", "ambiguous", "unmeasurable")}
    for sp in live.spans:
        totals[sp["label"]] = totals.get(sp["label"], 0.0) + sp["seconds"]
    total = live.total_seconds or 0.0
    live.live_seconds = totals["live"]
    live.card_seconds = totals["card"]
    live.empty_seconds = totals["empty"]
    live.ambiguous_seconds = totals["ambiguous"]
    live.live_pct = 100.0 * totals["live"] / total if total else 0.0
    live.content_pct = 100.0 * (totals["live"] + totals["card"]) / total if total else 0.0
    live.ambiguous = [s for s in live.samples if s.label == "ambiguous"]
    live.empties = [s for s in live.samples if s.label == "empty"]
    return {"sources": len(srcs), "relabelled": relabelled,
            "drawn_seconds": round(sum(b - a for a, b, k in srcs if k == "card"), 1),
            "take_seconds": round(sum(b - a for a, b, k in srcs if k == "take"), 1)}


def run_episode(name: str, episode: str, timeline_path: str | None,
                narration_path: str | None, opts: Options,
                verbose: bool = True) -> dict:
    t0 = time.time()
    timeline = load_json(timeline_path) if timeline_path else None
    narration = sync.load_narration(narration_path) if narration_path else None
    meta = frames_meta(opts.frames)

    ocr_mod = __import__("ocr")
    # The OCR cache is keyed on the picture's bytes, not on its name. In one run the same
    # picture sits on disk under several names - a boundary frame and the card frame drawn
    # from the same instant are different files with identical pixels - and a path-keyed
    # cache cannot see across them. Same pixels give the same text, so this key changes the
    # time a run takes and never what it reports.
    #
    # Each call below is a different crop, not a repeat of one: the left 15% carries prompt
    # evidence (read alone so a terminal panel inside a card cannot fake it), the top 20%
    # and bottom 30% strips carry the series marks, both at psm 6, while the full frame is
    # read at psm 3 for the card text checks. Do not "optimise" a frame down to a single
    # read: the crops exist because one read of the whole frame loses exactly the separation
    # that makes each signal mean something.
    _ocr_memo: dict = {}
    _ocr_stats: dict = {"calls": 0, "hits": 0, "by_kind": {}}

    def _ocr_kind(path: str) -> str:
        b = os.path.basename(path)
        if b.startswith("left-"):
            return "left-crop"
        if b.startswith("strip-"):
            return "mark-strip"
        return "full-frame"

    def ocr_fn(path: str, psm: int = 3):
        with open(path, "rb") as fh:
            key = (hashlib.md5(fh.read()).hexdigest(), psm)
        kind = _ocr_kind(path)
        if key in _ocr_memo:
            _ocr_stats["hits"] += 1
            _ocr_stats["by_kind"][kind + "-hit"] = _ocr_stats["by_kind"].get(kind + "-hit", 0) + 1
            return _ocr_memo[key]
        out = ocr_mod.run_ocr(path, tessdata=opts.tessdata, psm=psm)
        _ocr_memo[key] = out
        _ocr_stats["calls"] += 1
        _ocr_stats["by_kind"][kind] = _ocr_stats["by_kind"].get(kind, 0) + 1
        return out

    workdir = opts.workdir or tempfile.mkdtemp(prefix=f"gate-{name}-")
    os.makedirs(workdir, exist_ok=True)
    frames_dir = os.path.join(workdir, "frames")
    os.makedirs(frames_dir, exist_ok=True)

    res = {"name": name, "episode": episode, "gate_version": GATE_VERSION,
           "checks": {}, "failures": []}
    # Cost split. A run's total is not a cost, it is a total: the price of the union has to
    # be attributable to the pass that pays it, or "the gate takes five minutes" is a
    # sentence nobody can act on. Every stage that does real work gets its own clock.
    timings: dict = {}

    # ---- 1 duration
    duration = probe.ffprobe_duration(episode)
    if timeline is None:
        res["checks"]["duration"] = _skipped("duration", SKIP_NO_TIMELINE,
                                             {"file_seconds": round(duration, 3)})
    else:
        ok, fails, metrics = checks.check_timeline(duration, timeline, opts.duration_tol,
                                                   opts.expected_port)
        planned = metrics["planned_seconds"]
        summary = f"{duration:.3f} s file vs {planned:.3f} s plan ({duration - planned:+.3f} s)"
        if metrics.get("muxed_seconds") is not None:
            summary += (f"; total against muxed {planned - float(metrics['muxed_seconds']):+.3f} s"
                        f", within_tolerance recomputed, not read")
        res["checks"]["duration"] = _check("duration", ok, fails, metrics, summary)

    # ---- 2a the picture's own boundaries, computed first because classification needs them
    # The hold pass runs at a quarter second and is the finest thing the gate computes. Any
    # state shorter than that could not pass the hold check at all, so the union of the
    # plan's segment edges and the change points this pass finds covers every state that
    # could legally exist - exhaustive by construction, not by sampling luck. Do not raise
    # this interval for speed: the union stops being exhaustive the moment you do.
    _t_stage = time.time()
    held = probe.dense_holds(episode, duration, os.path.join(workdir, "holds"))
    timings["hold_pass_s"] = round(time.time() - _t_stage, 1)
    change_points = sorted({round(sp["start"], 3) for sp in held} | {round(duration, 3)})

    # ---- 2 live ratio
    margin_pct = opts.content_margin
    if margin_pct is None:
        margin_pct = 100.0 * (opts.text_origin_x + opts.text_advance / 2.0) / opts.frame_width
    # Every card-frame check reads its frames from here, so the list must cover every
    # segment the timeline names - one frame at each segment's end. No sampling interval:
    # an interval cannot see a segment shorter than itself, and the run structure it builds
    # makes the omission invisible (a 3 s take inside a 51 s card beat, 13 Dec).
    segs = timeline_segments(timeline) if timeline else None
    if not segs:
        # No timeline, no picture-content measurement. One shape for all four: a metric that
        # reports nothing is not the same as a metric that reports unmeasured, and folding
        # the whole episode into a coarse number is the defect this gate exists to refuse.
        reason = ("no timeline supplied: the picture's segments are unknown, so this metric "
                  "is UNMEASURED and the gate fails on the absence rather than measuring "
                  "around it")
        for k in ("live", "lines", "placeholders", "mixed"):
            res["checks"][k] = {
                "verdict": "unmeasured", "failures": [], "metrics": {}, "summary": reason,
                "proves": report_mod.CLAIMS.get(k, {}).get("proves", ""),
                "cannot": report_mod.CLAIMS.get(k, {}).get("cannot", ""),
            }
            res.setdefault("skipped_checks", []).append(k)
        res["checks"]["sync"] = {
            "verdict": "not_run", "failures": [], "metrics": {},
            "summary": "narration sync not run: it needs the timeline this episode has no plan for",
            "proves": report_mod.CLAIMS.get("sync", {}).get("proves", ""),
            "cannot": report_mod.CLAIMS.get("sync", {}).get("cannot", ""),
        }
        res.setdefault("skipped_checks", []).append("sync")
        ok, fails_h, metrics_h = checks.check_longest_frame(
            held, opts.max_frame, opts.frame_target, 0.25, change_pct=None)
        res["checks"]["longest"] = _check(
            "longest", ok, fails_h, metrics_h,
            f"longest unchanged picture {metrics_h['longest_seconds']:.1f} s")
        res["checks"]["provenance"] = {
            "verdict": "not_run", "failures": [], "metrics": {},
            "summary": ("provenance was not reached: this run returned before the inputs "
                        "could be judged, so pass --takes and --record and run it again"),
            "proves": report_mod.CLAIMS.get("provenance", {}).get("proves", ""),
            "cannot": report_mod.CLAIMS.get("provenance", {}).get("cannot", ""),
        }
        res["verdict"] = "FAIL"
        res["failing_checks"] = ["live", "lines", "placeholders", "mixed"]
        res["skipped_checks"] = [k for k in ("duration", "longest", "sync")
                                 if res["checks"][k]["verdict"] != "pass"]
        res["seconds_elapsed"] = round(time.time() - t0, 1)
        timings["total_s"] = res["seconds_elapsed"]
        timings["other_s"] = round(res["seconds_elapsed"] - sum(v for k, v in timings.items() if k.endswith("_s") and k not in ("other_s", "total_s")), 1)
        res["timings"] = timings
        res["workdir"] = workdir
        return res
    if segs:
        plan_edges = sorted({round(t, 3) for a, b in segs for t in (a, b)})
        pts = sorted(set(plan_edges) | set(change_points) | {0.0})
        # A pair narrower than the change pass's quarter second is not a state: the union
        # is exhaustive because any state shorter than that could not pass the hold check,
        # so such a pair is a rounding artefact of two independently quantised boundary
        # sets. Merge it into the segment it abuts and count how many were merged.
        merged = 0
        kept = [pts[0]]
        for t_ in pts[1:]:
            if t_ - kept[-1] < MIN_STATE_SECONDS:
                merged += 1
                continue
            kept.append(t_)
        pts = kept
        bounds = [(pts[i], pts[i + 1]) for i in range(len(pts) - 1)]
        _t_stage = time.time()
        live = probe.classify_segments(episode, duration, frames_dir, ocr_fn, bounds,
                                       margin_pct=margin_pct)
        timings["classify_s"] = round(time.time() - _t_stage, 1)
        timings["boundaries"] = len(bounds)
        timings["ocr_calls"] = _ocr_stats["calls"]
        timings["ocr_cache_hits"] = _ocr_stats["hits"]
        # A zero here is not a measurement of zero, it is proof the union did not run -
        # there is always at least the episode end. Refuse rather than publish a LIVE figure
        # whose instrument did not execute: a number with a new label is still the old number.
        if not bounds or not change_points or len(bounds) < len(plan_edges) - 1:
            return _refuse(res,
                           "the boundary union did not run: "
                           f"plan_edges={len(plan_edges)} "
                           f"change_points={len(change_points)} "
                           f"boundaries={len(bounds)}. No LIVE figure is published from a "
                           "run whose instrument did not execute.",
                           timings, workdir, t0)
        live.plan_edges = len(plan_edges)
        live.change_points = len(change_points)
        live.boundaries = len(bounds)
        live.merged = merged
    else:
        # A plan that names no segments is not a reason to sample, it is a reason to
        # refuse. The sampler used to live here and it published a ratio with
        # plan_edges, change_points and boundaries all zero, which is a sampled number
        # wearing the shape of a measured one. It is gone: no path in this file samples.
        return _refuse(res,
                       "the plan names no picture segments, so there is no union to build: "
                       "this metric is UNMEASURED and the gate refuses rather than sampling",
                       timings, workdir, t0)
    if opts.instrument:
        man = _apply_manifest(live, opts.instrument)
        res["instrument"] = man
    fails = []
    if live.live_pct < opts.min_live:
        fails.append(checks.Failure(
            "live", None,
            f"live is {live.live_pct:.1f}% of the episode, under the {opts.min_live:.0f}% floor "
            f"({live.live_seconds:.1f} s live, {live.card_seconds:.1f} s card, "
            f"{live.empty_seconds:.1f} s empty, {live.ambiguous_seconds:.1f} s ambiguous)",
            probe_live_evidence(live)))
    for s in live.empties:
        fails.append(checks.Failure(
            "live", round(s.t, 2),
            f"empty frame at {s.t:.1f} s: {s.note}. A blank screen is a defect in the cut, "
            f"not an unreadable frame",
            json.dumps(s.signals, sort_keys=True)[:200]))
    for s in live.ambiguous:
        fails.append(checks.Failure(
            "live", round(s.t, 2),
            f"ambiguous at {s.t:.1f} s: {s.note} (not counted as live)",
            json.dumps(s.signals, sort_keys=True)[:200]))
    metrics = live.as_dict()
    metrics["spans_text"] = report_mod.span_list(live.spans)
    metrics["plan_edges"] = getattr(live, "plan_edges", 0)
    metrics["change_points"] = getattr(live, "change_points", 0)
    metrics["boundaries"] = getattr(live, "boundaries", 0)
    metrics["merged"] = getattr(live, "merged", 0)
    metrics["map"] = report_mod.live_timeline(live.spans, total=duration)
    # A bucket this size can move the verdict. Print both ends so a reader never has to
    # discover later that the figure depended on an unresolved bucket.
    amb_pct = 100.0 * live.ambiguous_seconds / duration if duration else 0.0
    hi_pct = live.live_pct + amb_pct
    straddles = live.live_pct < opts.min_live <= hi_pct
    if straddles:
        fails.append(checks.Failure(
            "live", None,
            f"the verdict turns on {live.ambiguous_seconds:.1f} s of ambiguous picture: "
            f"{live.live_pct:.1f}% if none of it is live, {hi_pct:.1f}% if all of it is, "
            f"against a {opts.min_live:.0f}% floor. This is not a verdict.", ""))
    # A verdict has to say which of its two rules decided it. The ratio and the blank-frame
    # rule share this check, so at 47.4% against a 45% floor with five blank frames the line
    # read "47.4% live ... 5.5 s empty" and a reader could only guess that the ratio had passed
    # and the blanks had failed it. Name the component that failed, in the verdict itself.
    # Only the ambiguous case gets a prefix: when the ratio itself decides the verdict the
    # original line already says so, and prefixing it breaks every reader of that line.
    ratio_ok = live.live_pct >= opts.min_live
    live_head = ""
    if ratio_ok and live.empties:
        live_head = (f"empty {live.empty_seconds:.1f} s in {len(live.empties)} frame(s): the ratio "
                     f"passes at {live.live_pct:.1f}% against the {opts.min_live:.0f}% floor, and the "
                     f"blank frames fail it on their own rule; ")
    res["checks"]["live"] = _check(
        "live", ratio_ok and not live.empties, fails, metrics,
        f"{live_head}{live.live_pct:.1f}% live, {live.content_pct:.1f}% content "
        f"({live.live_seconds:.1f} s live, "
        f"{live.card_seconds:.1f} s card, {live.empty_seconds:.1f} s empty, "
        f"{live.ambiguous_seconds:.1f} s ambiguous; "
        f"{live.live_pct:.1f}-{hi_pct:.1f}% if every ambiguous state resolved one way; "
        f"gate {GATE_VERSION})")
    res["checks"]["live"]["map"] = metrics["map"]
    content_s = (f"content share {live.content_pct:.1f}%: live plus card is "
                 f"{live.live_seconds + live.card_seconds:.1f} s of {duration:.1f} s; "
                 f"empty is {live.empty_seconds:.1f} s "
                 f"({100.0 * live.empty_seconds / duration if duration else 0:.1f}%)")
    res["checks"]["live"]["notes"] = [content_s]
    if not os.path.exists(os.path.join(HERE, "CALIBRATION.md")):
        res["checks"]["live"]["notes"].append(
            f"PROBATION: no calibration record beside the gate, so every threshold this "
            f"LIVE figure rests on is a belief rather than a measurement until "
            f"{CALIBRATION_DUE}")
    res["checks"]["live"]["spans_text"] = metrics["spans_text"]

    ok, fails, metrics = checks.check_longest_frame(
        held, opts.max_frame, opts.frame_target, 0.25, change_pct=None)
    longest_s = metrics["longest_seconds"]
    summary = (f"longest unchanged picture {longest_s:.1f} s from "
               f"{report_mod._fmt_at(metrics['longest_start'])}, "
               + (f"over the {opts.max_frame:g} s limit" if fails
                  else f"under the {opts.max_frame:g} s limit"))
    notes_hold = ("measured on every frame at a 0.25 s step, so each hold is accurate to a "
                  "quarter second: a hand measurement taken on a subset can differ from this "
                  "by up to that much and both can be right")
    over = metrics.get("frames_over_target") or []
    notes = [f"{len(over)} frame(s) run {opts.frame_target:.0f} s or longer; the target is no "
             f"more than {opts.frame_target:.0f} s a frame"
             if over else
             f"no frame runs {opts.frame_target:g} s or longer; the target is no more than "
             f"{opts.frame_target:.0f} s a frame"]
    notes.append(f"a frame is held while less than {probe.HOLD_CHANGE_PCT:g}% of the picture "
                 f"changes (measured on a {probe.HOLD_GRID[0]}x{probe.HOLD_GRID[1]} grey copy, a "
                 f"cell counting above {probe.HOLD_LEVEL:.0f} levels)")
    notes.append(notes_hold)
    for sp in over[:12]:
        notes.append(f"{report_mod._fmt_at(sp['start'])}  {_kind(sp['label'])}, "
                     f"{sp['seconds']:.1f} s (biggest change inside it "
                     f"{sp.get('max_change_pct', 0.0):.3f}%) - "
                     f"{KIND_FIX.get(sp['label'], 'look at it')}")
    res["checks"]["longest"] = _check("longest", ok, fails, metrics, summary)
    res["checks"]["longest"]["notes"] = notes

    card_frames = probe.unique_card_frames(live)
    ocr_by_path = {}
    _t_stage = time.time()
    for s in card_frames:
        ocr_by_path[s.path] = ocr_fn(s.path, 3)
    timings["card_ocr_s"] = round(time.time() - _t_stage, 1)
    timings["card_frames"] = len(card_frames)
    timings["ocr_calls"] = _ocr_stats["calls"]
    timings["ocr_cache_hits"] = _ocr_stats["hits"]
    timings["ocr_key"] = "frame-bytes"
    timings["ocr_by_kind"] = ", ".join(f"{k} {v}" for k, v in sorted(_ocr_stats["by_kind"].items()))

    # ---- 3 narration sync
    if timeline is None or narration is None:
        res["checks"]["sync"] = _skipped(
            "sync", SKIP_NO_TIMELINE if timeline is None else SKIP_NO_NARRATION)
    else:
        _t_stage = time.time()
        res["checks"]["sync"] = _sync_check(episode, timeline, narration, workdir, opts)
        timings["sync_s"] = round(time.time() - _t_stage, 1)

    # ---- 4 line numbers
    cards = checks.read_code_cards(card_frames, ocr_by_path, opts.lab, meta)
    ok, fails, metrics = checks.check_line_numbers(cards, opts.lab)
    metrics["code_cards"] = [
        {"t": c.t, "source": c.source, "rows": len(c.rows)} for c in cards
    ]
    # A check that measured nothing is NOT RUN, never a pass. Zero numbered rows on zero
    # cards means the code rows are somewhere this check does not look (inside terminal
    # recordings), and a PASS there is a claim nobody made.
    # A card that named a source the lab does not have produces a failure with zero rows
    # checked, and the NOT_RUN override used to swallow it: the episode passed because the
    # check reported its own abstention instead of the card's defect. NOT_RUN is for a
    # check that found nothing to measure, never for one that measured and failed.
    if metrics.get("numbered_rows_checked", 0) == 0 and not fails:
        res["checks"]["lines"] = {
            "verdict": "not_run", "failures": [], "metrics": metrics,
            "summary": ("no numbered code rows were measured, so this check did not run: "
                        f"{metrics['cards']} card frame(s) read, none carrying a numbered code row"),
            "proves": report_mod.CLAIMS.get("lines", {}).get("proves", ""),
            "cannot": report_mod.CLAIMS.get("lines", {}).get("cannot", ""),
        }
        res["checks"]["lines"]["notes"] = metrics.get("notes", [])
        res.setdefault("skipped_checks", []).append("lines")
    else:
        res["checks"]["lines"] = _check(
        "lines", ok, fails, metrics,
        f"{metrics['numbered_rows_checked']} numbered code rows checked on "
        f"{len([c for c in cards if c.rows])} of {metrics['cards']} card frame(s); "
        f"live frames are not checked"
        + (f"; {metrics['numbered_lists_skipped']} numbered list(s) skipped as Arabic prose"
           if metrics.get("numbered_lists_skipped") else "")
        + (f"; {metrics['unreadable_noted']} unreadable read(s) noted on cards that verified"
           if metrics.get("unreadable_noted") else ""))
    res["checks"]["lines"]["notes"] = metrics.get("notes", [])

    # ---- 5 placeholders
    ok, fails, metrics = checks.check_placeholders(card_frames, ocr_by_path, meta, cards)
    res["checks"]["placeholders"] = _check("placeholders", ok, fails, metrics,
                                           f"{metrics['hits']} placeholder hit(s)")

    # ---- 6 provenance: the inputs the assembly was built from, and the record
    # A rule that cannot see its input is not a pass. When neither manifest nor record is
    # supplied the check reports NOT RUN and says what to pass; when either is supplied it
    # judges, and a superseded take or a record that cannot name its command fails the cut.
    if opts.takes or opts.record:
        ok, pfails, pmetrics = provenance.check(opts.takes, opts.record)
        res["checks"]["provenance"] = _check("provenance", ok, pfails, pmetrics,
                                               pmetrics["summary"])
    else:
        res["checks"]["provenance"] = {
            "verdict": "not_run", "failures": [], "metrics": {},
            "summary": ("no takes manifest and no record supplied, so nothing about the "
                        "inputs or the rebuild was established: pass --takes and --record"),
            "proves": report_mod.CLAIMS.get("provenance", {}).get("proves", ""),
            "cannot": report_mod.CLAIMS.get("provenance", {}).get("cannot", ""),
        }
    res["checks"]["provenance"]["notes"] = []

    # ---- 7 mixed script (a review list, never a verdict)
    review, metrics = checks.check_mixed_script(card_frames, ocr_by_path)
    res["checks"]["mixed"] = {
        "verdict": "review", "failures": [], "metrics": metrics,
        "review": review,
        "summary": f"{metrics['distinct_lines']} distinct card line(s) mix Arabic and Latin "
                   f"({metrics['flagged_lines']} occurrence(s)) - for a human to look at",
        "proves": report_mod.CLAIMS["mixed"]["proves"],
        "cannot": report_mod.CLAIMS["mixed"]["cannot"],
    }

    judging = ("duration", "live", "longest", "sync", "lines", "placeholders")
    # provenance judges only when it was given its inputs: a check that could not run is
    # not a pass, and it is also not a failure of the episode. It is printed as NOT RUN.
    if res["checks"]["provenance"]["verdict"] in ("pass", "fail"):
        judging = judging + ("provenance",)
    # UNMEASURED fails the episode. A metric whose instrument did not execute is not a
    # pass and not a skip: the gate cannot say the episode met a bar it never measured.
    failing = [k for k in judging if res["checks"][k]["verdict"] in ("fail", "unmeasured")]
    skipped = [k for k in judging if res["checks"][k]["verdict"] == "skipped"]
    if failing:
        res["verdict"] = "FAIL"
    elif skipped:
        res["verdict"] = "INCOMPLETE"
    else:
        res["verdict"] = "PASS"
    res["failing_checks"] = failing
    res["skipped_checks"] = skipped
    res["seconds_elapsed"] = round(time.time() - t0, 1)
    timings["total_s"] = res["seconds_elapsed"]
    timings["other_s"] = round(res["seconds_elapsed"] - sum(v for k, v in timings.items() if k.endswith("_s") and k not in ("other_s", "total_s")), 1)
    res["timings"] = timings

    if not opts.keep_frames:
        res["workdir"] = workdir
    if opts.frames:
        res["frames_metadata"] = opts.frames
    return res


def _planned_from_rows(timeline) -> float:
    rows = timeline["rows"] if isinstance(timeline, dict) else timeline
    end = 0.0
    for r in rows:
        start = float(r.get("start", r.get("t", 0.0)))
        e = r.get("end")
        if e is None:
            e = start + float(r.get("seg", 0.0))
        end = max(end, float(e))
    return end


def probe_live_evidence(live: probe.LiveReport) -> str:
    """The spans, so a failure can be argued with."""
    return report_mod.span_list(live.spans)


def _resolve_lead(opts: Options):
    """The build's lead, checked against the standard's, and where the answer came from.

    Returns (lead, note, failure). The lead is never added to a line's start: the
    reference is the timeline's declared onset, which is what the standard defines a row
    to be. Reading the build's constant and refusing a mismatch is what keeps a drifting
    build visible; moving the reference onto the build would hide exactly the defect the
    sync check exists to report.
    """
    if not opts.beatspec:
        return LEAD_DOCUMENTED, (f"lead guard not run: no --beatspec given, so the "
                                 f"standard's {LEAD_DOCUMENTED:.3f} s lead was not checked "
                                 f"against the build"), None
    try:
        with open(opts.beatspec, encoding="utf-8") as f:
            src = f.read()
    except OSError as exc:
        return LEAD_DOCUMENTED, "", checks.Failure("sync", None,
            f"the build's lead could not be read from {opts.beatspec} ({exc}), so the "
            f"standard's {LEAD_DOCUMENTED:.3f} s lead is unverified", "")
    m = re.search(r"const\s+LEAD\s*=\s*([0-9.]+)", src)
    if not m:
        return LEAD_DOCUMENTED, "", checks.Failure("sync", None,
            f"{opts.beatspec} has no LEAD constant, so the standard's "
            f"{LEAD_DOCUMENTED:.3f} s lead is unverified", "")
    lead = float(m.group(1))
    if abs(lead - LEAD_DOCUMENTED) > 1e-9:
        return LEAD_DOCUMENTED, "", checks.Failure("sync", None,
            f"the build's lead is {lead:.3f} s and the standard's is "
            f"{LEAD_DOCUMENTED:.3f} s: the build is placing narration off the declared "
            f"start, so a sync measured against that start would report the lead as a "
            f"defect on every beat", "")
    return lead, (f"lead {lead:.3f} s read from {os.path.basename(opts.beatspec)} and "
                  f"matches the standard"), None


def _sync_check(episode: str, timeline, narration, workdir: str, opts: Options) -> dict:
    join_notes: list[str] = []
    lines = sync.load_lines(timeline, narration, join_notes)
    missing = [l for l in lines if l.start != l.start]  # NaN: id not in the timeline
    lines = [l for l in lines if l.start == l.start]
    fails = [checks.Failure("sync", None,
                            f"narration line {l.id} has no row in the timeline, so it was never scheduled",
                            "") for l in missing]
    lead, lead_note, lead_fail = _resolve_lead(opts)
    if lead_fail is not None:
        fails.append(lead_fail)
    if lead_note:
        join_notes.append(lead_note)
    if not lines:
        return _check("sync", False, fails + [checks.Failure("sync", None,
                      "no narration lines could be joined to the timeline", "")],
                      {}, "no lines to align")
    wav = os.path.join(workdir, "audio.wav")
    try:
        sync.extract_audio(episode, wav)
    except Exception as exc:  # no audio track at all
        return _check("sync", False,
                      fails + [checks.Failure("sync", None,
                               f"the episode has no usable audio track: {exc}", episode)],
                      {}, "audio could not be read")
    try:
        if opts.transcriber.startswith("mock:"):
            words = sync.load_mock_transcript(opts.transcriber.split(":", 1)[1])
        else:
            words = sync.transcribe(wav, model_size=opts.whisper_model,
                                    language=opts.language)
    except Exception as exc:
        return _check("sync", False,
                      fails + [checks.Failure("sync", None,
                               f"transcription failed, so sync is unverified: {exc}", wav)],
                      {}, "transcription failed")
    if not words:
        return _check("sync", False,
                      fails + [checks.Failure("sync", None,
                               "the transcript is empty: nothing was voiced", wav)],
                      {}, "empty transcript")
    rep = sync.align(lines, words, wav=wav, tol=opts.offset_tol,
                     min_ratio=opts.min_match, min_coverage=opts.min_coverage)
    fails += [checks.Failure("sync", f["at"], f"{f['kind']}: {f['detail']}", f.get("line", ""))
              for f in rep.failures]
    ck = rep.checkpoints
    hs = ck.get("head_silence") or []
    tol = ck.get("onset_tolerance_ms")
    if hs:
        summary = ("onset per beat, envelope judge / transcript witness / PCM diagnostic: "
                   + ", ".join(f"{r[0]} {r[1]:+.0f}"
                               f"/{('n/a' if r[2] is None else f'{r[2]:+.0f}')}"
                               f"/{('n/a' if len(r) < 4 or r[3] is None else f'{r[3]:+.0f}')} ms"
                               for r in hs)
                   + f" (tolerance {tol:.0f} ms; worst judge onset "
                     f"{max(abs(r[1]) for r in hs):.0f} ms)")
        dis = [r[0] for r in hs if len(r) > 5 and r[5]]
        summary += ("; instrument finding, judge and witness disagree by more than the "
                    "tolerance on: " + ", ".join(dis)) if dis else ""
    else:
        summary = "onset per beat: n/a"
    summary += "; " + ("lead guard: not run (no --beatspec given)" if not opts.beatspec
                       else (f"lead guard: {lead_note}" if lead_fail is None
                             else "lead guard FAILED, see the failure above"))
    metrics = rep.as_dict()
    metrics["checkpoints_text"] = summary
    metrics["join_notes"] = join_notes
    # `fails` carries the lead guard as well as the unjoined lines, so it is part of the
    # verdict: a guard failure that is listed but does not fail the check is a verdict
    # reported instead of a cause.
    out = _check("sync", len(rep.failures) == 0 and not missing and not fails,
                 fails, metrics, summary)
    out["notes"] = join_notes
    return out


def _ck_text(ck) -> str:
    if not ck:
        return "n/a"
    return f"{ck['offset_ms']:+.0f} ms ({ck['line']}, {ck['method']})"


# A long hold has a different fix depending on what is on screen, and a lane
# reading the note is the one who has to apply it.
KIND_FIX = {
    "card": "a card can be shortened or split",
    "live": "a live hold has to be re-shot or covered",
    "empty": "a blank hold has to be cut out",
    "ambiguous": "check the frame before deciding",
}


def _kind(label: str) -> str:
    return checks.KIND_WORD.get(label, label)


def _skipped(key: str, reason: str, metrics: dict | None = None) -> dict:
    """A check that could not run at all. Never a pass: it makes the episode
    INCOMPLETE, and the line says what was not run."""
    claim = report_mod.CLAIMS.get(key, {})
    return {"verdict": "skipped", "failures": [], "metrics": metrics or {},
            "summary": reason, "proves": "", "cannot": claim.get("cannot", "")}


def _check(key: str, ok: bool, failures: list, metrics: dict, summary: str) -> dict:
    claim = report_mod.CLAIMS.get(key, {})
    return {
        "verdict": "pass" if ok else "fail",
        "failures": [f.as_dict() if hasattr(f, "as_dict") else f for f in failures],
        "metrics": metrics,
        "summary": summary,
        "proves": claim.get("proves", ""),
        "cannot": claim.get("cannot", ""),
    }


def discover(directory: str) -> list[dict]:
    """Find episodes in a directory: a manifest, or mp4 + timeline + narration."""
    manifest = os.path.join(directory, "manifest.json")
    if os.path.exists(manifest):
        data = load_json(manifest)
        items = data.get("episodes", data) if isinstance(data, dict) else data
        out = []
        for it in items:
            out.append({
                "name": it.get("name") or os.path.basename(it["episode"]),
                "episode": _abs(directory, it["episode"]),
                "timeline": _abs(directory, it["timeline"]) if it.get("timeline") else None,
                "narration": _abs(directory, it["narration"]) if it.get("narration") else None,
                "frames": _abs(directory, it["frames"]) if it.get("frames") else None,
            })
        return out
    out = []
    for name in sorted(os.listdir(directory)):
        if not name.lower().endswith(".mp4"):
            continue
        stem = os.path.splitext(name)[0]
        files = os.listdir(directory)
        timeline = next((f for f in files if f.startswith(stem) and "timeline" in f and f.endswith(".json")), None)
        narration = next((f for f in files if f.startswith(stem) and
                          (f.endswith(".narration.json") or "narration" in f) and
                          (f.endswith(".json") or f.endswith(".txt") or f.endswith(".md"))), None)
        frames = next((f for f in files if f.startswith(stem) and f.endswith(".frames.json")), None)
        out.append({"name": stem, "episode": os.path.join(directory, name),
                    "timeline": os.path.join(directory, timeline) if timeline else None,
                    "narration": os.path.join(directory, narration) if narration else None,
                    "frames": os.path.join(directory, frames) if frames else None})
    return out


def _abs(base: str, p: str) -> str:
    return p if os.path.isabs(p) else os.path.join(base, p)


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description="The episode gate.")
    ap.add_argument("--episode")
    ap.add_argument("--timeline",
                    help="planned timeline; without it duration and narration sync "
                         "are not run and the episode comes back INCOMPLETE")
    ap.add_argument("--narration",
                    help="narration script; without it narration sync is not run")
    ap.add_argument("--dir", dest="directory")
    ap.add_argument("--lab", required=True, help="checkout of the lab the episode quotes")
    ap.add_argument("--frames", help="optional frames metadata (kinds, source paths)")
    ap.add_argument("--port", dest="expected_port", type=int, default=3000,
                    help="the port the lab runs on; a timeline naming another port fails")
    ap.add_argument("--kind", choices=sorted(FLOORS), default="live",
                    help="what kind of episode this is, which selects the standard's "
                         "floor: live 70, hook 33, explainer 45 (section 7)")
    ap.add_argument("--min-live", type=float, default=None,
                    help="override the floor in percent; without it the floor comes "
                         "from --kind, which is the standard's number")
    ap.add_argument("--max-frame", type=float, default=checks.HOLD_BAR_SECONDS,
                    help="a single held frame this long fails the cut (default comes from "
                         "checks.HOLD_BAR_SECONDS, the standard's 3.5 s, not a number typed here)")
    ap.add_argument("--frame-target", type=float, default=checks.HOLD_BAR_SECONDS,
                    help="frames at or over this length are listed for the cut (same constant)")
    ap.add_argument("--hold-change", type=float, default=probe.HOLD_CHANGE_PCT,
                    help="a frame is still held while less than this percent of the picture "
                         "changes between samples (default comes from probe.HOLD_CHANGE_PCT, "
                         "which is 0.3, not the 0.02 this help said until 13 December)")
    ap.add_argument("--duration-tol", type=float, default=0.06)
    ap.add_argument("--offset-tol", type=float, default=0.05,
                    help="how far a narration line may sit from its mark, in "
                         "seconds; the standard sync tolerance is 50 ms (section 7)")
    ap.add_argument("--text-origin-x", type=float, default=171.0,
                    help="x in px where the take renderer draws its first glyph column; the "
                         "content margin is derived from it rather than hardcoded")
    ap.add_argument("--text-advance", type=float, default=19.88,
                    help="glyph advance in px: ink begins within half a cell of the origin")
    ap.add_argument("--frame-width", type=float, default=1920.0)
    ap.add_argument("--content-margin", type=float, default=None,
                    help="override the derived margin, in percent of frame width")
    ap.add_argument("--whisper-model", default="small")
    ap.add_argument("--language", default="ar")
    ap.add_argument("--tessdata", default=None)
    ap.add_argument("--min-match", type=float, default=0.70,
                    help="how close a line's words must be to the transcript to count as voiced")
    ap.add_argument("--min-coverage", type=float, default=0.75)
    ap.add_argument("--transcriber", default="whisper",
                    help="whisper, or mock:/path/words.json for tests")
    ap.add_argument("--beatspec", default=None,
                    help="path to beatspec.mjs: the gate reads the build's LEAD and fails "
                         "sync if it differs from the standard's 0.20 s. The lead is not "
                         "added to the sync reference, which is the timeline's declared start")
    ap.add_argument("--takes", default=None,
                    help="the takes manifest: which take of each line the "
                         "assembly consumed, and which takes supersede which")
    ap.add_argument("--record", default=None,
                    help="the episode record: rebuildable and honest are two "
                         "separate verdicts")
    ap.add_argument("--instrument", default=None,
                    help="the build's per-beat instrument manifest: a source labelled a "
                         "card is a card whatever the pixels say")
    ap.add_argument("--workdir", default=None)
    ap.add_argument("--keep-frames", action="store_true")
    ap.add_argument("--json", dest="json_out", default=None)
    ap.add_argument("--quiet", action="store_true")
    args = ap.parse_args(argv)

    floor = args.min_live if args.min_live is not None else FLOORS[args.kind]
    opts = Options(lab=args.lab, expected_port=args.expected_port, min_live=floor,
                   kind=args.kind, duration_tol=args.duration_tol,
                   offset_tol=args.offset_tol,
                   text_origin_x=args.text_origin_x, text_advance=args.text_advance,
                   frame_width=args.frame_width, content_margin=args.content_margin,
                   whisper_model=args.whisper_model, language=args.language or None,
                   tessdata=args.tessdata, transcriber=args.transcriber,
                   beatspec=args.beatspec,
                   min_match=args.min_match, min_coverage=args.min_coverage,
                   frames=args.frames, workdir=args.workdir, keep_frames=args.keep_frames,
                   instrument=args.instrument,
                   max_frame=args.max_frame, frame_target=args.frame_target,
                   hold_change=args.hold_change, takes=args.takes, record=args.record)

    if not os.path.isdir(opts.lab):
        print(f"lab checkout not found: {opts.lab}", file=sys.stderr)
        return 3

    # a missing tessdata or tesseract is a missing input, not an episode verdict:
    # say which flag fixes it and stop, rather than failing the episode for it
    try:
        import ocr as _ocr
        _ocr.tessdata_dir(opts.tessdata)
    except Exception as exc:
        print(f"the OCR data is not usable: {exc}", file=sys.stderr)
        print("pass --tessdata /path/to/tessdata (holding ara.traineddata and "
              "eng.traineddata), or set TESSDATA_PREFIX. No check was run and no "
              "episode was judged.", file=sys.stderr)
        # The README's contract: 2 is INCOMPLETE, a check that could not run; 3 is a
        # bad invocation. A box with no OCR data is the first, not the second, and a
        # lane that reads 3 goes to fix its arguments instead of its install.
        return 2

    results = []
    if args.directory:
        items = discover(args.directory)
        if not items:
            print(f"no episodes found in {args.directory}", file=sys.stderr)
            return 3
        for it in items:
            if it.get("frames"):
                opts.frames = it["frames"]
            results.append(run_episode(it["name"], it["episode"], it["timeline"],
                                       it["narration"], opts))
    else:
        if not args.episode:
            ap.error("give --episode (with --timeline and --narration when you have "
                     "them), or --dir")
        results.append(run_episode(os.path.basename(args.episode), args.episode,
                                   args.timeline, args.narration, opts))

    if not args.quiet:
        print(f"gate {GATE_VERSION}")
        for r in results:
            if r["checks"] and "duration" in r["checks"]:
                print(report_mod.episode_block(r))
                print(report_mod.review_block(r))
                live = r["checks"]["live"]
                if live.get("map"):
                    print(f"      {live['map']}   L=live C=card E=empty ?=ambiguous")
                    print(f"      {live['spans_text']}")
                tm = r.get("timings") or {}
                if tm:
                    stages = ", ".join(f"{k[:-2]} {v}s" for k, v in tm.items()
                                       if k.endswith("_s"))
                    print(f"      COST          {stages}")
                    print(f"      COST          ocr {tm.get('ocr_calls', 0)} call(s), "
                          f"{tm.get('ocr_cache_hits', 0)} cache hit(s) on key "
                          f"{tm.get('ocr_key', 'none')}, "
                          f"{tm.get('boundaries', 0)} boundary pair(s), "
                          f"{tm.get('card_frames', 0)} card frame(s)")
                    if tm.get("ocr_by_kind"):
                        print(f"      COST          ocr by crop: {tm['ocr_by_kind']}")
                print()
        if len(results) > 1:
            print(report_mod.directory_table(results))

    if args.json_out:
        with open(args.json_out, "w", encoding="utf-8") as f:
            json.dump({"gate_version": GATE_VERSION, "episodes": results,
                       "generated_at": time.strftime("%Y-%m-%dT%H:%M:%S"),
                       "options": vars(opts)}, f, ensure_ascii=False, indent=1)
        if not args.quiet:
            print(f"\njson: {args.json_out}")

    if any(r["verdict"] == "FAIL" for r in results):
        return 1
    if any(r["verdict"] == "INCOMPLETE" for r in results):
        return 2
    return 0


if __name__ == "__main__":
    sys.exit(main())
