import sys
import unittest
from datetime import date, timedelta
from pathlib import Path
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
from refresh import (
    activity_section, date_range, demo_counts, fetch_counts, public_updates,
    render_city, replace_activity, roof_height, to_weeks
)


class ProfileTests(unittest.TestCase):
    def setUp(self):
        self.today = date(2026, 12, 27)

    def test_exactly_52_weeks_and_partial_week(self):
        start, _ = date_range(self.today)
        self.assertEqual(start.weekday(), 6)
        weeks = to_weeks({start: 4, self.today: 7}, self.today)
        self.assertEqual(len(weeks), 52)
        self.assertEqual(weeks[0].total, 4)
        self.assertEqual(weeks[-1].days, (7, None, None, None, None, None, None))
        self.assertEqual(sum(w.total for w in weeks), 11)

    def test_height_monotonic_and_bounded(self):
        self.assertLess(roof_height(0, 100), roof_height(1, 100))
        self.assertLess(roof_height(10, 100), roof_height(100, 100))
        self.assertEqual(roof_height(100, 100), 109)

    def test_preview_image_deterministic(self):
        weeks = to_weeks(demo_counts(self.today), self.today)
        one = render_city(weeks, preview=True)
        two = render_city(weeks, preview=True)
        self.assertEqual(one.size, (1280, 410))
        self.assertEqual(one.tobytes(), two.tobytes())

    def test_zero_data_still_renders(self):
        art = render_city(to_weeks({}, self.today))
        self.assertEqual(art.size, (1280, 410))

    def test_markers_preserve_remaining_readme(self):
        raw = "hello\n<!-- lately:start -->\nold\n<!-- lately:end -->\nbye\n"
        self.assertEqual(replace_activity(raw, "new"), "hello\n<!-- lately:start -->\nnew\n<!-- lately:end -->\nbye\n")
        with self.assertRaises(ValueError):
            replace_activity("no markers", "new")

    @patch("refresh.get_json")
    def test_contribution_api(self, api):
        api.return_value = {"data": {"user": {"contributionsCollection": {"contributionCalendar": {
            "weeks": [{"contributionDays": [{"date": "2026-12-27", "contributionCount": 9}]}]
        }}}}}
        self.assertEqual(fetch_counts("neilkumardev", "test", self.today), {self.today: 9})
        api.return_value = {"errors": [{"message": "forbidden"}]}
        with self.assertRaises(RuntimeError):
            fetch_counts("neilkumardev", "test", self.today)

    @patch("refresh.get_json")
    def test_only_public_owned_repos(self, api):
        api.side_effect = [
            {"private": False, "visibility": "public", "owner": {"login": "neilkumardev"}, "pushed_at": "2026-12-20T12:00:00Z"},
            {"private": True, "visibility": "private", "owner": {"login": "neilkumardev"}, "pushed_at": "2026-12-22T12:00:00Z"},
            {"private": False, "owner": {"login": "someone-else"}, "pushed_at": "2026-12-25T12:00:00Z"},
        ]
        rows = public_updates("neilkumardev", [
            {"name": "builderlens", "label": "builderlens"},
            {"name": "hidden", "label": "hidden"},
            {"name": "other", "label": "other"},
        ])
        self.assertEqual(rows, [("2026-12-20", "builderlens", "https://github.com/neilkumardev/builderlens")])
        self.assertIn("Dec 20, 2026", activity_section(rows))

if __name__ == "__main__":
    unittest.main()
