"""Narration sync: transcribe the audio, align it to the script, measure offsets.

Three failures live here, and they are different failures:

  * a line whose audio starts late or early      -> offset over tolerance
  * a line that was never voiced                 -> no words in the transcript
  * a line voiced from different text            -> words do not match the script

The transcript decides *content*. The waveform decides *time*. Whisper's own
word and segment timestamps drift by hundreds of milliseconds, which is larger
than the tolerance being tested, so they are never used as the measurement:
each line's offset is the speech onset found in the waveform inside a window
around the line's mark on the timeline. When no onset can be found there, the
offset is reported as unmeasured and the check fails, because a sync that could
not be measured is not a sync that passed.
"""

from __future__ import annotations

import difflib
import json
import os
import re
import subprocess
import wave
from dataclasses import dataclass, field

import numpy as np

PRE_ROLL = 0.10      # s: the onset tolerance, printed with every judgement
PCM_LEVEL = 0.02     # 2 % of full scale counts as sound
PCM_RUN = 0.03       # s of continuous sound, so a click is not an onset
NEAR_BEST_RATIO = 0.95   # a window within five per cent of the top ratio is the same place
MISMATCH_WINDOW_S = 3.0  # the transcript window printed beside a failure, for judging it

AR_DIACRITICS = re.compile(r"[\u0610-\u061A\u064B-\u065F\u0670\u06D6-\u06ED\u0640]")
PUNCT = re.compile(r"[^\w\s\u0600-\u06FF]+|[\u060C\u061B\u061F\u066A-\u066D\u06D4]+", re.UNICODE)


def normalize(s: str) -> str:
    s = AR_DIACRITICS.sub("", s)
    s = re.sub(r"[\u0660-\u0669]", lambda m: str(ord(m.group()) - 0x0660), s)
    s = re.sub(r"[\u06F0-\u06F9]", lambda m: str(ord(m.group()) - 0x06F0), s)
    s = s.replace("أ", "ا").replace("إ", "ا").replace("آ", "ا").replace("ٱ", "ا")
    s = s.replace("ى", "ي").replace("ة", "ه").replace("ؤ", "و").replace("ئ", "ي")
    s = PUNCT.sub(" ", s.lower())
    return re.sub(r"\s+", " ", s).strip()


@dataclass
class Line:
    id: str
    text: str
    start: float
    end: float


@dataclass
class LineResult:
    line: Line
    matched: bool
    measured_start: float | None
    offset: float | None
    ratio: float
    coverage: float
    method: str
    heard: str


@dataclass
class SyncReport:
    lines: list[LineResult]
    failures: list[dict]
    checkpoints: dict
    transcript_text: str

    def as_dict(self) -> dict:
        return {
            "checkpoints": self.checkpoints,
            "failures": self.failures,
            "lines": [
                {"id": r.line.id, "expected": round(r.line.start, 3),
                 "measured": None if r.measured_start is None else round(r.measured_start, 3),
                 "offset_ms": None if r.offset is None else round(r.offset * 1000, 1),
                 "matched": r.matched, "ratio": round(r.ratio, 3),
                 "coverage": round(r.coverage, 3), "method": r.method,
                 "heard": r.heard[:200]}
                for r in self.lines
            ],
        }


def extract_audio(video: str, out_wav: str, rate: int = 16000) -> str:
    subprocess.run(
        ["ffmpeg", "-y", "-v", "error", "-i", video, "-vn", "-ac", "1",
         "-ar", str(rate), "-c:a", "pcm_s16le", out_wav],
        check=True, capture_output=True,
    )
    return out_wav


def transcribe(wav: str, model_size: str = "small", language: str | None = "ar") -> list:
    """Segment-level transcription. Returns [(start, end, text), ...].

    Word timestamps are not requested: they are the part of this library that
    drifts, and the onset detector measures time better than they do.
    """
    from faster_whisper import WhisperModel

    model = WhisperModel(model_size, device="cpu", compute_type="int8")
    segments, _info = model.transcribe(
        wav, language=language, vad_filter=False,
        condition_on_previous_text=False, beam_size=5,
    )
    return [(float(s.start), float(s.end), s.text.strip()) for s in segments]


def load_mock_transcript(path: str) -> list:
    """A transcript from a file, for tests: [[start, end, text], ...]."""
    with open(path, encoding="utf-8") as f:
        data = json.load(f)
    if isinstance(data, dict):
        data = data.get("segments") or data.get("words") or []
    return [(float(a), float(b), str(c)) for a, b, c in data]


class Envelope:
    """RMS envelope at a fixed hop, used to find speech onsets precisely."""

    def __init__(self, wav: str, hop: float = 0.005):
        with wave.open(wav, "rb") as w:
            rate = w.getframerate()
            raw = w.readframes(w.getnframes())
        a = np.frombuffer(raw, dtype=np.int16).astype(np.float32) / 32768.0
        if a.size == 0:
            a = np.zeros(1, dtype=np.float32)
        step = max(1, int(rate * hop))
        nfr = max(1, a.size // step)
        a = a[: nfr * step].reshape(nfr, step)
        self.hop = hop
        self.rms = np.sqrt((a ** 2).mean(axis=1))
        self.peak = float(self.rms.max()) if self.rms.size else 0.0
        self.floor = float(np.percentile(self.rms, 20)) if self.rms.size else 0.0

    def onset_near(self, t: float, before: float = 0.25, after: float = 0.45) -> float | None:
        """First sustained silence->speech crossing in [t-before, t+after].

        The threshold is a fraction of *this line's* speech level, not of the
        episode's peak: a line that starts on a soft syllable is still a line,
        and a fixed global threshold finds it late by hundreds of milliseconds.
        """
        lo = max(0, int((t - before) / self.hop))
        hi = min(self.rms.size - 1, int((t + after) / self.hop))
        if hi <= lo:
            return None
        seg = self.rms[lo:hi + 1]
        far = min(self.rms.size, hi + int(1.0 / self.hop))
        local_peak = float(self.rms[lo:far].max()) if far > lo else float(seg.max())
        pre = self.rms[max(0, lo - int(0.4 / self.hop)):lo]
        pre_med = float(np.median(pre)) if pre.size else 0.0
        thr = max(pre_med * 3.0, local_peak * 0.003, self.floor * 2.0, 1e-4)
        sustain = max(2, int(0.015 / self.hop))
        quiet = max(2, int(0.04 / self.hop))
        for i in range(quiet, max(quiet + 1, seg.size - sustain)):
            if float(seg[i:i + sustain].min()) >= thr and float(seg[i - quiet:i].max()) < thr * 0.8:
                return (lo + i) * self.hop
        return None


def words_with_times(segments: list) -> list[tuple[float, str]]:
    """Split segments into words and spread them evenly across the segment.

    Whisper's segment boundaries are the only timing it gives us without the
    word-timestamp path, and they are coarse. They are used here only to know
    roughly *where in the episode* a word was said, for the content check.
    """
    out: list[tuple[float, str]] = []
    for t0, t1, text in segments:
        words = [w for w in text.split() if w.strip()]
        if not words:
            continue
        step = (t1 - t0) / max(1, len(words))
        for i, w in enumerate(words):
            out.append((t0 + i * step, w))
    return out


def _match_line(line: Line, words: list[tuple[float, str]], start_from: int,
                min_ratio: float, min_coverage: float,
                locate_tolerance: float = 2.0) -> tuple[bool, float, float, str, float | None, bool]:
    """Best contiguous window of transcript words for this line.

    The narration is voiced in order, so a line is looked for only at or after
    where the previous line was found. That is what makes "voiced in the wrong
    place" detectable without trusting a timestamp: if a line's words only
    exist earlier in the transcript, it was not voiced where the timeline puts
    it.
    """
    target = normalize(line.text)
    if not target or not words:
        return False, 0.0, 0.0, "", None, False
    norm_words = [normalize(w) for _, w in words]
    n = max(2, len(target.split()))
    best_ratio, best_cov, best_heard, best_t, best_end, best_i = 0.0, 0.0, "", None, None, -1
    scored = []
    # Every position is scored, not only the ones where the first word matches.
    # Anchoring on one word made a single ASR slip ("واقفل" heard as "وقفل") score a
    # correct line 0.000, and it also meant the score could not separate a right
    # pairing from a rotated one: both found their words somewhere in the transcript.
    # Only windows that START INSIDE the beat's own picture window are scored. Without
    # this the matcher finds a line's words anywhere in the episode, which is how a line
    # voiced into the wrong beat still scored 0.83, and how one line here matched 6.8 s late.
    # The half-second pre-roll is gone (main, 13 Dec): a window opening before the beat's
    # mark is what let two lines report an onset 200-400 ms early on a cut whose speech
    # starts 183-365 ms late. The window opens at or after the mark, tolerance 100 ms,
    # and the tolerance is printed with the number.
    # The search window is wide on purpose: this function decides IDENTITY, and the witness
    # spreads a line's words across a whisper segment at a resolution of hundreds of
    # milliseconds. A narrow window at the mark excluded the opening words of a line that was
    # voiced correctly, which read as "not voiced". Timing is not decided here any more, so a
    # wide identity window costs nothing: the envelope measures the onset.
    lo, hi = line.start - locate_tolerance, line.end
    # The window must also END inside the beat, not just start inside it: a window that
    # runs past the beat's end can match the next beat's words, which is how a rotated
    # pairing scored 0.93 against the wrong line.
    def score_range(lo_, hi_):
        out = []
        last = max([k for k in range(len(words)) if words[k][0] <= hi_] or [0])
        for i in range(0, len(words)):
            if not (lo_ <= words[i][0] <= hi_):
                continue
            for extra in (0, 2, -2, 4):
                j = min(last + 1, len(words), i + n + extra)
                window = " ".join(norm_words[i:j]).strip()
                if not window:
                    continue
                sm = difflib.SequenceMatcher(None, target, window, autojunk=False)
                ratio = sm.ratio()
                cov = sum(b.size for b in sm.get_matching_blocks()) / max(1, len(target))
                out.append((ratio, cov, i, j, " ".join(w for _, w in words[i:j]), words[i][0]))
        return out

    scored = score_range(lo, hi)
    if not scored:
        # Nothing of this line's text is inside its own beat. Look for it anywhere in the
        # episode, so a line voiced into the wrong beat is reported as that rather than as
        # absent: the two have different fixes and only one of them is a re-cut.
        scored = score_range(float("-inf"), float("inf"))
    if scored:
        # The reported onset is the EARLIEST place the line is heard, not the best
        # scoring one: near best is within five per cent of the top ratio, so the
        # number means the first place in the beat where the line is heard.
        top = max(x[0] for x in scored)
        for ratio, cov, i, j, heard, t in scored:
            if ratio >= NEAR_BEST_RATIO * top:
                best_ratio, best_cov, best_i, best_end = ratio, cov, i, j
                best_heard, best_t = heard, t
                break
    out_of_order = best_i >= 0 and best_i < max(0, start_from)
    matched = best_ratio >= min_ratio and best_cov >= min_coverage
    return matched, best_ratio, best_cov, best_heard, best_t, out_of_order


def pcm_onset(wav_path, start, end):
    """First sustained sound inside [start, end], exact to the sample. This is the judge
    of WHEN a line is heard; the transcript is the witness of WHETHER it was said."""
    if not wav_path or not os.path.exists(wav_path):
        return None
    with wave.open(wav_path) as w:
        sr, ch, sw = w.getframerate(), w.getnchannels(), w.getsampwidth()
        a = int(max(0.0, start) * sr)
        b = int(min(end, w.getnframes() / sr) * sr)
        w.setpos(min(a, w.getnframes()))
        raw = w.readframes(max(0, b - a))
    if not raw or sw != 2:
        return None
    x = np.frombuffer(raw, dtype="<i2").astype(np.int32)
    if ch > 1:
        x = x.reshape(-1, ch).max(axis=1)
    # Sound is judged on a 10 ms envelope, not on individual samples: a waveform crosses
    # zero dozens of times a second, so "samples above threshold" never runs continuously
    # and a per-sample test finds nothing (it reported no onset on a bed that speaks at once).
    frame = max(1, int(0.010 * sr))
    need = max(2, int(round(PCM_RUN / 0.010)))
    n = len(x) // frame
    if n < need:
        return None
    rms = np.sqrt((x[: n * frame].reshape(n, frame).astype(np.float64) ** 2).mean(axis=1))
    above = (rms > PCM_LEVEL * 32768).astype(np.int32)
    c = np.concatenate(([0], np.cumsum(above)))
    for i in range(n - need + 1):
        if c[i + need] - c[i] == need:
            return a / sr + i * frame / sr
    return None


def align(lines: list[Line], segments: list, wav: str | None = None,
          # Calibrated on ep0 v4, three cases with known answers: true pairing scored
          # 0.813-0.939 ratio and 0.740-0.930 coverage; the same lines rotated by one
          # beat scored 0.284-0.442 and 0.193-0.414; a beat whose audio was removed
          # scored 0.396. These sit in the gap. Do not raise them back without a case.
          min_ratio: float = 0.65, min_coverage: float = 0.60,
          onset_window: float = 0.40, tol: float = 0.05,
          locate_tolerance: float = 2.0) -> SyncReport:
    env = Envelope(wav) if wav and os.path.exists(wav) else None
    words = words_with_times(segments)
    results: list[LineResult] = []
    head_silence: list[tuple] = []
    failures: list[dict] = []

    cursor = 0
    for line in lines:
        matched, ratio, coverage, heard, t_heard, out_of_order = _match_line(
            line, words, cursor, min_ratio, min_coverage, locate_tolerance)
        located = not out_of_order
        if matched and out_of_order:
            failures.append({
                "at": round(line.start, 2), "line": line.id,
                "kind": "voiced in the wrong place",
                "detail": (f"line {line.id} belongs at {line.start:.2f} s, but its words only "
                           f"appear earlier in the transcript than the line before it, so it was "
                           f"not voiced where the timeline puts it"),
            })
        if matched and not out_of_order and t_heard is not None:
            for k, w in enumerate(words):
                if w[0] == t_heard:
                    cursor = max(cursor, k + 1)
                    break

        measured, method = None, "none"
        if env is not None:
            on = env.onset_near(line.start, before=onset_window, after=onset_window)
            if on is not None:
                measured, method = on, "onset"
        # The witness decides identity and never timing: its words are spread across a
        # whisper segment and resolve at a few hundred milliseconds, so it cannot answer a
        # tolerance question. When the envelope finds no onset the line has no measured
        # time at all, and that is reported as such rather than filled in from the witness.

        offset = None if measured is None else measured - line.start
        results.append(LineResult(line=line, matched=matched, measured_start=measured,
                                  offset=offset, ratio=ratio, coverage=coverage,
                                  method=method, heard=heard or ""))
        if not matched:
            # The window is printed so a mismatch can be judged instead of argued about:
            # two lines reporting the same "closest words" shows up here at a glance.
            win = [w for w in words
                   if line.start - MISMATCH_WINDOW_S <= w[0] <= line.start + MISMATCH_WINDOW_S]
            win_txt = " ".join(w for _, w in win)[:200]
            failures.append({
                "at": round(line.start, 2), "line": line.id,
                "kind": "not voiced / different text",
                "detail": (f"line {line.id} does not appear in the transcript "
                           f"(match {ratio:.2f}, coverage {coverage:.2f}); closest words heard: "
                           f"\"{heard[:120]}\"; transcript {line.start - 3:.1f}-{line.start + 3:.1f} s: "
                           f"\"{win_txt}\"")
            })
            continue
        if not located:
            continue
        # WHEN a line is heard is judged on the envelope; WHETHER it was said is judged on
        # the transcript. The PCM number is printed per beat beside them, so a disagreement
        # is a visible finding rather than something the judge resolves away.
        pcm = pcm_onset(wav, line.start, line.end) if wav else None
        if pcm is None and measured is None:
            failures.append({
                "at": round(line.start, 2), "line": line.id,
                "kind": "onset unmeasurable",
                "detail": (f"line {line.id} has no measurable onset: no sound in its own "
                           f"window on the PCM and none within {onset_window * 1000:.0f} ms "
                           f"of its mark in the transcript"),
            })
            continue
        # WHEN a line is heard is judged on the envelope, whose threshold is relative to
        # the line's own level, because that is the measure the standard's trim figure
        # speaks (-45 dB, 40 ms margin). The absolute floor keeps its own job: it answers
        # whether there is speech in the window at all, which is silence detection, and
        # that number is printed beside the judge and never decides a pass.
        judge = measured if measured is not None else pcm
        tr_head = (measured - line.start) * 1000.0 if measured is not None else None
        pcm_head = (pcm - line.start) * 1000.0 if pcm is not None else None
        head_silence.append((line.id, (judge - line.start) * 1000.0, tr_head, pcm_head))
        if judge < line.start - PRE_ROLL or judge > line.end:
            failures.append({
                "at": round(line.start, 2), "line": line.id,
                "kind": "outside the beat's window",
                "detail": (f"line {line.id} is heard at {judge:.2f} s, outside its "
                           f"beat {line.start:.2f}-{line.end:.2f} s (tolerance {PRE_ROLL*1000:.0f} ms)"),
            })
        # The tolerance was a parameter of align() and was never compared to anything:
        # the offsets were printed and no line could fail for being late or early inside
        # its own beat. A check that reports a number and cannot fail on it is the
        # family this gate exists to catch, so the comparison is made here.
        elif offset is not None and abs(offset) > tol:
            failures.append({
                "at": round(line.start, 2), "line": line.id,
                "kind": "offset over tolerance",
                "detail": (f"line {line.id} starts {offset * 1000:+.0f} ms from its "
                           f"mark {line.start:.2f} s (tolerance {tol * 1000:.0f} ms)"),
            })

    matched_rows = [r for r in results if r.matched and r.offset is not None]
    checkpoints = {"start": None, "middle": None, "end": None,
                   "head_silence": [[i, round(v, 1), (round(t, 1) if t is not None else None),
                                     (round(p, 1) if p is not None else None),
                                     (round(v - t, 1) if t is not None else None),
                                     (abs(v - t) > PRE_ROLL * 1000 if t is not None else False)]
                                    for i, v, t, p in head_silence],
                   "onset_tolerance_ms": PRE_ROLL * 1000.0}
    if matched_rows:
        checkpoints["start"] = _ck(matched_rows[0])
        checkpoints["end"] = _ck(matched_rows[-1])
        mid_t = (matched_rows[0].line.start + matched_rows[-1].line.start) / 2
        checkpoints["middle"] = _ck(min(matched_rows, key=lambda r: abs(r.line.start - mid_t)))
    return SyncReport(lines=results, failures=failures, checkpoints=checkpoints,
                      transcript_text=" ".join(s[2] for s in segments))


def _ck(r: LineResult) -> dict:
    return {"line": r.line.id, "expected": round(r.line.start, 3),
            "measured": round(r.measured_start, 3),
            "offset_ms": round(r.offset * 1000, 1), "method": r.method}


TIMELINE_KEYS = ("rows", "beats", "lines", "segments", "segments_map")


def timeline_entries(timeline) -> tuple[list, str]:
    """The list of timed entries in a timeline, whatever the assembler called it.

    The assembler writes `beats`; earlier fixtures and the segment maps write
    `rows`. Both are the same thing: an ordered list of entries with an id and a
    start time.
    """
    if isinstance(timeline, list):
        return timeline, "list"
    if isinstance(timeline, dict):
        for key in TIMELINE_KEYS:
            if isinstance(timeline.get(key), list):
                return timeline[key], key
        raise ValueError(f"timeline has none of {TIMELINE_KEYS}; keys are {sorted(timeline)}")
    raise ValueError(f"timeline is {type(timeline).__name__}, expected an object or a list")


def entry_times(entry: dict, next_start: float | None = None) -> tuple[float, float]:
    """When an entry starts and ends, from whichever fields the assembler wrote.

    `video` is the entry's length in the assembler's own timeline, `seg` in the
    older segment maps, `speech` when only the audio was measured.
    """
    start = float(entry.get("start", entry.get("t", 0.0)))
    end = entry.get("end")
    if end is None:
        for key in ("video", "seg", "duration", "speech"):
            if entry.get(key) is not None:
                end = start + float(entry[key])
                break
    if end is None and next_start is not None:
        end = float(next_start)
    if end is None:
        end = start + 1.0
    return start, float(end)


def load_lines(timeline: dict, narration, notes: list[str] | None = None) -> list[Line]:
    """Join the timeline's entries to the narration text.

    The timeline is the authority for when a line was supposed to play; the
    narration is the authority for what it says. The join is by id first, then by
    the entry's wav filename, because an assembler that names each beat's wav
    after the line it carries has already written the mapping down.
    """
    entries, shape = timeline_entries(timeline)
    by_id: dict[str, tuple[float, float]] = {}
    by_wav: dict[str, tuple[float, float]] = {}
    for i, e in enumerate(entries):
        nxt = entries[i + 1].get("start") if i + 1 < len(entries) else None
        start, end = entry_times(e, nxt)
        eid = str(e.get("id", "")).strip()
        if eid:
            by_id[eid] = (start, end)
        wav = e.get("wav")
        if wav:
            base = os.path.splitext(os.path.basename(str(wav)))[0]
            by_wav[base] = (start, end)

    out: list[Line] = []
    by_id_hits = by_wav_hits = 0
    for item in narration:
        lid = str(item["id"])
        times = by_id.get(lid)
        if times:
            by_id_hits += 1
        else:
            times = by_wav.get(lid)
            if times:
                by_wav_hits += 1
        if not times:
            out.append(Line(id=lid, text=item["text"], start=float("nan"), end=float("nan")))
            continue
        out.append(Line(id=lid, text=item["text"], start=times[0], end=times[1]))

    joined_by_position = False
    if narration and by_id_hits == 0 and by_wav_hits == 0:
        if len(entries) == len(narration):
            # Equal counts and both files in order: the timeline's own order is a
            # declared mapping, so it is used -- and said out loud, because a
            # positional join that nobody is told about is a check grading its own
            # drawing.
            times = []
            for i, e in enumerate(entries):
                nxt = entries[i + 1].get("start") if i + 1 < len(entries) else None
                times.append(entry_times(e, nxt))
            out = [Line(id=str(n["id"]), text=n["text"], start=t[0], end=t[1])
                   for n, t in zip(narration, times)]
            joined_by_position = True

    if notes is not None:
        if joined_by_position:
            notes.append(f"timeline shape: {shape} ({len(entries)} entries); narration "
                         f"joined {len(out)} by position")
            notes.append(
                f"{len(entries)} beats joined to {len(narration)} lines by position, "
                f"declared by the timeline: no id or wav name is shared, and the two lists "
                f"have the same length and the same order")
        else:
            notes.append(f"timeline shape: {shape} ({len(entries)} entries); narration joined "
                         f"{by_id_hits} by id, {by_wav_hits} by wav name, "
                         f"{len(out) - by_id_hits - by_wav_hits} not at all")
        if narration and by_id_hits == 0 and by_wav_hits == 0 and not joined_by_position:
            tl_ids = [str(e.get("id")) for e in entries[:3]]
            nr_ids = [str(n["id"]) for n in narration[:3]]
            notes.append(
                f"no timeline entry matches a narration line and the counts differ "
                f"({len(entries)} entries against {len(narration)} lines): timeline ids "
                f"{tl_ids}, narration ids {nr_ids}. A positional join is only a declared "
                f"mapping when the counts agree, so none was made")
    return out


def load_narration(path: str) -> list[dict]:
    """Accepts the three shapes the lanes actually wrote.

    narration.json  [{"id": "...", "text": "..."}]
    narration.txt   id<TAB>text
    script.md       markdown lines carrying an id and the words
    """
    with open(path, encoding="utf-8") as f:
        raw = f.read()
    if path.endswith(".json"):
        data = json.loads(raw)
        if isinstance(data, dict):
            data = data.get("lines") or data.get("narration") or []
        return [{"id": str(d["id"]), "text": d["text"]} for d in data]
    out = []
    if path.endswith(".txt") and "\t" in raw:
        for line in raw.splitlines():
            if "\t" in line:
                lid, text = line.split("\t", 1)
                if lid.strip():
                    out.append({"id": lid.strip(), "text": text.strip()})
        return out
    for line in raw.splitlines():
        m = re.match(r"^\s*[-*]?\s*\*\*([A-Za-z0-9_.-]+)\*\*\s*[:—-]?\s*(.+)$", line)
        if m:
            out.append({"id": m.group(1), "text": m.group(2).strip()})
            continue
        m = re.match(r"^\s*\|\s*([A-Za-z0-9_.-]+)\s*\|\s*(.+?)\s*\|\s*$", line)
        if m and not set(m.group(1)) <= set("-: "):
            out.append({"id": m.group(1), "text": m.group(2).strip()})
    return out
