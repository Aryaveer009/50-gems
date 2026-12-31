"""tools/quant_checks.py, on made-up returns only."""

import random
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "tools"))

import quant_checks as q  # noqa: E402

chooser = random.Random(5)
MARKET = [chooser.gauss(0.0005, 0.01) for _ in range(1000)]
NOISE = [chooser.gauss(0.0, 0.002) for _ in range(1000)]


class Ratios(unittest.TestCase):
    def test_sharpe_grows_with_return_and_is_zero_for_a_flat_line(self):
        self.assertGreater(q.sharpe([r + 0.001 for r in MARKET]), q.sharpe(MARKET))
        self.assertEqual(q.sharpe([0.0] * 10), 0.0)
        self.assertEqual(q.sortino([0.01] * 10), 0.0)  # no falls to measure risk by

    def test_regression_finds_the_beta_and_alpha_put_in(self):
        rule = [0.001 + 0.5 * m + n for m, n in zip(MARKET, NOISE)]
        beta, alpha, t = q.regress(rule, MARKET)
        self.assertAlmostEqual(beta, 0.5, delta=0.03)
        self.assertAlmostEqual(alpha, 0.001, delta=0.0002)
        self.assertGreater(t, 10)

    def test_half_the_market_has_no_alpha(self):
        half = [0.5 * m for m in MARKET]
        self.assertAlmostEqual(q.regress(half, MARKET)[1], 0.0, places=12)
        self.assertEqual(q.sharpe_gap_range(half, MARKET, samples=100), (0.0, 0.0))


class Luck(unittest.TestCase):
    def test_more_tries_raise_the_bar(self):
        self.assertEqual(q.best_by_luck(1, 0.05), 0.0)
        self.assertLess(q.best_by_luck(10, 0.05), q.best_by_luck(100, 0.05))

    def test_a_result_looks_less_sure_after_many_tries(self):
        rule = [n + 0.00015 for n in NOISE]
        trials = [[chooser.gauss(chooser.gauss(0, 0.0002), 0.002) for _ in range(1000)] for _ in range(30)]
        self.assertLess(q.deflated(rule, trials, 100), q.chance_above(rule, 0.0))


if __name__ == "__main__":
    unittest.main()
