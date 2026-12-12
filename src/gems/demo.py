"""Made-up price stories for the practice screen. Nothing here is real.

The screen only asks for the next price. Every rule is applied by the risk
engine and the order handling, never here.
"""

from datetime import datetime, timedelta
from decimal import Decimal

from gems.execution import Execution
from gems.practice_broker import PracticeBroker
from gems.risk_engine import INDIA
from gems.risk_limits import load_limits
from gems.trade_idea import TradeIdea

SYMBOL = "SAMPLE"
STARTING_CASH = Decimal(100000)
START = datetime(2027, 1, 4, 10, 0, tzinfo=INDIA)

# name: (is the price data fresh?, [(seconds after 10:00, made-up price)])
STORIES = {
    "Price reaches the target": (True, [(1, "100.00"), (300, "101.40"), (600, "103.00"), (605, "103.00")]),
    "Price falls to the stop": (True, [(1, "100.00"), (300, "99.20"), (600, "98.50")]),
    "Price jumps past the stop": (True, [(1, "100.00"), (300, "97.00")]),
    "Price never comes down to our buy": (True, [(10, "100.60"), (40, "100.80"), (70, "100.00")]),
    "Time limit runs out": (True, [(1, "100.00"), (1800, "100.90"), (5400, "101.00")]),
    "Blocked: price data is old": (False, []),
}

MADE_UP_IDEA = {
    "idea_id": "MADE-UP-0001",
    "symbol": SYMBOL,
    "strategy": "breakout",
    "buy_price": "100.00",
    "stop_price": "98.50",
    "target_price": "103.00",
    "created_at": "2027-01-04T10:00:00+05:30",
    "expires_at": "2027-01-04T11:30:00+05:30",
    "agent_answers": [],
    "reasons": ["Made-up example, not a real share or price"],
    "expected_r_after_costs": "0.30",  # made up, so the example can be bought
}


class Demo:
    def __init__(self, story: str):
        fresh, self.prices = STORIES[story]
        self.steps_taken = 0
        self.now = START
        self.price = None
        self.idea = TradeIdea.from_dict(MADE_UP_IDEA)
        self.broker = PracticeBroker()
        self.execution = Execution(self.broker, load_limits(), STARTING_CASH)
        self.decision = self.execution.submit(self.idea, "MADE-UP SECTOR", START, fresh)

    @property
    def done(self) -> bool:
        trade = self.execution.trades.get(self.idea.idea_id)
        return trade is None or trade.closed or self.steps_taken >= len(self.prices)

    def step(self) -> None:
        if self.done:
            return
        seconds, price = self.prices[self.steps_taken]
        self.steps_taken += 1
        self.now = START + timedelta(seconds=seconds)
        self.price = Decimal(price)
        self.execution.on_price(SYMBOL, self.price, self.now)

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
        return {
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
