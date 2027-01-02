"""Is a result skill, or market drift and luck? The standard checks, on the rules of docs/steady-batch.md.

    .venv/bin/python tools/quant_checks.py data/history-YYYY-MM-DD.db data/daily-2016-2021.db

- Sharpe and Sortino ratios (cash earns nothing, so no risk-free rate is taken off).
- Beta and alpha against holding every member: what is left after taking out "it was just the market".
- A 95% range for the gap in Sharpe ratio to holding, by resampling blocks of 20 days.
- The deflated Sharpe ratio (Bailey and Lopez de Prado, 2014) of the alpha part: the chance it is above
  what the best of N tries would show by luck.

Prints no prices.
"""

import math
import random
import sys
from collections.abc import Sequence
from pathlib import Path
from statistics import NormalDist, mean, pstdev

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(Path(__file__).resolve().parent))

YEAR = 248  # market days
EULER = 0.5772156649015329
NORMAL = NormalDist()


def sharpe(returns: Sequence[float]) -> float:
    """Yearly. 0 when the returns never move."""
    spread = pstdev(returns)
    return mean(returns) / spread * math.sqrt(YEAR) if spread else 0.0


def sortino(returns: Sequence[float]) -> float:
    """Like sharpe, but only the falls count as risk."""
    down = math.sqrt(mean(min(r, 0.0) ** 2 for r in returns))
    return mean(returns) / down * math.sqrt(YEAR) if down else 0.0


def regress(rule: Sequence[float], market: Sequence[float]) -> tuple[float, float, float]:
    """(beta, alpha per day, t-statistic of alpha) from rule = alpha + beta * market."""
    mx, my, n = mean(market), mean(rule), len(rule)
    spread = sum((x - mx) ** 2 for x in market)
    beta = sum((x - mx) * (y - my) for x, y in zip(market, rule)) / spread
    alpha = my - beta * mx
    left = sum((y - alpha - beta * x) ** 2 for x, y in zip(market, rule))
    error = math.sqrt(left / (n - 2) * (1 / n + mx ** 2 / spread))
    return beta, alpha, alpha / error if error else 0.0


def beyond_market(rule: Sequence[float], market: Sequence[float]) -> list[float]:
    """The part of each day's return that holding at the same beta does not explain."""
    beta = regress(rule, market)[0]
    return [y - beta * x for x, y in zip(market, rule)]


def chance_above(returns: Sequence[float], bar: float) -> float:
    """Probabilistic Sharpe ratio: the chance the true daily Sharpe is above `bar`, allowing for skew and
    fat tails."""
    n, middle, spread = len(returns), mean(returns), pstdev(returns)
    if not spread:
        return 0.0
    ratio = middle / spread
    skew = mean(((r - middle) / spread) ** 3 for r in returns)
    kurtosis = mean(((r - middle) / spread) ** 4 for r in returns)
    width = math.sqrt(max(1 - skew * ratio + (kurtosis - 1) / 4 * ratio ** 2, 1e-12))
    return NORMAL.cdf((ratio - bar) * math.sqrt(n - 1) / width)


def best_by_luck(tries: int, spread: float) -> float:
    """The daily Sharpe the best of `tries` worthless rules would be expected to show."""
    if tries < 2:
        return 0.0
    return spread * ((1 - EULER) * NORMAL.inv_cdf(1 - 1 / tries) + EULER * NORMAL.inv_cdf(1 - 1 / (tries * math.e)))


def deflated(returns: Sequence[float], trial_returns: Sequence[Sequence[float]], tries: int) -> float:
    ratios = [mean(r) / pstdev(r) for r in trial_returns if pstdev(r)]
    return chance_above(returns, best_by_luck(tries, pstdev(ratios)))


def sharpe_gap_range(rule: Sequence[float], market: Sequence[float], block: int = 20, samples: int = 2000,
                     seed: int = 1) -> tuple[float, float]:
    """95% range of sharpe(rule) - sharpe(market), resampling the same blocks of days from both."""
    chooser, n = random.Random(seed), len(rule)
    gaps = []
    for _ in range(samples):
        picked = []
        while len(picked) < n:
            start = chooser.randrange(n)
            picked += [(start + i) % n for i in range(block)]
        picked = picked[:n]
        gaps.append(sharpe([rule[i] for i in picked]) - sharpe([market[i] for i in picked]))
    gaps.sort()
    return gaps[int(samples * 0.025)], gaps[int(samples * 0.975)]


def tries_written_down(registry: Path = ROOT / "docs" / "strategy_registry.md") -> int:
    import control_room
    return sum(int(row["versions tried"]) for row in control_room.research(registry))


def main(arguments: Sequence[str]) -> int:
    if len(arguments) != 2:
        print("Use: quant_checks.py data/history-YYYY-MM-DD.db data/daily-2016-2021.db")
        return 2
    import check_calm_size
    import try_steady_batch as steady

    market = steady.Market(Path(arguments[0]), Path(arguments[1]))
    wanted = {rule.__name__: rule(market) for rule in steady.RULES}
    nearby = [check_calm_size.rule(market, aim, window)
              for aim in (0.08, 0.10, 0.12, 0.15) for window in (10, 20, 40, 60)]
    tries = tries_written_down()
    for first, last in ((2017, 2021), (2022, 2023), (2017, 2023)):
        returns = {name: [g for _, g in steady.play(market, w, first, last)] for name, w in wanted.items()}
        hold = returns["hold"]
        trials = [beyond_market(r, hold) for name, r in returns.items() if name != "hold"]
        trials += [beyond_market([g for _, g in steady.play(market, w, first, last)], hold) for w in nearby]
        print(f"--- {first}-{last}: {len(hold)} days, {tries} tries written down")
        for name, rule in returns.items():
            line = f"  {name:14} Sharpe {sharpe(rule):4.2f}, Sortino {sortino(rule):4.2f}"
            if name != "hold":
                beta, alpha, t = regress(rule, hold)
                low, high = sharpe_gap_range(rule, hold)
                chance = deflated(beyond_market(rule, hold), trials, tries)
                line += (f", beta {beta:4.2f}, alpha {100 * alpha * YEAR:+5.1f}% a year (t {t:+.1f}), "
                         f"Sharpe gap to hold {low:+.2f} to {high:+.2f}, deflated {100 * chance:3.0f}%")
            print(line)
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
