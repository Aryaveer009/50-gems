"""Takes an approved trade idea to "sold" with the practice broker.

Rules from docs/plan.md: a stop under every filled share, unfilled buys are
cancelled after 60 seconds, everything is sold by 15:00 India time.
One Execution covers one trading day and keeps nothing on disk yet.
"""

from dataclasses import dataclass, field
from datetime import datetime, timedelta
from decimal import Decimal

from gems.risk_engine import (INDIA, SELL_EVERYTHING_AT, AccountState, Decision, Position,
                              check)
from gems.risk_limits import RiskLimits
from gems.trade_idea import TradeIdea

CANCEL_UNFILLED_AFTER = timedelta(seconds=60)


@dataclass
class Trade:
    idea: TradeIdea
    sector: str
    sent_at: datetime
    stop_ids: list[str] = field(default_factory=list)
    sell_ids: list[str] = field(default_factory=list)
    stops_sent: int = 0
    sells_sent: int = 0
    exit_reason: str | None = None
    closed: bool = False

    @property
    def buy_id(self) -> str:
        return f"{self.idea.idea_id}:buy"


class Execution:
    def __init__(self, broker, limits: RiskLimits, starting_cash: Decimal):
        self.broker = broker
        self.limits = limits
        self.starting_cash = starting_cash
        self.day_start_equity = starting_cash
        self.peak_equity = starting_cash
        self.trades: dict[str, Trade] = {}
        self.orders = {}  # what the broker last told us, by order id
        self.sent: set[str] = set()
        self.last_price: dict[str, Decimal] = {}
        self.losses_in_a_row = 0
        self.statuses_known = True
        self.halted = False  # set by the 8% drop; nothing here releases it

    # ---- reading the broker ----

    def _refresh(self) -> bool:
        """Read every order back. Accepted is not filled."""
        try:
            self.broker.get("connection-check")  # also when we have no orders
            for order_id in list(self.sent):
                order = self.broker.get(order_id)
                if order is None:  # it never arrived
                    self.sent.discard(order_id)
                    self.orders.pop(order_id, None)
                else:
                    self.orders[order_id] = order
        except ConnectionError:
            self.statuses_known = False
            return False
        self.statuses_known = True
        return True

    def _send(self, order_id, symbol, side, quantity, kind, price=None):
        self.sent.add(order_id)  # remember it first, in case the reply is lost
        try:
            self.broker.place(order_id, symbol, side, quantity, kind, price)
        except ConnectionError:
            self.statuses_known = False

    def _open_quantity(self, ids) -> int:
        return sum(self.orders[i].remaining for i in ids if i in self.orders)

    def held(self, trade: Trade) -> int:
        buy = self.orders.get(trade.buy_id)
        sold = sum(self.orders[i].filled for i in trade.stop_ids + trade.sell_ids if i in self.orders)
        return (buy.filled if buy else 0) - sold

    def cash(self) -> Decimal:
        money = self.starting_cash
        for order in self.orders.values():
            money += order.value if order.side == "sell" else -order.value
        return money

    def equity(self) -> Decimal:
        return self.cash() + sum(
            self.held(t) * self.last_price[t.idea.symbol]
            for t in self.trades.values()
            if self.held(t)
        )

    def account_state(self, market_data_fresh: bool) -> AccountState:
        positions, set_aside = [], Decimal(0)
        for trade in self.trades.values():
            buy = self.orders.get(trade.buy_id)
            unfilled = buy.remaining * buy.price if buy else Decimal(0)
            set_aside += unfilled
            held = self.held(trade)
            value = unfilled + (held * self.last_price[trade.idea.symbol] if held else 0)
            if value:
                positions.append(Position(trade.idea.symbol, trade.sector, value))
        return AccountState(
            equity=self.equity(),
            cash=max(self.cash() - set_aside, Decimal(0)),
            day_start_equity=self.day_start_equity,
            peak_equity=self.peak_equity,
            positions=tuple(positions),
            buys_today=len(self.trades),
            losses_in_a_row=self.losses_in_a_row,
            seen_idea_ids=frozenset(self.trades),
            market_data_fresh=market_data_fresh,
            broker_connected=self.statuses_known,
            order_statuses_known=self.statuses_known,
            kill_switch_on=self.halted,
        )

    # ---- acting ----

    def submit(self, idea: TradeIdea, sector: str, now: datetime,
               market_data_fresh: bool) -> Decision:
        self.sync(now)
        decision = check(idea, sector, self.account_state(market_data_fresh), self.limits, now)
        if decision.stop_everything:
            self.halted = True
        if decision.approved:
            trade = Trade(idea, sector, now)
            self.trades[idea.idea_id] = trade
            self._send(trade.buy_id, idea.symbol, "buy", decision.quantity, "limit", idea.buy_price)
            self._refresh()
        return decision

    def on_price(self, symbol: str, price: Decimal, now: datetime) -> None:
        if not isinstance(price, Decimal) or not price.is_finite() or price <= 0:
            raise ValueError(f"not a usable price: {price!r}")
        self.sync(now)  # cancel what is too old before this price can fill it
        self.broker.on_price(symbol, price)  # the pretend market
        self.last_price[symbol] = price
        self.sync(now)

    def sync(self, now: datetime) -> None:
        """Read the broker, then make sure every open trade is safe."""
        if now.utcoffset() is None:
            raise ValueError("the time needs a time zone")
        if not self._refresh():
            return
        equity = self.equity()
        self.peak_equity = max(self.peak_equity, equity)
        drop = (self.peak_equity - equity) * 100 / self.peak_equity
        if drop >= self.limits.max_drop_from_peak_pct:
            self.halted = True
        for trade in self.trades.values():
            if not trade.closed:
                try:
                    self._manage(trade, now)
                except ConnectionError:
                    self.statuses_known = False
                    return
        self._refresh()

    def _exit_reason(self, trade: Trade, now: datetime) -> str | None:
        if self.halted:
            return "stop everything"
        if any(self.orders[i].filled for i in trade.stop_ids if i in self.orders):
            return "stop"
        if now.astimezone(INDIA).time() >= SELL_EVERYTHING_AT:
            return "15:00"
        if now >= trade.idea.expires_at:
            return "time limit"
        price = self.last_price.get(trade.idea.symbol)
        if self.held(trade) and price >= trade.idea.target_price:
            return "target"
        if self.held(trade) and price <= trade.idea.stop_price:
            return "stop"
        if any(i in self.orders and self.orders[i].status == "rejected" for i in trade.stop_ids):
            return "stop order refused"  # never keep a share without a stop
        return None

    def _manage(self, trade: Trade, now: datetime) -> None:
        buy = self.orders.get(trade.buy_id)
        if buy is None:  # the buy never reached the broker; do not send it again
            trade.closed = True
            return
        trade.exit_reason = trade.exit_reason or self._exit_reason(trade, now)
        symbol = trade.idea.symbol

        if buy.remaining and (trade.exit_reason or now - trade.sent_at >= CANCEL_UNFILLED_AFTER):
            self.broker.cancel(trade.buy_id)
            buy = self.orders[trade.buy_id] = self.broker.get(trade.buy_id)

        if self.held(trade) and not trade.exit_reason:
            uncovered = self.held(trade) - self._open_quantity(trade.stop_ids)
            if uncovered > 0:
                trade.stops_sent += 1
                order_id = f"{trade.idea.idea_id}:stop:{trade.stops_sent}"
                trade.stop_ids.append(order_id)
                self._send(order_id, symbol, "sell", uncovered, "stop", trade.idea.stop_price)

        if self.held(trade) and trade.exit_reason:
            # Cancel the stops and read them back before selling, so nothing sells twice.
            for order_id in trade.stop_ids:
                if order_id in self.orders and self.orders[order_id].remaining:
                    self.broker.cancel(order_id)
                    self.orders[order_id] = self.broker.get(order_id)
            unsold = self.held(trade) - self._open_quantity(trade.sell_ids)
            if unsold > 0:
                trade.sells_sent += 1
                order_id = f"{trade.idea.idea_id}:sell:{trade.sells_sent}"
                trade.sell_ids.append(order_id)
                self._send(order_id, symbol, "sell", unsold, "market")

        if not buy.remaining and not self.held(trade):
            self._close(trade)

    def _close(self, trade: Trade) -> None:
        trade.closed = True
        buy = self.orders[trade.buy_id]
        if not buy.filled:
            return
        sales = [self.orders[i] for i in trade.stop_ids + trade.sell_ids if i in self.orders]
        trade.exit_reason = trade.exit_reason or "stop"
        lost = sum(o.value for o in sales) < buy.value
        self.losses_in_a_row = self.losses_in_a_row + 1 if lost else 0
