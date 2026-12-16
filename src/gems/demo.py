"""Made-up price stories for the practice screen. Nothing here is real.

The breakout strategy reads made-up 5-minute bars and suggests a trade idea. The
risk engine and order handling apply every rule; the screen only asks for the
next price.
"""

from dataclasses import dataclass, replace
from datetime import datetime, timedelta
from decimal import Decimal

from gems.bars import BAR_LENGTH, INDIA, Bar
from gems.execution import Execution
from gems.kill_switch import KillSwitch
from gems.practice_broker import PracticeBroker
from gems.risk_limits import load_limits
from gems.strategies.breakout import LOOKBACK, evaluate

SYMBOL = "SAMPLE"
STARTING_CASH = Decimal(100000)
OPENING = datetime(2027, 1, 4, 9, 15, tzinfo=INDIA)
# (open, high, low, close), all made up: a quiet hour, then one bar that breaks out.
QUIET = ("100.00", "100.40", "99.60", "100.00")
BREAKOUT = ("100.00", "101.00", "99.90", "100.90")
# The strategy gives no expected gain, because nothing has been tested. Practice
# stories make one up so the idea can be bought.
MADE_UP_GAIN = Decimal("0.20")


@dataclass(frozen=True)
class Story:
    prices: tuple = ()  # (seconds after the idea, made-up price)
    fresh: bool = True  # is the price data fresh?
    delay: int = 0  # seconds between the idea and asking the risk engine
    gain: Decimal | None = MADE_UP_GAIN


STORIES = {
    "Price reaches the target": Story(((1, "100.90"), (300, "102.10"), (600, "103.30"), (605, "103.30"))),
    "Price falls to the stop": Story(((1, "100.90"), (300, "100.20"), (600, "99.70"))),
    "Price jumps past the stop": Story(((1, "100.90"), (300, "98.00"))),
    "Price never comes down to our buy": Story(((10, "101.20"), (40, "101.40"), (70, "100.90"))),
    "Time limit runs out": Story(((1, "100.90"), (1800, "101.50"), (5400, "101.60"))),
    "Blocked: price data is old": Story(fresh=False),
    "Blocked: the idea is too old": Story(delay=61),
    "Blocked: no expected gain (what the strategy really gives)": Story(gain=None),
}


def made_up_bars() -> list[Bar]:
    rows = [QUIET] * (LOOKBACK + 1) + [BREAKOUT]
    return [
        Bar(SYMBOL, OPENING + i * BAR_LENGTH, *map(Decimal, row), volume=1000)
        for i, row in enumerate(rows)
    ]


class Demo:
    def __init__(self, name: str, switch: KillSwitch | None = None):
        story = STORIES[name]
        self.prices = story.prices
        self.steps_taken = 0
        self.price = None
        self.seen_prices: list[dict] = []  # for the chart
        self.fills: list[dict] = []  # what the broker filled, and when we saw it
        self._seen_fills: dict[str, tuple] = {}
        self.idea = replace(evaluate(made_up_bars()), expected_r_after_costs=story.gain)
        self.now = self.idea.created_at + timedelta(seconds=story.delay)
        self.broker = PracticeBroker()
        self.execution = Execution(self.broker, load_limits(), STARTING_CASH, switch)
        self.decision = self.execution.submit(self.idea, "MADE-UP SECTOR", self.now, story.fresh)
        self._note_fills()

    @property
    def done(self) -> bool:
        trade = self.execution.trades.get(self.idea.idea_id)
        return trade is None or trade.closed or self.steps_taken >= len(self.prices)

    def step(self) -> None:
        if self.done:
            return
        seconds, price = self.prices[self.steps_taken]
        self.steps_taken += 1
        self.now = self.idea.created_at + timedelta(seconds=seconds)
        self.price = Decimal(price)
        self.execution.on_price(SYMBOL, self.price, self.now)
        self.seen_prices.append({"time": self.now, "price": self.price})
        self._note_fills()

    def emergency_stop(self, sell_everything: bool = False) -> None:
        """Turn the kill switch on and let the order handling act on it at once."""
        self.execution.switch.engage(sell_everything)
        self.execution.sync(self.now)
        self._note_fills()

    def _note_fills(self) -> None:
        """Remember anything newly filled, at the price the broker says it got."""
        for order in self.broker.orders.values():
            filled, value = self._seen_fills.get(order.client_id, (0, Decimal(0)))
            if order.filled > filled:
                shares = order.filled - filled
                self.fills.append({
                    "time": self.now,
                    "side": "Bought" if order.side == "buy" else "Sold",
                    "shares": shares,
                    "price": (order.value - value) / shares,
                })
                self._seen_fills[order.client_id] = (order.filled, order.value)

    def chart(self) -> dict:
        """What the price chart shows. All of it is made up."""
        longest = max((seconds for seconds, _ in self.prices), default=0)
        return {
            "bars": made_up_bars(),
            "prices": list(self.seen_prices),
            "fills": list(self.fills),
            "since": self.idea.created_at,
            "levels": [
                ("Target", self.idea.target_price),
                ("Buy at", self.idea.buy_price),
                ("Stop", self.idea.stop_price),
            ],
            # The story's last moment, so the chart does not jump at every step.
            "until": self.idea.created_at + timedelta(seconds=longest),
        }

    def _events(self, trade, bought: int) -> list[tuple[str, str]]:
        """What happened so far, oldest first, in plain words."""
        made = self.idea.created_at.strftime("%H:%M:%S")
        events = [(made, f"The {self.idea.strategy} rule suggested buying at ₹{self.idea.buy_price:,.2f}.")]
        if not self.decision.approved:
            return events + [(made, "The risk check blocked it: no order was sent.")]
        events.append((made, f"The risk check passed: a buy for {self.decision.quantity} shares was sent."))
        events += [(f"{fill['time']:%H:%M:%S}",
                    f"{fill['side']} {fill['shares']} shares at ₹{fill['price']:,.2f}.")
                   for fill in self.fills]
        if trade and trade.closed:
            why = f"The trade is closed. Why: {trade.exit_reason}." if bought else \
                "The buy was not filled in time, so it was cancelled."
            events.append((self.now.strftime("%H:%M:%S"), why))
        return events

    def run_to_end(self) -> None:
        while not self.done:
            self.step()

    def view(self) -> dict:
        """Everything the screen shows, read from the order handling."""
        trade = self.execution.trades.get(self.idea.idea_id)
        held = self.execution.held(trade) if trade else 0
        stopped = sum(
            order.remaining
            for order_id, order in self.execution.orders.items()
            if trade and order_id in trade.stop_ids
        )
        bought = sum(o.filled for o in self.broker.orders.values() if o.side == "buy")
        result = None
        if trade is None:
            status = "No order was sent."
        elif trade.closed and not bought:
            status = "Nothing was bought. The unfilled buy was cancelled."
        elif trade.closed:
            status = f"Sold. Why: {trade.exit_reason}."
            result = self.execution.cash() - STARTING_CASH
        elif held:
            status = f"Holding {held} shares."
        else:
            status = "Buy order is waiting. Accepted is not the same as filled."
        shares = self.decision.quantity if self.decision.approved else 0
        risk_each = self.idea.buy_price - self.idea.stop_price
        gain_each = self.idea.target_price - self.idea.buy_price
        bars = made_up_bars()
        seen = [p["price"] for p in self.seen_prices]
        last = self.price if self.price is not None else bars[-1].close
        opened = bars[0].open
        if trade is None:
            stage = "Blocked" if not self.decision.approved else "No order"
        elif trade.closed:
            stage = "Closed" if bought else "Not filled"
        else:
            stage = "In the trade" if held else "Waiting to fill"
        return {
            "stage": stage,
            "shares": shares,
            "at_risk": shares * risk_each,
            "could_gain": shares * gain_each,
            "reward_to_risk": gain_each / risk_each,
            "ticker": {
                "last": last,
                "change": last - opened,
                "change_pct": (last - opened) * 100 / opened,
                "open": opened,
                "high": max([bar.high for bar in bars] + seen),
                "low": min([bar.low for bar in bars] + seen),
            },
            "events": self._events(trade, bought),
            "status": status,
            "time": self.now.strftime("%H:%M:%S"),
            "price": self.price,
            "held": held,
            "stopped": stopped,
            "cash": self.execution.cash(),
            "total": self.execution.equity(),
            "result": result,
            "orders": [
                {
                    "Order": order.side,
                    "Type": order.kind,
                    "Shares": order.quantity,
                    "Filled": order.filled,
                    "Status": order.status,
                }
                for order in self.broker.orders.values()
            ],
        }
