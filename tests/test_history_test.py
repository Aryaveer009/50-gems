"""All prices here are made up. None of these numbers is a real result."""

import unittest
from dataclasses import replace
from datetime import date, datetime, timedelta
from decimal import Decimal

from gems.bars import BAR_LENGTH, INDIA, Bar
from gems.history_test import Costs, Result, random_buying_runs, run, upstox_intraday_costs, verdict
from gems.risk_limits import load_limits

LIMITS = load_limits()
ZERO = Decimal(0)
FREE = Costs(ZERO, ZERO, ZERO, ZERO, ZERO, ZERO)
SECTORS = {"AAA": "one", "BBB": "two"}
DAY_1, DAY_2 = date(2027, 1, 4), date(2027, 1, 5)

QUIET = ("100.00", "100.40", "99.60", "100.00")
BREAKOUT = ("100.00", "101.00", "99.90", "100.90")  # buy 100.90, stop 99.70, target 103.30
ENTRY = ("100.90", "101.00", "100.80", "101.00")
CALM = ("101.00", "101.00", "100.80", "101.00")


def session(day, after=(ENTRY,), breakout=True, symbol="AAA", volume=1000):
    """One day from 09:15 to 15:00. The breakout candle ends at 10:45, with the BREAKOUT bar as its last."""
    rows = [QUIET] * 17 + ([BREAKOUT, *after] if breakout else [])
    rows += [CALM if breakout else QUIET] * (70 - len(rows))
    opening = datetime(day.year, day.month, day.day, 9, 15, tzinfo=INDIA)
    return [Bar(symbol, opening + i * BAR_LENGTH, *map(Decimal, row), volume=volume)
            for i, row in enumerate(rows)]


def one_trade(after, costs=FREE):
    days = {DAY_1: {"AAA": session(DAY_1, breakout=False)}, DAY_2: {"AAA": session(DAY_2, after)}}
    return run(days, SECTORS, LIMITS, costs)


class Fills(unittest.TestCase):
    def check(self, after, r, reason):
        results = one_trade(after)
        self.assertEqual(len(results), 1, results)
        self.assertAlmostEqual(float(results[0].r), r, places=4)
        self.assertEqual(results[0].exit_reason, reason)

    def test_target(self):
        self.check((ENTRY, ("101.00", "103.50", "100.90", "101.00")), 2.0, "target")

    def test_stop(self):
        self.check((ENTRY, ("101.00", "101.10", "99.50", "100.00")), -1.0, "stop")

    def test_stop_counts_first_when_one_bar_touches_both(self):
        self.check((ENTRY, ("101.00", "104.00", "99.00", "101.00")), -1.0, "stop")

    def test_jump_past_the_stop_sells_at_the_worse_price(self):
        self.check((ENTRY, ("98.00", "98.20", "97.90", "98.00")), (98 - 100.9) / 1.2, "stop")

    def test_jump_past_the_target_sells_at_the_open(self):
        self.check((ENTRY, ("104.00", "104.00", "101.00", "101.00")), (104 - 100.9) / 1.2, "target")

    def test_still_held_at_the_end_of_the_day_is_sold(self):
        self.check((ENTRY,), (101 - 100.9) / 1.2, "15:00")

    def test_no_buy_if_the_next_bar_opens_above_our_price(self):
        self.assertEqual(one_trade((("101.50", "102.00", "100.00", "101.50"),)), [])

    def test_costs_and_slippage_lower_the_result(self):
        costs = replace(FREE, slippage_pct=Decimal("0.05"))
        after = (ENTRY, ("101.00", "103.50", "100.90", "101.00"))
        # 0.05% of (100.90 + 103.30) a share, out of 1.20 risked a share
        self.assertAlmostEqual(float(one_trade(after, costs)[0].r), 2.0 - 0.1021 / 1.2, places=4)

    def test_brokerage_is_capped_and_taxed(self):
        costs = Costs(Decimal("0.03"), Decimal(20), Decimal(18), ZERO, ZERO, ZERO)
        self.assertEqual(costs.of(Decimal(10000), "buy"), Decimal("3.54"))
        self.assertEqual(costs.of(Decimal(1000000), "sell"), Decimal("23.6"))

    def test_missing_bars_after_buying_stop_the_test(self):
        days = {DAY_1: {"AAA": session(DAY_1, breakout=False)}, DAY_2: {"AAA": session(DAY_2)[:20]}}
        with self.assertRaises(ValueError):
            run(days, SECTORS, LIMITS, FREE)


class Choosing(unittest.TestCase):
    def test_most_traded_share_of_the_day_before_goes_first(self):
        days = {
            DAY_1: {"AAA": session(DAY_1, breakout=False, volume=10),
                    "BBB": session(DAY_1, breakout=False, symbol="BBB", volume=9999)},
            DAY_2: {"AAA": session(DAY_2), "BBB": session(DAY_2, symbol="BBB")},
        }
        results = run(days, SECTORS, replace(LIMITS, max_open_positions=1), FREE)
        self.assertEqual([r.symbol for r in results], ["BBB"])

    def test_two_shares_signalling_together_are_both_bought(self):
        after = (ENTRY, ("101.00", "103.50", "100.90", "101.00"))
        days = {
            DAY_1: {s: session(DAY_1, breakout=False, symbol=s) for s in SECTORS},
            DAY_2: {s: session(DAY_2, after, symbol=s) for s in SECTORS},
        }
        results = run(days, SECTORS, LIMITS, FREE)
        self.assertEqual(sorted((r.symbol, r.exit_reason, r.r) for r in results),
                         [("AAA", "target", 2), ("BBB", "target", 2)])

    def test_random_buying_uses_the_same_time_and_exits(self):
        days = {DAY_1: {"AAA": session(DAY_1, breakout=False)}, DAY_2: {"AAA": session(DAY_2)}}
        real = run(days, SECTORS, LIMITS, FREE)
        # only one day to choose from, so every random run repeats the real trade
        runs = random_buying_runs(days, real, SECTORS, LIMITS, FREE, runs=3)
        self.assertEqual(len(runs), 3)
        for average in runs:
            self.assertAlmostEqual(average, float(real[0].r), places=4)

    def test_random_buying_with_nothing_to_copy_is_an_error(self):
        days = {DAY_1: {"AAA": session(DAY_1, breakout=False)}, DAY_2: {"AAA": session(DAY_2)}}
        with self.assertRaises(ValueError):
            random_buying_runs(days, [], SECTORS, LIMITS, FREE, runs=2)


class Verdict(unittest.TestCase):
    def results(self, count, r):
        return [Result(date(2024 + i % 3, 1, 1) + timedelta(days=i), "AAA", "10:25",
                       Decimal(r), "target") for i in range(count)]

    def test_passes_only_when_every_rule_holds(self):
        good = self.results(200, "0.2")
        self.assertTrue(verdict(good, [0.0] * 20, good)["passed"])

    def test_each_rule_can_fail_it(self):
        for results, random_runs in (
            (self.results(199, "0.2"), [0.0] * 20),
            (self.results(200, "-0.1"), [-0.5] * 20),
            (self.results(200, "0.2"), [0.3] * 20),
            ([], [0.0] * 20),
            (self.results(200, "0.2"), []),
        ):
            self.assertFalse(verdict(results, random_runs, results)["passed"])

    def test_it_must_still_make_money_at_the_higher_slippage(self):
        results = self.results(200, "0.2")
        for wider in (self.results(200, "-0.01"), self.results(200, "0"), []):
            decision = verdict(results, [0.0] * 20, wider)
            self.assertFalse(decision["checks"]["average above 0 R at 0.10% slippage"])
            self.assertFalse(decision["passed"])
        self.assertTrue(verdict(results, [0.0] * 20, self.results(200, "0.01"))["passed"])

    def test_it_must_beat_19_of_20_random_runs_not_just_their_average(self):
        results = self.results(200, "0.2")
        self.assertTrue(verdict(results, [0.1] * 19 + [0.5], results)["passed"])      # beats 19 of 20
        self.assertFalse(verdict(results, [0.1] * 18 + [0.5] * 2, results)["passed"])  # beats 18 of 20
        # The average of these runs is 0.045, far below 0.2, so the old rule would have passed it.
        lucky_few = [0.0] * 17 + [0.3] * 3
        decision = verdict(results, lucky_few, results)
        self.assertEqual(decision["random_runs_beaten"], 17)
        self.assertFalse(decision["passed"])

    def test_a_profit_from_luck_fails_the_range_rule(self):
        mixed = self.results(100, "2.0") + self.results(200, "-0.99")
        checks = verdict(mixed, [-1.0] * 20, mixed)["checks"]
        self.assertTrue(checks["average above 0 R"])
        self.assertFalse(checks["low end of 95% range above 0 R"])


class UpstoxCosts(unittest.TestCase):
    """Worked examples from the charges page of 16 December 2026, with made-up trades."""

    def round_trip(self, value, slippage="0"):
        costs = upstox_intraday_costs(Decimal(slippage))
        return costs.of(Decimal(value), "buy") + costs.of(Decimal(value), "sell")

    def test_a_16600_rupee_trade_costs_about_45_rupees(self):
        # brokerage 16.60 + 18% GST = 19.588 each way; other charges (0.0069 + 0.0289)% of 16,600 = 5.9428
        self.assertEqual(self.round_trip(16600), Decimal("45.1188"))

    def test_slippage_is_added_on_each_side(self):
        self.assertEqual(self.round_trip(16600, "0.05"), Decimal("45.1188") + Decimal("16.6"))
        self.assertEqual(self.round_trip(16600, "0.10"), Decimal("45.1188") + Decimal("33.2"))

    def test_brokerage_stops_at_20_rupees_on_a_big_order(self):
        # 1,00,000 rupees: 0.1% would be 100, so 20 + 18% GST = 23.60 each way
        self.assertEqual(self.round_trip(100000), Decimal("47.20") + Decimal("0.0358") * 1000)

    def test_only_the_sell_pays_stt_and_only_the_buy_pays_stamp_duty(self):
        costs = upstox_intraday_costs(Decimal(0))
        buy, sell = costs.of(Decimal(100000), "buy"), costs.of(Decimal(100000), "sell")
        self.assertEqual(sell - buy, Decimal(100000) * (Decimal("0.0289") - Decimal("0.0069")) / 100)
        self.assertGreater(sell, buy)


if __name__ == "__main__":
    unittest.main()
