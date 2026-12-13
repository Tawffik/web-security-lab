"""The lead guard, and the mock transcriber it is delivered beside.

What these tests are for, one line each:

  guard_absent_...      no --beatspec is a note, not a failure: the guard is optional input
  guard_accepts_...     a build whose lead matches the standard passes and names its file
  guard_refuses_...     a build whose lead is 0.30 s fails sync and says both numbers
  guard_refuses_no_...  a beatspec with no LEAD constant fails rather than silently passing
  guard_refuses_miss... a beatspec that cannot be read fails rather than silently passing
  reference_does_...    the guard moves nothing: the line starts handed to the aligner are
                        the timeline's declared starts, before and after a passing guard
  mock_..._resolves     --transcriber mock: goes through sync.load_mock_transcript, which is
                        the one-line fix; before it, the AttributeError was swallowed as
                        "transcription failed" and sync reported a verdict instead of a cause
  lead_mismatch_...     end to end through _sync_check: the mismatch is a sync failure
  absent_beatspec_...   end to end: no beatspec leaves the sync verdict untouched
"""
import os
import shutil
import tempfile
import unittest
import wave

import numpy as np

import gate
import sync

SR = 16000
DECLARED = [1.0, 5.0, 9.0]
LINES = [("l1", "alpha beta gamma delta"), ("l2", "epsilon zeta eta"), ("l3", "theta iota kappa")]


def write_wav(path, onsets, dur=12.0):
    n = int(dur * SR)
    x = np.zeros(n, dtype=np.int16)
    for on in onsets:
        a = int(on * SR)
        b = min(n, a + int(0.30 * SR))
        t = np.arange(b - a) / SR
        x[a:b] = (0.5 * 32767 * np.sin(2 * np.pi * 220 * t)).astype(np.int16)
    with wave.open(path, "wb") as w:
        w.setnchannels(1)
        w.setsampwidth(2)
        w.setframerate(SR)
        w.writeframes(x.tobytes())
    return path


def words_at(onsets):
    out = []
    for (_lid, text), on in zip(LINES, onsets):
        words = text.split()
        step = 0.30 / len(words)
        for i, w in enumerate(words):
            out.append([round(on + i * step, 3), round(on + (i + 1) * step, 3), w])
    return out


class Base(unittest.TestCase):
    def setUp(self):
        self.dir = tempfile.mkdtemp(prefix="lead-")
        self.addCleanup(shutil.rmtree, self.dir, True)

    def beatspec(self, text, name="beatspec.mjs"):
        path = os.path.join(self.dir, name)
        with open(path, "w", encoding="utf-8") as f:
            f.write(text)
        return path

    def opts(self, **kw):
        return gate.Options(lab=self.dir, **kw)


class GuardUnit(Base):
    def test_guard_absent_beatspec_is_a_note_not_a_failure(self):
        lead, note, fail = gate._resolve_lead(self.opts())
        self.assertIsNone(fail)
        self.assertEqual(lead, gate.LEAD_DOCUMENTED)
        self.assertIn("not run", note)

    def test_guard_accepts_the_documented_lead(self):
        p = self.beatspec("export const LEAD = 0.20; // section 12\n")
        lead, note, fail = gate._resolve_lead(self.opts(beatspec=p))
        self.assertIsNone(fail)
        self.assertAlmostEqual(lead, 0.20)
        self.assertIn("beatspec.mjs", note)
        self.assertIn("matches the standard", note)

    def test_guard_refuses_a_different_lead(self):
        p = self.beatspec("export const LEAD = 0.30;\n")
        lead, _note, fail = gate._resolve_lead(self.opts(beatspec=p))
        self.assertIsNotNone(fail)
        self.assertIn("0.300", fail.detail)
        self.assertIn("0.200", fail.detail)
        self.assertAlmostEqual(lead, gate.LEAD_DOCUMENTED)  # falls back, does not adopt

    def test_guard_refuses_a_beatspec_with_no_lead(self):
        p = self.beatspec("export const TAIL = 0.30;\n")
        _lead, _note, fail = gate._resolve_lead(self.opts(beatspec=p))
        self.assertIsNotNone(fail)
        self.assertIn("no LEAD constant", fail.detail)

    def test_guard_refuses_a_missing_beatspec(self):
        _lead, _note, fail = gate._resolve_lead(
            self.opts(beatspec=os.path.join(self.dir, "nope.mjs")))
        self.assertIsNotNone(fail)
        self.assertIn("could not be read", fail.detail)


class EndToEnd(Base):
    """_sync_check on a wav whose speech sits exactly on the timeline's declared starts."""

    def setUp(self):
        super().setUp()
        # not audio.wav: the gate writes that name into the workdir, and a copy onto itself
        self.wav = write_wav(os.path.join(self.dir, "src.wav"), DECLARED)
        self.mock = os.path.join(self.dir, "words.json")
        import json
        with open(self.mock, "w", encoding="utf-8") as f:
            json.dump(words_at(DECLARED), f)
        # The gate extracts audio from the episode; the fixture's audio is the file above.
        self._real = sync.extract_audio
        sync.extract_audio = lambda video, out, rate=16000: shutil.copy(self.wav, out)
        self.addCleanup(lambda: setattr(sync, "extract_audio", self._real))
        self.timeline = {"ep": "t", "beats": [
            {"id": lid, "wav": f"audio/{lid}.wav", "video": 3.5, "start": d}
            for (lid, _), d in zip(LINES, DECLARED)]}
        self.narration = [{"id": lid, "text": text} for lid, text in LINES]

    def run_check(self, **kw):
        opts = self.opts(transcriber="mock:" + self.mock, **kw)
        return gate._sync_check("ep.mp4", self.timeline, self.narration, self.dir, opts)

    def test_reference_does_not_move_and_mock_path_resolves(self):
        out = self.run_check(beatspec=self.beatspec("export const LEAD = 0.20;\n"))
        self.assertEqual(out["verdict"], "pass", out["failures"])
        expected = [r["expected"] for r in out["metrics"]["lines"]]
        self.assertEqual(expected, DECLARED,
                         "the guard must not move the sync reference")
        self.assertIn("lead guard:", out["summary"])
        self.assertIn("matches the standard", out["summary"])
        # every onset is measured at its declared start, not 200 ms before it
        for r in out["metrics"]["lines"]:
            self.assertIsNotNone(r["offset_ms"], r)
            self.assertLessEqual(abs(r["offset_ms"]), 50.0, r)

    def test_mock_transcriber_no_longer_reports_transcription_failed(self):
        out = self.run_check()
        self.assertNotIn("transcription failed", out["summary"])
        self.assertEqual(out["verdict"], "pass", out["failures"])

    def test_absent_beatspec_leaves_sync_untouched(self):
        out = self.run_check()
        self.assertEqual(out["verdict"], "pass", out["failures"])
        self.assertIn("lead guard: not run", out["summary"])

    def test_a_lead_mismatch_fails_the_sync_check(self):
        out = self.run_check(beatspec=self.beatspec("export const LEAD = 0.30;\n"))
        self.assertEqual(out["verdict"], "fail")
        details = " ".join(f["detail"] for f in out["failures"])
        self.assertIn("0.300", details)
        self.assertIn("0.200", details)
        self.assertIn("lead guard FAILED", out["summary"])
        # the guard fails the check without inventing a timing defect: no line is off
        self.assertNotIn("offset over tolerance", details)


if __name__ == "__main__":
    unittest.main()
