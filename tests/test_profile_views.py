import importlib.util
import json
import sys
import tempfile
import unittest
from datetime import datetime, timedelta, timezone
from pathlib import Path
from unittest.mock import patch
from xml.etree import ElementTree as ET

spec = importlib.util.spec_from_file_location(
    "profile_views", Path(__file__).resolve().parents[1] / "scripts/profile-views.py"
)
views = importlib.util.module_from_spec(spec)
spec.loader.exec_module(views)


def sample(day, total, hour=9):
    stamp = datetime(2026, 12, day, hour, tzinfo=views.KST).astimezone(timezone.utc)
    return {"at": stamp.isoformat(), "total": total}


def graph(history, day):
    today = datetime(2026, 12, day, tzinfo=views.KST)
    return ET.fromstring(views.render(history, today))


class ProfileViewTests(unittest.TestCase):
    def test_equal_counter_and_collector_only_are_zero_points(self):
        history = [sample(18, 560), sample(19, 560), sample(20, 561)]
        self.assertEqual(views.daily_views(history), ({"2026-12-18": 0, "2026-12-19": 0}, set()))
        svg = graph(history, 20)
        self.assertEqual(len(svg.findall(".//{*}path[@class='day']")), 2)

    def test_kst_short_interval_across_midnight(self):
        history = [sample(10, 481, 23), sample(11, 486, 0)]
        self.assertEqual(views.daily_views(history), ({"2026-12-10": 4}, set()))

    def test_missing_boundary_marks_both_estimates_and_preserves_total(self):
        history = [sample(10, 481, 23), sample(12, 501, 0)]
        days, estimated = views.daily_views(history)
        self.assertEqual(days, {"2026-12-10": 9, "2026-12-11": 10})
        self.assertEqual(estimated, set(days))
        self.assertEqual(len(graph(history, 12).findall(".//{*}path[@class='estimate']/{*}title")), 2)

    def test_repeated_reads_stay_in_their_open_interval(self):
        history = [sample(19, 560), sample(20, 567), sample(20, 575, 21),
                   sample(20, 579, 22), sample(21, 585, 0)]
        self.assertEqual(views.daily_views(history[:-1])[0], {"2026-12-19": 6})
        self.assertEqual(views.daily_views(history)[0], {"2026-12-19": 6, "2026-12-20": 15})

    def test_reset_and_long_gap_stay_empty(self):
        history = [sample(1, 3), sample(2, 10), sample(3, 1), sample(4, 5), sample(7, 30)]
        self.assertEqual(views.daily_views(history)[0], {"2026-12-01": 6, "2026-12-03": 3})
        svg = graph(history, 7)
        self.assertEqual(len(svg.findall(".//{*}path[@class='day']")), 2)
        # The chart ends at the last complete day, so only the reset day is empty.
        self.assertEqual(len(svg.findall(".//{*}g[@class='missing']/{*}title")), 1)
        self.assertEqual(svg.find("{*}title").text, "9 views in 3 days")

    def test_history_window(self):
        start = datetime(2026, 1, 1, tzinfo=views.KST)
        h = [{"at": (start + timedelta(days=i)).isoformat(), "total": i*2} for i in range(101)]
        svg = ET.fromstring(views.render(h, start + timedelta(days=100)))
        self.assertEqual(len(svg.findall(".//{*}path[@class='day']")), 90)

    def test_push_and_same_day_retry_do_not_poll_or_mutate_history(self):
        with tempfile.TemporaryDirectory() as tmp:
            h, g = Path(tmp)/"history.json", Path(tmp)/"daily.svg"
            with patch.object(views, "HISTORY", h), patch.object(views, "GRAPH", g), \
                    patch.object(views, "fetch_total", return_value=21) as fetch:
                h.write_text(json.dumps([sample(1, 20)]))
                with patch.object(sys, "argv", ["script", "--render-only"]):
                    views.main()
                    fetch.assert_not_called()
                h.write_text(json.dumps([{"at": datetime.now(timezone.utc).isoformat(), "total": 20}]))
                before = h.read_bytes()
                with patch.object(sys, "argv", ["script"]):
                    views.main()
                    fetch.assert_not_called()
                self.assertEqual(h.read_bytes(), before)
                desktop = ET.parse(g)
                mobile = ET.parse(g.with_name("daily-mobile.svg"))
                self.assertEqual(mobile.getroot().get("width"), "360")
                self.assertEqual(desktop.getroot().get("width"), "840")

    def test_mobile_chart_preserves_values_and_missing_days(self):
        history = [sample(1, 5), sample(2, 7), sample(4, 12), sample(7, 19)]
        today = datetime(2026, 12, 7, tzinfo=views.KST)
        desktop = graph(history, 7)
        mobile = ET.fromstring(views.render(history, today, mobile=True))
        marks = ".//{*}*[@class]/{*}title"
        self.assertEqual(len(mobile.findall(marks)), 3)  # ends at the last complete day
        self.assertEqual([m.text for m in mobile.findall(marks)],
                         [m.text for m in desktop.findall(marks)])


if __name__ == "__main__":
    unittest.main()
