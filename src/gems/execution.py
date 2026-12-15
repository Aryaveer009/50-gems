"""Takes an approved trade idea to "sold" with the practice broker.

Rules from docs/plan.md: a stop under every filled share, unfilled buys are
cancelled after 60 seconds, everything is sold by 15:00 India time.
It starts a new day once the last one is finished. Give it a store to survive a restart, and
a kill switch that lives in a file.
"""

import re
import sqlite3
from dataclasses import asdict, dataclass, field
from datetime import datetime, timedelta
from decimal import Decimal

from gems.kill_switch import SELL_EVERYTHING, KillSwitch
from gems.practice_broker import Order
from gems.risk_engine import INDIA, AccountState, Decision, Position, check
from gems.risk_limits import RiskLimits
from gems.trade_idea import TradeIdea

CANCEL_UNFILLED_AFTER = timedelta(seconds=60)
MOST_REJECTED_SELLS = 3  # then stop trying: the owner must look
ORDER_ID = re.compile(r"^(?P<idea>.+):(?P<kind>stop|sell):(?P<number>\d+)$")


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


def _idea_to_dict(idea: TradeIdea) -> dict:
    """The same shape TradeIdea.from_dict reads."""
    expected = idea.expected_r_after_costs
    return {
        "idea_id": idea.idea_id,
        "symbol": idea.symbol,
        "strategy": idea.strategy,
        "buy_price": str(idea.buy_price),
        "stop_price": str(idea.stop_price),
        "target_price": str(idea.target_price),
        "created_at": idea.created_at.isoformat(),
        "expires_at": idea.expires_at.isoformat(),
        "agent_answers": [asdict(answer) for answer in idea.agent_answers],
        "reasons": list(idea.reasons),
        "expected_r_after_costs": None if expected is None else str(expected),
    }


class Execution:
    def __init__(self, broker, limits: RiskLimits, starting_cash: Decimal,
                 switch: KillSwitch | None = None, store=None):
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
        self.switch = switch or KillSwitch()
        self.store = store
        self.day: str | None = None  # the India date of the first buy
        self.confirmed: set[str] = set()  # orders the broker has shown us at least once
        self.missing: set[str] = set()  # confirmed orders it cannot show now
        self.priced: set[str] = set()  # shares that have had a price since this start
        self.past_ids: set[str] = set()  # ideas handled on earlier days
        self._unrecorded: set[str] = set()  # finished trades whose record could not be written
        saved = store.load() if store else None
        if saved:
            self._restore(saved)

    @property
    def halted(self) -> bool:
        return self.switch.state() == SELL_EVERYTHING

    # ---- remembering across restarts ----

    def _engage(self, sell_everything: bool = False) -> None:
        """Switch on the kill switch. If its file cannot be written the switch still counts as on
        in this program, and trading carries on safely instead of crashing."""
        try:
            self.switch.engage(sell_everything=sell_everything)
        except OSError:
            pass

    def _stop_buying(self) -> None:
        """Switch on "stop buying". A buy that cannot be saved is also held back in `_send`, and
        `_unrecorded` blocks new ideas."""
        self._engage()

    def _save(self) -> bool:
        """True when it is on disk. When it is not, buying stops and trading carries on safely."""
        if not self.store:
            return True
        try:
            self.store.save(self._state())
        except (sqlite3.Error, OSError):
            self._stop_buying()
            return False
        return True

    def _state(self) -> dict:
        return {
            "day": self.day,
            "past_ids": sorted(self.past_ids),
            "starting_cash": str(self.starting_cash),
            "day_start_equity": str(self.day_start_equity),
            "peak_equity": str(self.peak_equity),
            "losses_in_a_row": self.losses_in_a_row,
            "last_price": {symbol: str(price) for symbol, price in self.last_price.items()},
            "sent": sorted(self.sent),
            "confirmed": sorted(self.confirmed),
            "orders": [
                {**asdict(o), "price": None if o.price is None else str(o.price), "value": str(o.value)}
                for o in self.orders.values()
            ],
            "trades": [
                {**asdict(t), "idea": _idea_to_dict(t.idea), "sent_at": t.sent_at.isoformat()}
                for t in self.trades.values()
            ],
        }

    def _restore(self, saved: dict) -> None:
        self.day = saved["day"]
        self.past_ids = set(saved["past_ids"])
        self.starting_cash = Decimal(saved["starting_cash"])
        self.day_start_equity = Decimal(saved["day_start_equity"])
        self.peak_equity = Decimal(saved["peak_equity"])
        self.losses_in_a_row = saved["losses_in_a_row"]
        self.last_price = {s: Decimal(p) for s, p in saved["last_price"].items()}
        self.sent = set(saved["sent"])
        self.confirmed = set(saved["confirmed"])
        for o in saved["orders"]:
            price = None if o["price"] is None else Decimal(o["price"])
            self.orders[o["client_id"]] = Order(**{**o, "price": price, "value": Decimal(o["value"])})
        for saved_trade in saved["trades"]:
            trade = Trade(**{
                **saved_trade,
                "idea": TradeIdea.from_dict(saved_trade["idea"]),
                "sent_at": datetime.fromisoformat(saved_trade["sent_at"]),
            })
            self.trades[trade.idea.idea_id] = trade
        self.statuses_known = False  # until the broker has been read again

    # ---- reading the broker ----

    def _refresh(self) -> bool:
        """Read every order back. Accepted is not filled."""
        try:
            self.broker.get("connection-check")  # also when we have no orders
            missing = set()
            for order_id in list(self.sent):
                order = self.broker.get(order_id)
                if order is not None:
                    self.orders[order_id] = order
                    self.confirmed.add(order_id)
                elif order_id in self.confirmed:
                    missing.add(order_id)  # it did exist: unknown, so never send it again
                else:  # it never arrived
                    self.sent.discard(order_id)
                    self.orders.pop(order_id, None)
            self._adopt(self.broker.all_orders())
        except ConnectionError:
            self.statuses_known = False
            return False
        self.missing = missing
        self.statuses_known = not missing
        return True

    def _adopt(self, book) -> None:
        """Take over orders we sent but never managed to save. They are ours by their id. Without
        this, after a restart a share can be promised to a stop we do not know about, and every
        sell of it is refused."""
        for order in book:
            if order.client_id in self.sent:
                continue
            found = ORDER_ID.match(order.client_id)
            trade = self.trades.get(found["idea"]) if found else None
            if trade is None:
                continue
            number = int(found["number"])
            if found["kind"] == "stop":
                trade.stop_ids.append(order.client_id)
                trade.stops_sent = max(trade.stops_sent, number)
            else:
                trade.sell_ids.append(order.client_id)
                trade.sells_sent = max(trade.sells_sent, number)
            self.sent.add(order.client_id)
            self.confirmed.add(order.client_id)
            self.orders[order.client_id] = order

    def _send(self, order_id, symbol, side, quantity, kind, price=None) -> bool:
        """False when a buy was held back because it could not be saved first."""
        self.sent.add(order_id)  # remember it first, in case the reply is lost
        # On disk before it leaves, in case the program stops here. A buy that cannot be saved
        # is not sent. A sell or a stop still goes: shares left unprotected are the bigger risk,
        # and a repeat of the same id is never a second order.
        if not self._save() and side == "buy":
            self.sent.discard(order_id)
            return False
        try:
            self.broker.place(order_id, symbol, side, quantity, kind, price)
        except ConnectionError:
            self.statuses_known = False
        return True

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
        return self.cash() + sum(self.held(t) * self._worth(t) for t in self.trades.values())

    def _worth(self, trade: Trade) -> Decimal:
        """Last price seen. A buy can fill while we are off, before any price."""
        return self.last_price.get(trade.idea.symbol, trade.idea.buy_price)

    def account_state(self, market_data_fresh: bool) -> AccountState:
        positions, set_aside = [], Decimal(0)
        for trade in self.trades.values():
            buy = self.orders.get(trade.buy_id)
            unfilled = buy.remaining * buy.price if buy else Decimal(0)
            set_aside += unfilled
            held = self.held(trade)
            value = unfilled + held * self._worth(trade)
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
            seen_idea_ids=frozenset(self.trades) | self.past_ids,
            market_data_fresh=market_data_fresh,
            broker_connected=self.statuses_known,
            order_statuses_known=self.statuses_known,
            kill_switch_on=self.switch.state() is not None,
        )

    # ---- acting ----

    def submit(self, idea: TradeIdea, sector: str, now: datetime,
               market_data_fresh: bool) -> Decision:
        self.sync(now)
        today = now.astimezone(INDIA).date().isoformat()
        if self.day is not None and today != self.day:
            return Decision(False, 0, ("the record from another day is not finished",))
        decision = check(idea, sector, self.account_state(market_data_fresh), self.limits, now)
        if decision.stop_everything:
            self._engage(sell_everything=True)
        if decision.approved and self._unrecorded:
            return Decision(False, 0, ("a finished trade could not be written down, so nothing new is bought",))
        if decision.approved:
            earlier_day, self.day = self.day, today
            trade = Trade(idea, sector, now)
            self.trades[idea.idea_id] = trade
            if not self._send(trade.buy_id, idea.symbol, "buy", decision.quantity, "limit", idea.buy_price):
                del self.trades[idea.idea_id]
                self.day = earlier_day
                return Decision(False, 0, ("the order could not be saved first, so it was not sent",))
            self._refresh()
            self._save()
        return decision

    def on_price(self, symbol: str, price: Decimal, now: datetime) -> None:
        if not isinstance(price, Decimal) or not price.is_finite() or price <= 0:
            raise ValueError(f"not a usable price: {price!r}")
        self.sync(now)  # cancel what is too old before this price can fill it
        self.broker.on_price(symbol, price)  # the pretend market
        self.last_price[symbol] = price
        self.priced.add(symbol)
        self.sync(now)

    def sync(self, now: datetime) -> None:
        """Read the broker, then make sure every open trade is safe."""
        if now.utcoffset() is None:
            raise ValueError("the time needs a time zone")
        if not self._refresh():
            return
        self._start_new_day(now)
        equity = self.equity()
        self.peak_equity = max(self.peak_equity, equity)
        drop = (self.peak_equity - equity) * 100 / self.peak_equity
        if drop >= self.limits.max_drop_from_peak_pct:
            self._engage(sell_everything=True)
        for trade in self.trades.values():
            if not trade.closed:
                try:
                    self._manage(trade, now)
                except ConnectionError:
                    self.statuses_known = False
                    return
        self._refresh()
        self._save()

    def _start_new_day(self, now: datetime) -> None:
        """Clear the day's counts, but only when nothing is left open from before."""
        today = now.astimezone(INDIA).date().isoformat()
        if self.day is None or today <= self.day:
            return
        unfinished = any(not t.closed or self.held(t) for t in self.trades.values())
        if unfinished or any(order.remaining for order in self.orders.values()):
            self._engage()  # something went wrong: the owner should look
            return
        self.starting_cash = self.day_start_equity = self.cash()
        self.past_ids |= set(self.trades)
        for record in (self.trades, self.orders, self.sent, self.confirmed,
                       self.last_price, self.priced):
            record.clear()
        self.losses_in_a_row = 0
        self.day = None

    def _exit_reason(self, trade: Trade, now: datetime) -> str | None:
        if self.halted:
            return "stop everything"
        if any(self.orders[i].filled for i in trade.stop_ids if i in self.orders):
            return "stop"
        if now.astimezone(INDIA).time() >= self.limits.sell_everything_at:
            return f"{self.limits.sell_everything_at:%H:%M}"
        if now >= trade.idea.expires_at:
            return "time limit"
        # A price saved before a restart is old, so it never triggers a sale.
        symbol = trade.idea.symbol
        price = self.last_price[symbol] if symbol in self.priced else None
        if price is not None and self.held(trade) and price >= trade.idea.target_price:
            return "target"
        if price is not None and self.held(trade) and price <= trade.idea.stop_price:
            return "stop"
        if any(i in self.orders and self.orders[i].status == "rejected" for i in trade.stop_ids):
            return "stop order refused"  # never keep a share without a stop
        return None

    def _manage(self, trade: Trade, now: datetime) -> None:
        if self.missing & {trade.buy_id, *trade.stop_ids, *trade.sell_ids}:
            return  # one of its orders cannot be read: do nothing on a guess
        buy = self.orders.get(trade.buy_id)
        if buy is None:  # the buy never reached the broker; do not send it again
            trade.closed = True
            return
        trade.exit_reason = trade.exit_reason or self._exit_reason(trade, now)
        symbol = trade.idea.symbol

        too_late = now - trade.sent_at >= CANCEL_UNFILLED_AFTER
        if buy.remaining and (trade.exit_reason or too_late or self.switch.state() is not None):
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
            refused = sum(1 for i in trade.sell_ids if i in self.orders and self.orders[i].status == "rejected")
            if unsold > 0 and refused >= MOST_REJECTED_SELLS:
                self._stop_buying()  # the broker keeps refusing: do not flood it, the owner must look
            elif unsold > 0:
                trade.sells_sent += 1
                order_id = f"{trade.idea.idea_id}:sell:{trade.sells_sent}"
                trade.sell_ids.append(order_id)
                self._send(order_id, symbol, "sell", unsold, "market")

        if not buy.remaining and not self.held(trade):
            self._close(trade)

    def _close(self, trade: Trade) -> None:
        buy = self.orders[trade.buy_id]
        if not buy.filled:
            trade.closed = True
            return
        sales = [self.orders[i] for i in trade.stop_ids + trade.sell_ids if i in self.orders]
        reason = trade.exit_reason or "stop"
        sold = sum(o.value for o in sales)
        if self.store:
            try:  # written first, so a failed write leaves the trade open to try again
                self.store.record_trade({
                    "idea_id": trade.idea.idea_id,
                    "day": trade.sent_at.astimezone(INDIA).date().isoformat(),
                    "symbol": trade.idea.symbol,
                    "strategy": trade.idea.strategy,
                    "shares": buy.filled,
                    "bought": str(buy.value),
                    "sold": str(sold),
                    "exit_reason": reason,
                })
            except (sqlite3.Error, OSError):
                self._unrecorded.add(trade.idea.idea_id)
                self._stop_buying()  # the record is missing: the owner should look
                return
            self._unrecorded.discard(trade.idea.idea_id)
        trade.exit_reason = reason
        trade.closed = True
        self.losses_in_a_row = self.losses_in_a_row + 1 if sold < buy.value else 0
