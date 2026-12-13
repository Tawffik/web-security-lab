"""Provenance: the two rules, and the defects each fix closes."""
import json
import os
import sys
import tempfile
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.dirname(HERE))

import provenance  # noqa: E402

TAKES = {
    "e4-l01": [
        {"take": "raw", "wav": "/downloads/ep4wav3n/e4-l01.wav"},
        {"take": "v2", "wav": "/downloads/ep4wav3n/e4-l01-v2.wav", "supersedes": ["raw"]},
    ],
}

RECORD = """# EP4 episode record

## The episode
540.280 s, md5 524dd9ef.

## Tests
four tests, all pass.

## Card provenance
twenty cards from the canonical frame.

## Rows
37 rows.

## Channel
the mechanism channel.

## Rules
rules 1 to 9.

## Not true / not recoverable
the command that finished the master was not written down, and the take for b4 cannot be re-shot.
"""


def with_command(value):
    return RECORD.replace("540.280 s, md5 524dd9ef.",
                          "540.280 s, md5 524dd9ef.\n\nmaster-command: " + value)


class TestTakes(unittest.TestCase):
    def test_superseded_take_is_refused(self):
        ok, reasons, _ = provenance.check_takes(TAKES, ["/downloads/ep4wav3n/e4-l01.wav"])
        self.assertFalse(ok)
        self.assertEqual(len(reasons), 1)
        self.assertIn("which another take supersedes", reasons[0])

    def test_the_winner_passes(self):
        ok, reasons, _ = provenance.check_takes(TAKES, ["/downloads/ep4wav3n/e4-l01-v2.wav"])
        self.assertTrue(ok, reasons)

    def test_a_basename_is_the_same_file(self):
        ok, reasons, _ = provenance.check_takes(TAKES, ["e4-l01-v2.wav"])
        self.assertTrue(ok, reasons)

    def test_a_malformed_entry_is_refused_not_raised(self):
        ok, reasons, _ = provenance.check_takes(
            {"e4-l01": [{"wav": "/downloads/ep4wav3n/e4-l01-v2.wav"}]},
            ["/downloads/ep4wav3n/e4-l01-v2.wav"])
        self.assertFalse(ok)
        self.assertIn("no take or no wav", reasons[0])

    def test_two_winners_are_refused(self):
        takes = {"e4-l01": [{"take": "a", "wav": "/w/a.wav"},
                            {"take": "b", "wav": "/w/b.wav"}]}
        ok, reasons, _ = provenance.check_takes(takes, ["/w/a.wav"])
        self.assertFalse(ok)
        self.assertTrue(any("no single winner" in r for r in reasons))

    def test_no_consumed_list_establishes_nothing(self):
        ok, reasons, _ = provenance.check_takes(TAKES, None)
        self.assertFalse(ok)
        self.assertIn("names no consumed files", reasons[0])

    def test_an_uncovered_line_is_a_refusal_by_default(self):
        takes = {"e4-l01": [{"take": "v2", "wav": "/w/a.wav"}],
                 "e4-l02": [{"take": "v2", "wav": "/w/b.wav"}]}
        ok, reasons, _ = provenance.check_takes(takes, ["/w/a.wav"])
        self.assertFalse(ok)
        self.assertTrue(any("consumed no take" in r for r in reasons))

    def test_an_uncovered_line_is_a_note_when_the_scope_is_narrow(self):
        takes = {"e4-l01": [{"take": "v2", "wav": "/w/a.wav"}],
                 "e4-l02": [{"take": "v2", "wav": "/w/b.wav"}]}
        ok, reasons, m = provenance.check_takes(takes, ["/w/a.wav"], require_all=False)
        self.assertTrue(ok, reasons)
        self.assertEqual(len(m["notes"]), 1)

    def test_one_consumed_name_may_not_satisfy_two_lines(self):
        takes = {"e4-l01": [{"take": "v2", "wav": "/a/take.wav"}],
                 "e4-l02": [{"take": "v2", "wav": "/b/take.wav"}]}
        ok, reasons, _ = provenance.check_takes(takes, ["take.wav"])
        self.assertFalse(ok)
        self.assertTrue(any("could belong to lines" in r for r in reasons))

    def test_a_supersedes_target_that_is_not_on_the_line_is_refused(self):
        takes = {"e4-l01": [{"take": "v2", "wav": "/w/a.wav", "supersedes": ["raw"]}]}
        ok, reasons, _ = provenance.check_takes(takes, ["/w/a.wav"])
        self.assertFalse(ok)
        self.assertIn("supersedes names a take that is not on the line", reasons[0])


class TestRecord(unittest.TestCase):
    def test_a_full_record_with_a_command_passes(self):
        r = provenance.check_record(with_command("ffmpeg -i a.mp4 -c copy b.mp4"))
        self.assertEqual(r["verdict"], "PASS", r)
        self.assertTrue(r["rebuildable"])

    def test_no_command_is_a_fail(self):
        r = provenance.check_record(RECORD)
        self.assertEqual(r["verdict"], "FAIL")
        self.assertFalse(r["rebuildable"])

    def test_an_empty_command_is_not_a_command(self):
        r = provenance.check_record(with_command(""))
        self.assertEqual(r["verdict"], "HONEST-NOT-REBUILDABLE", r)

    def test_a_sentence_saying_it_is_not_recorded_is_not_a_command(self):
        r = provenance.check_record(with_command(
            "NOT RECORDED for ep4-master-v3s.wav, known partial: ffmpeg -i a.mp4"))
        self.assertEqual(r["verdict"], "HONEST-NOT-REBUILDABLE", r)

    def test_punctuation_does_not_make_a_placeholder_a_command(self):
        for value in ("not recorded.", "NOT-RECORDED", "Not Recorded; see log",
                      "unknown", "TODO", "pending"):
            r = provenance.check_record(with_command(value))
            self.assertEqual(r["verdict"], "HONEST-NOT-REBUILDABLE", (value, r))

    def test_a_short_real_command_is_a_command(self):
        r = provenance.check_record(with_command("ls"))
        self.assertEqual(r["verdict"], "PASS", r)

    def test_not_recorded_is_honest_and_not_rebuildable(self):
        r = provenance.check_record(with_command("NOT RECORDED"))
        self.assertEqual(r["verdict"], "HONEST-NOT-REBUILDABLE", r)
        self.assertTrue(r["honest"])
        self.assertFalse(r["rebuildable"])

    def test_a_missing_section_fails(self):
        text = RECORD.replace("## Channel\nthe mechanism channel.\n", "")
        r = provenance.check_record(text)
        self.assertEqual(r["verdict"], "FAIL")
        self.assertIn("missing section: channel", r["fails"])

    def test_a_heading_that_merely_contains_a_keyword_does_not_satisfy_it(self):
        text = RECORD.replace("## Tests\nfour tests, all pass.", "## Latest\nthe newest cut")
        r = provenance.check_record(text)
        self.assertIn("missing section: tests", r["fails"])


class TestManifestShapes(unittest.TestCase):
    def test_both_shapes_load_and_partial_is_read(self):
        d = tempfile.mkdtemp()
        one = os.path.join(d, "one.json")
        with open(one, "w") as f:
            json.dump({"takes": TAKES, "consumed": ["e4-l01-v2.wav"], "partial": True}, f)
        two = os.path.join(d, "two.json")
        with open(two, "w") as f:
            json.dump(dict(TAKES, consumed=["e4-l01-v2.wav"]), f)
        takes, consumed, partial = provenance.load_manifest(one)
        self.assertTrue(partial)
        ok, reasons, _ = provenance.check_takes(takes, consumed, require_all=not partial)
        self.assertTrue(ok, reasons)
        takes2, consumed2, partial2 = provenance.load_manifest(two)
        self.assertFalse(partial2)
        ok2, reasons2, _ = provenance.check_takes(takes2, consumed2)
        self.assertTrue(ok2, reasons2)


if __name__ == "__main__":
    unittest.main()
