#!/usr/bin/env python3
"""Unit tests for the pieces that do not need an episode.

These cover the judgment calls directly, including the Arabic path, which the
end-to-end fixtures cannot exercise because there is no Arabic speech sample on
this box: the gate's Arabic work is normalising and matching a transcript, and
that is tested here against a hand-built Arabic transcript.
"""

import json
import os
import sys
import tempfile
import unittest
import wave

import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.dirname(HERE))

import checks  # noqa: E402
import ocr  # noqa: E402
import probe  # noqa: E402
import sync  # noqa: E402


class TestNormalize(unittest.TestCase):
    def test_diacritics_and_alef(self):
        self.assertEqual(sync.normalize("أَهْلاً بِك"), sync.normalize("اهلا بك"))

    def test_arabic_indic_digits(self):
        self.assertEqual(sync.normalize("سطر ٨١"), "سطر 81")

    def test_punctuation_removed(self):
        self.assertEqual(sync.normalize("args.user_id، بعد كده!"), "args user_id بعد كده")

    def test_ta_marbuta_and_alef_maqsura(self):
        self.assertEqual(sync.normalize("على الحلقة"), sync.normalize("علي الحلقه"))


class TestArabicMatching(unittest.TestCase):
    """The narration is Arabic with English terms inline; the transcript is
    imperfect. These are the three verdicts the matcher has to give."""

    def words(self, segments):
        return sync.words_with_times(segments)

    def line(self, lid, text, start, end):
        return sync.Line(id=lid, text=text, start=start, end=end)

    def test_line_present(self):
        words = self.words([
            (1.0, 6.0, "الراوتر بيقرا الـ path وبيحول عشان كده الـ redirect بيطلع بره"),
            (7.0, 11.0, "الفرق الوحيد ان الـ host بقى موقع تاني"),
        ])
        ok, ratio, cov, heard, t, ooo = sync._match_line(
            self.line("l1", "الراوتر بيقرا الـpath وبيحول، عشان كده الـredirect بيطلع بره", 1.0, 6.0),
            words, 0, 0.70, 0.75)
        self.assertTrue(ok, f"ratio={ratio} cov={cov} heard={heard}")
        self.assertFalse(ooo)

    def test_line_with_different_text(self):
        words = self.words([(1.0, 6.0, "الفرق الوحيد ان الـ host بقى موقع تاني")])
        ok, ratio, cov, heard, t, ooo = sync._match_line(
            self.line("l1", "الراوتر بيقرا الـpath وبيحول عشان كده الـredirect بيطلع بره", 1.0, 6.0),
            words, 0, 0.70, 0.75)
        self.assertFalse(ok, f"should not match: ratio={ratio} cov={cov}")

    def test_line_voiced_out_of_order(self):
        words = self.words([
            (1.0, 4.0, "الجملة التانية اللي المفروض تكون في الاخر"),
            (5.0, 9.0, "الجملة الاولى اللي المفروض تكون في الاول"),
        ])
        first = self.line("l1", "الجملة الاولى اللي المفروض تكون في الاول", 1.0, 4.0)
        ok1, *_ , = sync._match_line(first, words, 0, 0.70, 0.75)
        self.assertTrue(ok1)
        second = self.line("l2", "الجملة التانية اللي المفروض تكون في الاخر", 5.0, 9.0)
        ok2, ratio, cov, heard, t, ooo = sync._match_line(second, words, 10, 0.70, 0.75)
        self.assertTrue(ooo, "a line whose words only exist earlier must be out of order")


class TestRealTimelineShape(unittest.TestCase):
    """The assembler writes beats, a port, and its own within_tolerance."""

    TL = {"ep": "05", "port": 3000, "total_seconds": 157.067, "muxed_seconds": 157.067,
          "delta_seconds": 0.0, "within_tolerance": True,
          "beats": [{"id": "b1", "wav": "audio/b1.wav", "speech": 2.24, "video": 2.267,
                     "start": 0.0},
                    {"id": "b2", "wav": "audio/b2.wav", "speech": 3.0, "video": 3.0,
                     "start": 2.267}]}

    def test_beats_are_read(self):
        lines = sync.load_lines(self.TL, [{"id": "b1", "text": "one"},
                                          {"id": "b2", "text": "two"}])
        self.assertEqual([round(l.start, 3) for l in lines], [0.0, 2.267])
        self.assertEqual(round(lines[0].end, 3), 2.267)

    def test_rows_still_work(self):
        tl = {"total_seconds": 5, "rows": [{"id": "a", "start": 1.0, "seg": 2.0}]}
        lines = sync.load_lines(tl, [{"id": "a", "text": "x"}])
        self.assertEqual((lines[0].start, lines[0].end), (1.0, 3.0))

    def test_join_by_wav_when_ids_do_not_match(self):
        tl = {"beats": [{"id": "00-opening", "wav": "audio/e5-l01.wav", "video": 2.0,
                         "start": 4.0}]}
        notes = []
        lines = sync.load_lines(tl, [{"id": "e5-l01", "text": "x"}], notes)
        self.assertEqual(lines[0].start, 4.0)
        self.assertTrue(any("by wav name" in n for n in notes))

    def test_no_overlap_with_different_counts_is_reported_not_guessed(self):
        notes = []
        lines = sync.load_lines(self.TL, [{"id": "e5-l01", "text": "x"}], notes)
        self.assertNotEqual(lines[0].start, lines[0].start)  # NaN
        self.assertTrue(any("counts differ" in n for n in notes))

    def test_equal_counts_join_by_position_and_say_so(self):
        notes = []
        lines = sync.load_lines(self.TL, [{"id": "e5-l01", "text": "one"},
                                          {"id": "e5-l02", "text": "two"}], notes)
        self.assertEqual([round(l.start, 3) for l in lines], [0.0, 2.267])
        self.assertTrue(any("joined to 2 lines by position, declared by the timeline" in n
                            for n in notes), notes)

    def test_positional_join_never_happens_silently(self):
        notes = []
        sync.load_lines(self.TL, [{"id": "e5-l01", "text": "one"},
                                  {"id": "e5-l02", "text": "two"}], notes)
        self.assertTrue(notes and "by position" in notes[0])

    def test_port_mismatch_fails(self):
        tl = dict(self.TL, port=3029)
        ok, fails, m = checks.check_timeline(157.067, tl)
        self.assertFalse(ok)
        self.assertTrue(any("port 3029" in f.detail for f in fails))

    def test_within_tolerance_is_recomputed(self):
        tl = dict(self.TL, muxed_seconds=157.2, within_tolerance=True)
        ok, fails, m = checks.check_timeline(157.067, tl)
        self.assertFalse(ok)
        self.assertTrue(any("within_tolerance=true" in f.detail for f in fails))

    def test_a_clean_timeline_passes(self):
        ok, fails, m = checks.check_timeline(157.067, self.TL)
        self.assertTrue(ok, fails)
        self.assertEqual(m["planned_seconds"], 157.067)


class TestOnset(unittest.TestCase):
    def test_onset_is_found_within_a_frame(self):
        rate = 16000
        a = np.zeros(rate * 3, dtype=np.float32)
        tone = 0.3 * np.sin(2 * np.pi * 220 * np.arange(int(0.5 * rate)) / rate)
        start = int(2.0 * rate)
        a[start:start + tone.size] = tone
        path = "/tmp/onset-test.wav"
        with wave.open(path, "wb") as w:
            w.setnchannels(1)
            w.setsampwidth(2)
            w.setframerate(rate)
            w.writeframes((a * 32767).astype(np.int16).tobytes())
        env = sync.Envelope(path)
        t = env.onset_near(2.0)
        self.assertIsNotNone(t)
        self.assertLess(abs(t - 2.0), 0.02, f"onset measured at {t}")

    def test_soft_onset_is_not_missed(self):
        """A line that starts on a quiet syllable must still be found: the
        threshold follows the line's own level, not the episode's peak."""
        rate = 16000
        a = np.zeros(rate * 4, dtype=np.float32)
        quiet = 0.02 * np.sin(2 * np.pi * 200 * np.arange(int(1.5 * rate)) / rate)
        loud = 0.6 * np.sin(2 * np.pi * 200 * np.arange(int(1.0 * rate)) / rate)
        a[int(1.0 * rate):int(1.0 * rate) + quiet.size] = quiet
        a[int(2.6 * rate):int(2.6 * rate) + loud.size] = loud
        path = "/tmp/onset-soft.wav"
        with wave.open(path, "wb") as w:
            w.setnchannels(1)
            w.setsampwidth(2)
            w.setframerate(rate)
            w.writeframes((a * 32767).astype(np.int16).tobytes())
        env = sync.Envelope(path)
        t = env.onset_near(1.0)
        self.assertIsNotNone(t)
        self.assertLess(abs(t - 1.0), 0.03, f"onset measured at {t}")


class TestDuration(unittest.TestCase):
    def test_within_tolerance(self):
        ok, fails, _ = checks.check_duration(600.00, 600.05)
        self.assertTrue(ok)

    def test_over_tolerance(self):
        ok, fails, m = checks.check_duration(600.07, 600.00)
        self.assertFalse(ok)
        self.assertIn("0.06", fails[0].detail)


class TestGutter(unittest.TestCase):
    def test_column_of_numbers_is_a_gutter(self):
        words = []
        for i, n in enumerate((79, 80, 81)):
            words.append(ocr.Word(text=str(n), left=130, top=300 + i * 46, width=40,
                                  height=30, line=(1, 1, i), conf=90))
            words.append(ocr.Word(text=f"code{i}", left=190, top=300 + i * 46, width=120,
                                  height=30, line=(1, 1, i), conf=90))
        res = ocr.OcrResult(text="", words=words, lines=[])
        gutter = checks.find_gutter(res)
        self.assertEqual([w.text for w in gutter], ["79", "80", "81"])

    def test_scattered_numbers_are_not_a_gutter(self):
        words = [ocr.Word(text="81", left=130, top=300, width=40, height=30, line=(1, 1, 0), conf=90),
                 ocr.Word(text="12", left=800, top=500, width=40, height=30, line=(1, 1, 1), conf=90)]
        res = ocr.OcrResult(text="", words=words, lines=[])
        self.assertEqual(checks.find_gutter(res), [])


class TestStatusCodesAreNotGutters(unittest.TestCase):
    """A live terminal shows 302, 302, 400 in a column. That is a transcript,
    not a listing, and the line-number check must not run on it."""

    def terminal_res(self):
        words, lines = [], []
        for i, (code, rest) in enumerate([("302", "Found"), ("302", "Found"), ("400", "Bad Request")]):
            words.append(ocr.Word(text=code, left=130, top=300 + i * 46, width=50,
                                  height=30, line=(1, 1, i), conf=90))
            x = 200
            for tok in rest.split():
                words.append(ocr.Word(text=tok, left=x, top=300 + i * 46, width=80,
                                      height=30, line=(1, 1, i), conf=90))
                x += 90
            lines.append(f"{code} {rest}")
        return ocr.OcrResult(text="\n".join(lines), words=words, lines=lines)

    def test_repeated_status_codes_are_not_a_gutter(self):
        self.assertEqual(checks.find_gutter(self.terminal_res()), [])

    def test_a_live_frame_is_skipped_by_the_line_number_check(self):
        class Live:
            path = "/tmp/live-terminal.png"
            t = 150.5
            label = "live"
        res = self.terminal_res()
        cards = checks.read_code_cards([Live()], {Live.path: res}, "/tmp", None)
        self.assertEqual(cards, [])

    def test_ascending_status_codes_are_still_not_a_gutter(self):
        words = []
        for i, n in enumerate((200, 302, 404)):
            words.append(ocr.Word(text=str(n), left=130, top=300 + i * 46, width=50,
                                  height=30, line=(1, 1, i), conf=90))
            words.append(ocr.Word(text="Found", left=200, top=300 + i * 46, width=80,
                                  height=30, line=(1, 1, i), conf=90))
        res = ocr.OcrResult(text="", words=words, lines=[])
        self.assertEqual(checks.find_gutter(res), [])

    def test_ascending_line_numbers_are_a_gutter(self):
        words = []
        for i, n in enumerate((19, 20, 21)):
            words.append(ocr.Word(text=str(n), left=130, top=300 + i * 46, width=40,
                                  height=30, line=(1, 1, i), conf=90))
            words.append(ocr.Word(text=f"code{i}", left=190, top=300 + i * 46, width=120,
                                  height=30, line=(1, 1, i), conf=90))
        res = ocr.OcrResult(text="", words=words, lines=[])
        self.assertEqual([w.text for w in checks.find_gutter(res)], ["19", "20", "21"])


class TestUnreadableReadIsANoteWhenRowsVerified(unittest.TestCase):
    """Five rows verified and one unreadable is a note. No rows verified is a
    failure. The check says what it established."""

    def setUp(self):
        self.lab = tempfile.mkdtemp(prefix="lab2-")
        os.makedirs(os.path.join(self.lab, "src", "features"))
        lines = ["// filler"] * 80 + ["  const total = item.price_cents * quantity;",
                                      "  return total;"] + ["// more"] * 20
        with open(os.path.join(self.lab, "src", "features", "s1.js"), "w") as f:
            f.write("\n".join(lines) + "\n")

    def build(self, rows, zero_text="si TRACE e"):
        words, lines = [], ["src/features/s1.js"]
        for i, (num, body) in enumerate(rows):
            words.append(ocr.Word(text=str(num), left=130, top=300 + i * 46, width=40,
                                  height=30, line=(1, 1, i), conf=90))
            x = 190
            for tok in body.split():
                words.append(ocr.Word(text=tok, left=x, top=300 + i * 46, width=60,
                                      height=30, line=(1, 1, i), conf=90))
                x += 64
            lines.append(f"{num} {body}")
        res = ocr.OcrResult(text="\n".join(lines), words=words, lines=lines)

        class S:
            path = "/tmp/mixed.png"
            label = "card"
        S.t = 90.5
        sample = S()
        cards = checks.read_code_cards([sample], {sample.path: res}, self.lab, None)
        return sample, cards

    def test_zero_is_a_note_when_other_rows_verified(self):
        sample, cards = self.build([(81, "const total = item.price_cents * quantity;"),
                                    (82, "return total;"), (0, "si TRACE e")])
        ok, fails, m = checks.check_line_numbers(cards, self.lab)
        self.assertTrue(ok, fails)
        self.assertEqual(m["numbered_rows_checked"], 2)
        self.assertEqual(m["unreadable_noted"], 1)
        self.assertTrue(m["notes"] and "noted, not failed" in m["notes"][0])

    def test_zero_fails_when_nothing_verified(self):
        sample, cards = self.build([(0, "si TRACE e")])
        ok, fails, m = checks.check_line_numbers(cards, self.lab)
        self.assertFalse(ok)
        self.assertIn("nothing was established", fails[0].detail)


class TestNumberedListIsNotACodeListing(unittest.TestCase):
    """A numbered column over Arabic prose is an enumeration. The lab's source is
    Latin, so a listing cannot be Arabic, and the check must not run on it."""

    ARABIC = ["السطر اللي بياخد next من الـquery من غير أي تحقق",
              "الكنترول: نفس المسار من غير هجوم بيرجع 302 لـ orders",
              "اللي بعده: البراوز، ومين بيقرر معنى الـURL"]

    def build(self, rows):
        words, lines = [], []
        for i, (num, body) in enumerate(rows):
            words.append(ocr.Word(text=str(num), left=675, top=300 + i * 60, width=24,
                                  height=24, line=(1, 1, i), conf=90))
            x = 60
            for tok in body.split():
                words.append(ocr.Word(text=tok, left=x, top=300 + i * 60, width=50,
                                      height=24, line=(1, 1, i), conf=90))
                x += 55
            lines.append(f"{num} {body}")
        res = ocr.OcrResult(text="\n".join(lines), words=words, lines=lines)

        class S:
            path = "/tmp/list.png"
            label = "card"
        S.t = 150.5
        return S(), res

    def test_arabic_rows_are_skipped(self):
        sample, res = self.build([(1, self.ARABIC[0]), (2, self.ARABIC[1]), (4, self.ARABIC[2])])
        cards = checks.read_code_cards([sample], {sample.path: res}, "/tmp", None)
        ok, fails, m = checks.check_line_numbers(cards, "/tmp")
        self.assertTrue(ok, fails)
        self.assertEqual(m["numbered_lists_skipped"], 1)
        self.assertEqual(m["numbered_rows_checked"], 0)

    def test_latin_rows_are_still_checked(self):
        sample, res = self.build([(19, "const total = item.price_cents * quantity;"),
                                  (20, "return next;")])
        cards = checks.read_code_cards([sample], {sample.path: res}, "/tmp", None)
        self.assertEqual(len(cards[0].rows), 2)
        self.assertEqual(cards[0].prose_ratio, 0.0)


class TestZeroGutterRead(unittest.TestCase):
    """A highlight bar read as a zero is a failed read, not a line number."""

    def test_zero_is_reported_as_unreadable_not_compared(self):
        words = []
        for i, n in enumerate(("0", "81", "82")):
            words.append(ocr.Word(text=n, left=130, top=300 + i * 46, width=40,
                                  height=30, line=(1, 1, i), conf=90))
            words.append(ocr.Word(text=f"code{i}", left=190, top=300 + i * 46, width=120,
                                  height=30, line=(1, 1, i), conf=90))
        res = ocr.OcrResult(text="", words=words, lines=[])

        class S:
            path = "/tmp/zero.png"
            t = 90.5
        card = checks.read_code_cards([S()], {S.path: res}, "/tmp", None)[0]
        self.assertEqual([r[0] for r in card.rows], [81, 82])
        self.assertEqual(len(card.unreadable), 1)
        self.assertIn("0", card.unreadable[0][0])


class TestPlaceholders(unittest.TestCase):
    def make(self, lines):
        return ocr.OcrResult(text="\n".join(lines), words=[], lines=lines)

    def test_tokens(self):
        class S:
            path = "/tmp/x.png"
            t = 1.0
        res = self.make(["impact: undefined", "total: NaN", "note: [object Object]", "TODO: fix"])
        ok, fails, m = checks.check_placeholders([S()], {S.path: res}, None)
        self.assertFalse(ok)
        self.assertEqual(m["hits"], 4)

    def test_empty_slot(self):
        class S:
            path = "/tmp/y.png"
            t = 2.0
        res = self.make(["residual: "])
        ok, fails, m = checks.check_placeholders([S()], {S.path: res}, None)
        self.assertFalse(ok)

    def test_clean_card(self):
        class S:
            path = "/tmp/z.png"
            t = 3.0
        res = self.make(["src/features/s2.js", "81 const total = item.price_cents * quantity;",
                         "الـcontrol رجع 302"])
        ok, fails, m = checks.check_placeholders([S()], {S.path: res}, None)
        self.assertTrue(ok, fails)


class TestNullInVerifiedCode(unittest.TestCase):
    """`null` is exempt only when the line-number check has proved the row is
    the app's own code: a source path on the card, a gutter, and the file's line
    matching what the card shows."""

    CODE = "if (next.includes('\\\\')) return null;"

    def setUp(self):
        self.lab = tempfile.mkdtemp(prefix="lab-")
        os.makedirs(os.path.join(self.lab, "src", "features"))
        lines = (["// filler"] * 18 + ["  " + self.CODE, "  return next;", "}"]
                 + ["// more"] * 10)
        with open(os.path.join(self.lab, "src", "features", "s1.js"), "w") as f:
            f.write("\n".join(lines) + "\n")

    def build(self, with_source: bool, code_text: str | None = None, t: float = 330.0,
              single: bool = False):
        code_text = code_text or self.CODE
        rows = [("19", code_text)] if single else [("19", code_text), ("20", "return next;"),
                                                   ("21", "}")]
        words, lines = [], []
        for i, (num, body) in enumerate(rows):
            words.append(ocr.Word(text=num, left=130, top=300 + i * 46, width=40,
                                  height=30, line=(1, 1, i), conf=90))
            x = 190
            for tok in body.split():
                words.append(ocr.Word(text=tok, left=x, top=300 + i * 46, width=60,
                                      height=30, line=(1, 1, i), conf=90))
                x += 64
            lines.append(f"{num} {body}")
        if with_source:
            lines.insert(0, "src/features/s1.js")
        text = "\n".join(lines)
        res = ocr.OcrResult(text=text, words=words, lines=lines)

        class S:
            path = "/tmp/card-null.png"
        S.t = t
        sample = S()
        cards = checks.read_code_cards([sample], {sample.path: res}, self.lab, None)
        checks.check_line_numbers(cards, self.lab)
        return sample, res, cards

    def test_null_in_verified_code_is_exempt(self):
        sample, res, cards = self.build(True)
        ok, fails, m = checks.check_placeholders([sample], {sample.path: res}, None, cards)
        self.assertTrue(ok, fails)
        self.assertEqual(m["hits"], 0)

    def test_null_with_no_source_path_is_not_exempt(self):
        sample, res, cards = self.build(False)
        ok, fails, m = checks.check_placeholders([sample], {sample.path: res}, None, cards)
        self.assertFalse(ok)
        self.assertIn("null", fails[0].detail)

    def test_a_single_numbered_line_is_still_checked(self):
        sample, res, cards = self.build(True, single=True)
        self.assertEqual(len(cards[0].rows), 1)
        self.assertTrue(cards[0].verified, "a one-line code card must still be verified")

    def test_null_in_a_sentence_on_the_same_card_still_fails(self):
        sample, res, cards = self.build(True)
        res.lines.append("residual: null")
        ok, fails, m = checks.check_placeholders([sample], {sample.path: res}, None, cards)
        self.assertFalse(ok)
        self.assertTrue(any("residual" in f.detail for f in fails))


class TestMixedScript(unittest.TestCase):
    def test_flags_and_describes(self):
        class S:
            path = "/tmp/m.png"
            t = 4.0
        res = ocr.OcrResult(text="", words=[], lines=[
            "الـrouter بيقرا args.user_id من الـarguments",
            "سطر عربي بس",
            "plain latin only",
        ])
        review, metrics = checks.check_mixed_script([S()], {S.path: res})
        self.assertEqual(metrics["flagged_lines"], 1)
        self.assertEqual(review[0]["shape"], "AR→LAT→AR→LAT→AR→LAT")


class TestLongestFrame(unittest.TestCase):
    """The cold viewer's number: how long one frame sits there."""

    def spans(self, spec):
        return [{"label": lb, "start": a, "end": b, "seconds": round(b - a, 2), "frames": 1}
                for lb, a, b in spec]

    def test_short_frames_pass(self):
        ok, fails, m = checks.check_longest_frame(self.spans([("live", 0.0, 3.0),
                                                              ("card", 3.0, 6.0)]))
        self.assertTrue(ok)
        self.assertEqual(m["longest_seconds"], 3.0)
        self.assertEqual(m["frames_over_target"], [])

    def test_a_frame_just_under_the_bar_passes_and_is_reported(self):
        ok, fails, m = checks.check_longest_frame(self.spans([("card", 0.0, 3.4),
                                                              ("live", 3.4, 4.4)]))
        self.assertTrue(ok)
        self.assertEqual(fails, [])
        self.assertEqual(m["longest_seconds"], 3.4)
        self.assertEqual(m["longest_start"], 0.0)
        self.assertEqual(m["frames_over_target"], [])

    def test_a_frame_at_the_limit_fails_and_says_where(self):
        ok, fails, m = checks.check_longest_frame(self.spans([("live", 0.0, 4.0),
                                                              ("card", 4.0, 26.0)]))
        self.assertFalse(ok)
        self.assertEqual(len(fails), 1)
        self.assertIn("longest frame runs 22.0 s from 4.0 s, over the 3.5 s limit",
                      fails[0].detail)
        self.assertEqual(fails[0].at, 4.0)

    def test_a_blank_hold_counts_as_a_frame(self):
        ok, fails, m = checks.check_longest_frame(self.spans([("empty", 0.0, 21.0)]))
        self.assertFalse(ok)
        self.assertEqual(m["longest_label"], "empty")

    def test_no_spans_is_a_failure_not_a_pass(self):
        ok, fails, m = checks.check_longest_frame([])
        self.assertFalse(ok)
        self.assertIn("longest frame is unknown", fails[0].detail)

    def test_the_thresholds_are_the_arguments(self):
        spans = self.spans([("card", 0.0, 13.0)])
        self.assertTrue(checks.check_longest_frame(spans, 20.0, 12.0)[0])
        self.assertFalse(checks.check_longest_frame(spans, 12.0, 6.0)[0])





class TestHeldFrameIsMeasuredOnThePicture(unittest.TestCase):
    """The label says what is on screen; only the picture says whether it moved."""

    def test_a_still_picture_is_one_hold(self):
        import numpy as np
        samples = [probe.FrameSample(t=0.5 + 2 * i, path="", label="card", signals={})
                   for i in range(6)]
        changes = [float("nan")] + [0.0] * 5
        spans = probe.held_spans(samples, changes, 12.0)
        self.assertEqual(len(spans), 1)
        self.assertEqual(spans[0]["start"], 0.0)
        self.assertEqual(spans[0]["end"], 12.0)
        self.assertEqual(spans[0]["seconds"], 12.0)

    def test_typing_breaks_the_hold(self):
        # a live run where the screen changes every sample is not a held frame
        samples = [probe.FrameSample(t=0.5 + 2 * i, path="", label="live", signals={})
                   for i in range(6)]
        changes = [float("nan")] + [0.4] * 5
        spans = probe.held_spans(samples, changes, 12.0)
        self.assertEqual(len(spans), 6)
        # each span is one sample wide, so no hold is longer than the gap to the next
        self.assertLessEqual(max(s["seconds"] for s in spans), 2.5)

    def test_a_live_shot_that_stops_moving_is_a_hold(self):
        # the case the classification could not see: live, but frozen
        samples = [probe.FrameSample(t=0.5 + 2 * i, path="", label="live", signals={})
                   for i in range(12)]
        changes = [float("nan"), 40.0] + [0.0] * 10
        spans = probe.held_spans(samples, changes, 24.0)
        longest = max(spans, key=lambda s: s["seconds"])
        self.assertEqual(longest["label"], "live")
        self.assertGreater(longest["seconds"], 20.0)

    def test_the_threshold_decides_and_is_carried(self):
        samples = [probe.FrameSample(t=0.5 + 2 * i, path="", label="live", signals={})
                   for i in range(4)]
        changes = [float("nan"), 0.05, 0.05, 0.05]
        self.assertEqual(len(probe.held_spans(samples, changes, 8.0, change_pct=0.02)), 4)
        self.assertEqual(len(probe.held_spans(samples, changes, 8.0, change_pct=0.10)), 1)

    def test_the_biggest_change_inside_a_hold_is_reported(self):
        samples = [probe.FrameSample(t=0.5 + 2 * i, path="", label="card", signals={})
                   for i in range(4)]
        changes = [float("nan"), 0.001, 0.019, 0.004]
        spans = probe.held_spans(samples, changes, 8.0)
        self.assertEqual(len(spans), 1)
        self.assertAlmostEqual(spans[0]["max_change_pct"], 0.019, places=4)

    def test_picture_change_on_real_frames(self):
        # real frames from the series, not drawings
        import numpy as np
        from PIL import Image
        here = os.path.dirname(os.path.abspath(__file__))
        a_path = os.path.join(here, "real", "ep02-live-terminal.png")
        b_path = os.path.join(here, "real", "ep00-card-limits.png")
        a = probe.frame_signature(a_path)
        self.assertEqual(probe.picture_change(a, a), 0.0)
        self.assertGreater(probe.picture_change(a, probe.frame_signature(b_path)), 1.0)
        # a typed word on an otherwise still terminal: above the hold threshold
        typed = a.copy()
        r, c = a.shape
        typed[r // 2:r // 2 + 20, c // 4:c // 4 + 80] = 255.0
        self.assertGreater(probe.picture_change(a, typed), probe.HOLD_CHANGE_PCT)
        # compression-level noise on a still screen: below it
        noisy = np.clip(a + np.random.RandomState(0).randint(-3, 4, a.shape), 0, 255)
        self.assertLess(probe.picture_change(a, noisy), probe.HOLD_CHANGE_PCT)





class TestEveryCheckSaysWhatItProves(unittest.TestCase):
    """A verdict is a promise about the checks, not about the episode."""

    def test_every_check_has_both_lines(self):
        import report
        for key, _label in report.CHECK_ORDER:
            claim = report.CLAIMS[key]
            self.assertTrue(claim["proves"], key)
            self.assertTrue(claim["cannot"], key)

    def test_no_check_claims_to_judge_the_episode(self):
        import report
        for key, _label in report.CHECK_ORDER:
            self.assertNotIn("whether the episode is good", report.CLAIMS[key]["cannot"], key)

    def test_the_three_properties_that_bit_us_are_named(self):
        import report
        cannot = " ".join(report.CLAIMS[k]["cannot"] for k, _ in report.CHECK_ORDER).lower()
        self.assertIn("legible", cannot)                  # a frame you cannot read
        self.assertIn("control", cannot)                  # a result with nothing to compare it to
        self.assertIn("claim on screen matches what the frame shows", cannot)
        self.assertIn("teaches", cannot)                  # whether the episode teaches at all

    def test_the_table_footer_says_what_the_table_does_not_establish(self):
        import report
        footer = report.TABLE_ESTABLISHES + " " + report.TABLE_DOES_NOT
        for needle in ("legible", "control", "claim on screen matches what the frame shows",
                       "teaches"):
            self.assertIn(needle, footer)

    def test_the_printed_block_carries_both_lines_for_every_check(self):
        import report
        checks = {}
        for key, _label in report.CHECK_ORDER:
            checks[key] = {"verdict": "review" if key == "mixed" else "pass",
                           "failures": [], "metrics": {}, "summary": "x",
                           "notes": [], "review": []}
        block = report.episode_block({"name": "e", "episode": "e.mp4",
                                      "verdict": "PASS", "checks": checks})
        self.assertEqual(block.count("PROVES"), 7)
        self.assertEqual(block.count("CANNOT"), 7)

    def test_a_skipped_check_proves_nothing(self):
        import report
        checks = {k: {"verdict": "pass", "failures": [], "metrics": {}, "summary": "x"}
                  for k, _ in report.CHECK_ORDER}
        checks["duration"] = {"verdict": "skipped", "failures": [], "metrics": {},
                              "summary": "no timeline supplied", "notes": []}
        block = report.episode_block({"name": "e", "episode": "e.mp4",
                                      "verdict": "INCOMPLETE", "checks": checks,
                                      "skipped_checks": ["duration"]})
        self.assertIn("PROVES  nothing: this check did not run", block)


class TestTheCeilingIsTheStandard(unittest.TestCase):
    """The bar is the standard's 3.5 s, read from one constant. It used to be 15 s here,
    which is a number about a different question: it reported PASS on every episode it
    saw, including ones with a four-second still."""

    def spans(self, seconds):
        return [{"label": "live", "start": 12.5, "end": 12.5 + seconds,
                 "seconds": seconds, "max_change_pct": 0.0}]

    def test_a_four_second_hold_fails_by_default(self):
        ok, fails, m = checks.check_longest_frame(self.spans(4.0))
        self.assertFalse(ok)
        self.assertEqual(m["max_seconds"], 3.5)
        self.assertIn("over the 3.5 s limit", fails[0].detail)

    def test_a_hold_under_the_bar_passes(self):
        ok, fails, m = checks.check_longest_frame(self.spans(3.2))
        self.assertTrue(ok)
        self.assertEqual(m["frames_over_target"], [])

    def test_the_default_reaches_the_command_line(self):
        import gate
        self.assertEqual(gate.Options(lab="x").max_frame, checks.HOLD_BAR_SECONDS)
        self.assertEqual(checks.HOLD_BAR_SECONDS, 3.5)


class TestFrozenFrameCannotIsNamed(unittest.TestCase):
    """ep05's six holds at 0.000% are either a still left up too long or a live
    shot where the application did nothing. The gate cannot tell, and the two
    have different fixes, so the report has to say so."""

    def test_longest_frame_cannot_tell_still_from_idle_live(self):
        import report
        cannot = report.CLAIMS["longest"]["cannot"]
        self.assertIn("a still left up too long", cannot)
        self.assertIn("a live shot where the application did nothing", cannot)
        self.assertIn("different fixes", cannot)


if __name__ == "__main__":
    unittest.main()

