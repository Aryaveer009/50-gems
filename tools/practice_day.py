"""A collection day with practice trading on the live prices. No real order can be placed.

    .venv/bin/python tools/practice_day.py            (collect, and trade on paper as prices arrive)
    .venv/bin/python tools/practice_day.py review     (how the practice trades have gone)
    .venv/bin/python tools/practice_day.py replay     (the same trading on the days already saved)

It runs collect_day.py unchanged and lets the practice session listen to the same prices. Collection
always comes first: if anything in the practice part fails, it is switched off and collecting goes on.

As in the history test: the breakout strategy, a fresh account of 1,00,000 rupees each day, the same
charges, and the "expected gain" check switched off, because this practice is what measures the gain.
The practice bars are kept in data/practice-bars.db, so the collected prices are never touched.
A trade still open if the program stops is lost and not counted.
"""

import contextlib
import io
import sys
import tempfile
from collections.abc import Callable, Sequence
from dataclasses import replace
from datetime import datetime, timedelta
from decimal import Decimal
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from gems import collect_day, history_test, upstox_feed  # noqa: E402
from gems.bar_store import BarStore  # noqa: E402
from gems.bars import BAR_LENGTH, INDIA  # noqa: E402
from gems.execution import Execution  # noqa: E402
from gems.kill_switch import KillSwitch, data_folder  # noqa: E402
from gems.live import PracticeSession  # noqa: E402
from gems.practice_broker import PracticeBroker  # noqa: E402
from gems.price_feed import PriceFeed, Tick  # noqa: E402
from gems.risk_limits import load_limits  # noqa: E402
from gems.run_history_test import read_sectors  # noqa: E402
from gems.store import Store  # noqa: E402
from gems.strategies.breakout import evaluate  # noqa: E402

STRATEGY = evaluate  # change only together with the history test
SLIPPAGE = Decimal("0.05")
DAYS_WANTED, TRADES_WANTED = 60, 200  # before real money can even be discussed (docs/plan.md)


class _Record:
    """Keeps finished trades for good, with the result after costs.

    The pretend broker forgets its orders when the program ends, so there is no open state to
    bring back: each start is a fresh account.
    """

    def __init__(self, path: Path):
        self.store = Store(path)
        self.execution: Execution | None = None

    def load(self):
        return None

    def save(self, state: dict) -> None:
        pass

    def record_trade(self, trade: dict) -> None:
        done = self.execution.trades[trade["idea_id"]]
        costs = history_test.upstox_intraday_costs(SLIPPAGE)
        sales = [self.execution.orders[i] for i in done.stop_ids + done.sell_ids if i in self.execution.orders]
        bought, sold = Decimal(trade["bought"]), Decimal(trade["sold"])
        charges = costs.of(bought, "buy") + sum(costs.of(o.value, "sell") for o in sales if o.filled)
        risked = trade["shares"] * (done.idea.buy_price - done.idea.stop_price)
        result = (sold - bought - charges) / risked
        self.store.record_trade({**trade, "r_after_costs": f"{result:.3f}"})
        print(f"practice: sold {trade['symbol']} ({trade['exit_reason']}), {result:+.2f} R after costs")


class WithPractice:
    """Passes every price to the collector first, then to the practice session."""

    def __init__(self, collector, session: PracticeSession, days_file: Path):
        self.collector, self.session, self.days_file = collector, session, days_file
        self.limits = collector.limits
        self.on = True
        self.told = 0
        self.counted: set[str] = set()

    def _practise(self, action: Callable[[], None]) -> None:
        if not self.on:
            return
        try:
            action()
            self._tell()
        except Exception as error:  # nothing here may stop the collecting
            self.on = False
            print(f"practice stopped for today: {type(error).__name__}. Collecting goes on.")

    def _tell(self) -> None:
        for idea, decision in self.session.decisions[self.told:]:
            when = f"{idea.created_at.astimezone(INDIA):%H:%M}"
            answer = f"buying {decision.quantity}" if decision.approved else "blocked: " + "; ".join(decision.reasons)
            print(f"practice: idea for {idea.symbol} at {when}, {answer}")
        self.told = len(self.session.decisions)

    def _count_day(self, now: datetime) -> None:
        today = now.astimezone(INDIA).date().isoformat()
        if today in self.counted or now.astimezone(INDIA).time() < self.limits.market_opens_at:
            return
        before = self.days_file.read_text(encoding="utf-8").split() if self.days_file.exists() else []
        if today not in before:
            with open(self.days_file, "a", encoding="utf-8") as days:
                days.write(today + "\n")
        self.counted.add(today)

    def on_connected(self, now: datetime) -> None:
        self.collector.on_connected(now)
        self._practise(lambda: self.session.feed.connected(now))

    def on_disconnected(self) -> None:
        self.collector.on_disconnected()
        self._practise(self.session.feed.disconnected)

    def on_tick(self, tick, now: datetime) -> None:
        self.collector.on_tick(tick, now)
        if tick.time - now <= upstox_feed.AHEAD_LIMIT:
            self._practise(lambda: self.session.on_tick(tick, now))

    def on_time(self, now: datetime) -> None:
        self.collector.on_time(now)

        def step():
            self._count_day(now)
            self.session.on_time(now)

        self._practise(step)


def make_session(folder: Path, sectors: dict | None = None, strategy: Callable = STRATEGY) -> PracticeSession:
    limits = load_limits()
    record = _Record(folder / "practice.db")
    execution = Execution(PracticeBroker(), limits, history_test.CAPITAL,
                          KillSwitch(folder / "kill_switch.txt"), record)
    record.execution = execution

    def measured(bars):
        idea = strategy(bars)
        return None if idea is None else replace(idea, expected_r_after_costs=limits.min_expected_r_after_costs)

    sectors = sectors if sectors is not None else read_sectors(ROOT / "config" / "nifty50" / "sectors.txt")
    return PracticeSession(PriceFeed(limits.oldest_price_seconds), BarStore(folder / "practice-bars.db"),
                           execution, sectors, measured)


def follow(collector, folder: Path):
    """The collector with practice trading added, or the collector alone if that cannot be set up."""
    try:
        session = make_session(folder)
    except Exception as error:
        print(f"practice could not start: {type(error).__name__}. Collecting goes on.")
        return collector
    print("practice trading is on (paper only)")
    return WithPractice(collector, session, folder / "practice-days.txt")


def replay_day(bars: list, folder: Path, sectors: dict | None = None) -> list[dict]:
    """One saved day through the live practice code. A saved bar holds four prices, not every trade, so
    they are played as open, low, high, close: the low first, so a doubtful bar counts as the stop."""
    session = make_session(folder, sectors)
    slots: dict[datetime, list] = {}
    for bar in bars:
        slots.setdefault(bar.start, []).append(bar)
    session.feed.connected(min(slots))
    for start in sorted(slots):
        # The open comes just after the bar before ended, so a buy waiting on it can fill. The low is
        # more than 60 seconds later, when an unfilled buy has been cancelled, as in the history test.
        for seconds, side in ((5, "open"), (100, "low"), (200, "high"), (298, "close")):
            for bar in slots[start]:
                moment = start + timedelta(seconds=seconds)
                session.on_tick(Tick(bar.symbol, getattr(bar, side), moment, bar.volume if side == "close" else 0),
                                moment)
        session.on_time(start + BAR_LENGTH + timedelta(seconds=4))
    return session.execution.store.store.finished_trades()


def replay(folder: Path, sectors: dict | None = None) -> list[str]:
    """Every saved day, each with a fresh account. Nothing is kept and the real record is not touched."""
    if not (folder / "prices.db").exists():
        return ["No prices have been collected yet."]
    store = BarStore(folder / "prices.db")
    lines, results = ["Saved days, played through the practice code. Paper only, not the history test."], []
    for day in store.days():
        bars = [bar for share in store.symbols() for bar in store.day(share, day)]
        with tempfile.TemporaryDirectory() as scratch, contextlib.redirect_stdout(io.StringIO()):
            trades = replay_day(bars, Path(scratch), sectors)
        made = [Decimal(trade["r_after_costs"]) for trade in trades]
        results += made
        total = f", {sum(made):+.2f} R in all" if made else ""
        lines.append(f"  {day}: {len(made)} trades{total}")
    if results:
        lines.append(f"Trades: {len(results)}. Made money: {sum(r > 0 for r in results)}. "
                     f"Average after costs: {sum(results) / len(results):+.2f} R.")
    lines.append("A few days prove nothing. Do not change the strategy because of them.")
    return lines


def recorded(folder: Path) -> list[dict]:
    """The finished practice trades, oldest first. Looking creates nothing."""
    path = folder / "practice.db"
    return [t for t in (Store(path).finished_trades() if path.exists() else []) if "r_after_costs" in t]


def review(folder: Path) -> list[str]:
    days_file = folder / "practice-days.txt"
    days = len(set(days_file.read_text(encoding="utf-8").split())) if days_file.exists() else 0
    trades = recorded(folder)
    lines = [f"Practice days: {days} of the {DAYS_WANTED} needed. Trades: {len(trades)} of {TRADES_WANTED}."]
    if trades:
        results = [Decimal(t["r_after_costs"]) for t in trades]
        lines.append(f"Average after costs: {sum(results) / len(results):+.2f} R. "
                     f"Trades that made money: {sum(r > 0 for r in results)} of {len(results)}.")
    lines.append("Paper money only. A few trades prove nothing.")
    return lines


def main(arguments: Sequence[str], folder: Path | None = None, **collecting) -> int:
    """`collecting` is handed to collect_day.main, so tests can give it a made-up clock and market."""
    folder = folder or data_folder()
    if list(arguments) == ["review"]:
        print("\n".join(review(folder)))
        return 0
    if list(arguments) == ["replay"]:
        print("\n".join(replay(folder)))
        return 0
    listen = upstox_feed.run_feed

    def with_practice(open_url, connect, sink, names, clock, sleep, should_stop):
        listen(open_url, connect, follow(sink, folder), names, clock, sleep, should_stop)

    upstox_feed.run_feed = with_practice
    try:
        return collect_day.main(list(arguments), folder, **collecting)
    finally:
        upstox_feed.run_feed = listen


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
