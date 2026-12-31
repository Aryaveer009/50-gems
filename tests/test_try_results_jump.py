"""tools/try_results_jump.py, on made-up prices only."""

import sys
import unittest
from datetime import date, timedelta
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "tools"))

import try_results_jump as r  # noqa: E402


def rows(last_close=105.0, last_volume=2500, last_day=date(2030, 1, 30), count=30):
    out = [(last_day - timedelta(days=count - 1 - i), 100.0, 101.0, 99.0, 100.0, 1000) for i in range(count)]
    out[-1] = (last_day, 100.0, 106.0, 99.0, last_close, last_volume)
    return out


class Jump(unittest.TestCase):
    def test_a_big_busy_jump_in_season_is_a_signal(self):
        rank, stop, target = r.jump_rule()(rows(), 29)
        self.assertAlmostEqual(rank, -0.05)
        self.assertAlmostEqual(stop, 2 * (19 * 2 + 7) / 20)
        self.assertIsNone(target)

    def test_small_quiet_or_out_of_season_is_not(self):
        rule = r.jump_rule()
        self.assertIsNone(rule(rows(last_close=102.0), 29))
        self.assertIsNone(rule(rows(last_volume=1900), 29))
        self.assertIsNone(rule(rows(last_day=date(2030, 3, 15)), 29))

    def test_later_rows_change_nothing(self):
        longer = rows() + [(date(2030, 2, 1), 200.0, 200.0, 200.0, 200.0, 1)]
        self.assertEqual(r.jump_rule()(longer, 29), r.jump_rule()(rows(), 29))

    def test_the_season_dates(self):
        for day, wanted in ((date(2030, 2, 14), True), (date(2030, 2, 15), False), (date(2030, 5, 30), True),
                            (date(2030, 5, 31), False), (date(2030, 9, 30), False), (date(2030, 11, 1), True)):
            self.assertEqual(r.in_season(day), wanted, day)

    def test_the_average_share_is_taken_over_the_same_days(self):
        days = [date(2030, 1, 1), date(2030, 1, 2)]
        daily = {"A": [(days[0], 100, 0, 0, 101, 1), (days[1], 101, 0, 0, 110, 1)],
                 "B": [(days[0], 200, 0, 0, 200, 1), (days[1], 200, 0, 0, 190, 1)]}
        where = {s: {row[0]: i for i, row in enumerate(found)} for s, found in daily.items()}
        self.assertAlmostEqual(r.market_change(daily, where, lambda _: {"A", "B"}, *days), (0.10 - 0.05) / 2)


if __name__ == "__main__":
    unittest.main()
