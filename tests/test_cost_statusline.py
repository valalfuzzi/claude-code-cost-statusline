"""Tests for cost_statusline.py. All input below is invented sample data."""
import io
import json
import os
import shutil
import sys
import tempfile
import time
import unittest
from contextlib import redirect_stdout

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import cost_statusline as cs  # noqa: E402

# A fixed local time: noon on an invented day, and the same hour the next day.
DAY1 = time.mktime((2026, 3, 10, 12, 0, 0, 0, 0, -1))
DAY2 = DAY1 + 86400


def sample(session="sess-a", cost=0.5, used=42000, size=200000, left=79):
    return {
        "session_id": session,
        "model": {"id": "claude-example-1", "display_name": "Example"},
        "cost": {"total_cost_usd": cost},
        "context_window": {
            "total_input_tokens": used,
            "context_window_size": size,
            "used_percentage": 100 - left if left is not None else None,
            "remaining_percentage": left,
        },
    }


class Base(unittest.TestCase):
    def setUp(self):
        self.dir = tempfile.mkdtemp()

    def tearDown(self):
        shutil.rmtree(self.dir, ignore_errors=True)


class FormattingTests(Base):
    def test_full_line_without_color(self):
        line = cs.build_line(sample(), self.dir, color=False, now=DAY1)
        self.assertEqual(line, "Example  42k/200k · 79% left  session $0.50  today $0.50")

    def test_colors_follow_context_left(self):
        green = cs.build_line(sample(left=79), self.dir, now=DAY1)
        yellow = cs.build_line(sample(left=25), self.dir, now=DAY1)
        red = cs.build_line(sample(left=5), self.dir, now=DAY1)
        self.assertIn(cs.GREEN + "42k/200k", green)
        self.assertIn(cs.YELLOW + "42k/200k", yellow)
        self.assertIn(cs.RED + "42k/200k", red)

    def test_million_token_window(self):
        line = cs.build_line(sample(used=350000, size=1000000, left=65), self.dir,
                             color=False, now=DAY1)
        self.assertIn("350k/1M · 65% left", line)

    def test_percent_left_computed_when_null(self):
        data = sample(used=50000, size=200000, left=None)
        line = cs.build_line(data, self.dir, color=False, now=DAY1)
        self.assertIn("50k/200k · 75% left", line)

    def test_no_cost_field_hides_cost(self):
        data = sample()
        del data["cost"]
        line = cs.build_line(data, self.dir, color=False, now=DAY1)
        self.assertNotIn("$", line)
        self.assertEqual(os.listdir(self.dir), [])

    def test_empty_or_broken_input_still_prints(self):
        self.assertEqual(cs.build_line({}, self.dir, color=False),
                         "Claude  0k/200k · 100% left")
        out = io.StringIO()
        with redirect_stdout(out):
            cs.main(["--state-dir", self.dir, "--no-color"], stdin=io.StringIO("not json"))
        self.assertTrue(out.getvalue().startswith("Claude"))

    def test_main_reads_stdin(self):
        out = io.StringIO()
        with redirect_stdout(out):
            cs.main(["--state-dir", self.dir, "--no-color"],
                    stdin=io.StringIO(json.dumps(sample(cost=1.234))))
        self.assertIn("session $1.23", out.getvalue())

    def test_transcript_fallback_for_older_versions(self):
        path = os.path.join(self.dir, "transcript.jsonl")
        with open(path, "w") as f:
            f.write(json.dumps({"message": {"usage": {"input_tokens": 1000}}}) + "\n")
            f.write("garbage line\n")
            f.write(json.dumps({"message": {"usage": {
                "input_tokens": 2000, "cache_read_input_tokens": 30000,
                "cache_creation_input_tokens": 8000}}}) + "\n")
        data = {"model": {"display_name": "Example"}, "transcript_path": path}
        line = cs.build_line(data, self.dir, color=False)
        self.assertEqual(line, "Example  40k/200k · 80% left")


class DailyTotalTests(Base):
    def test_sessions_add_up_within_a_day(self):
        cs.record_cost(self.dir, "sess-a", 0.40, now=DAY1)
        cs.record_cost(self.dir, "sess-a", 1.00, now=DAY1 + 60)
        cs.record_cost(self.dir, "sess-b", 2.50, now=DAY1 + 120)
        self.assertAlmostEqual(cs.today_total(self.dir, now=DAY1 + 180), 3.50)

    def test_new_day_counts_only_new_spend(self):
        cs.record_cost(self.dir, "sess-a", 3.00, now=DAY1)
        cs.record_cost(self.dir, "sess-a", 3.75, now=DAY2)  # same session, next day
        cs.record_cost(self.dir, "sess-b", 1.00, now=DAY2)
        self.assertAlmostEqual(cs.today_total(self.dir, now=DAY2), 1.75)
        self.assertAlmostEqual(cs.today_total(self.dir, now=DAY1), 3.00)

    def test_counter_reset_keeps_earlier_spend(self):
        cs.record_cost(self.dir, "sess-a", 2.00, now=DAY1)
        cs.record_cost(self.dir, "sess-a", 0.30, now=DAY1 + 60)  # went back to zero
        cs.record_cost(self.dir, "sess-a", 0.80, now=DAY1 + 120)
        self.assertAlmostEqual(cs.today_total(self.dir, now=DAY1 + 180), 2.80)

    def test_resumed_session_that_restarts_from_zero(self):
        cs.record_cost(self.dir, "sess-a", 5.00, now=DAY1)
        cs.record_cost(self.dir, "sess-a", 0.25, now=DAY2)
        self.assertAlmostEqual(cs.today_total(self.dir, now=DAY2), 0.25)

    def test_old_days_are_pruned(self):
        old = DAY1 - (cs.DAYS_KEPT + 2) * 86400
        cs.record_cost(self.dir, "sess-old", 1.0, now=old)
        cs.record_cost(self.dir, "sess-new", 1.0, now=DAY1)
        self.assertNotIn(cs.day_of(old), os.listdir(self.dir))
        self.assertIn(cs.day_of(DAY1), os.listdir(self.dir))

    def test_unsafe_session_id_stays_inside_state_dir(self):
        cs.record_cost(self.dir, "../../evil", 1.0, now=DAY1)
        files = os.listdir(os.path.join(self.dir, cs.day_of(DAY1)))
        self.assertEqual(files, ["evil.json"])

    def test_unwritable_state_dir_does_not_crash(self):
        blocker = os.path.join(self.dir, "file")
        open(blocker, "w").close()
        line = cs.build_line(sample(cost=0.5), os.path.join(blocker, "x"),
                             color=False, now=DAY1)
        self.assertIn("session $0.50  today $0.00", line)


if __name__ == "__main__":
    unittest.main()
