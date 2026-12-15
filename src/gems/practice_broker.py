"""A pretend broker for practice. It never connects to anything.

An order it accepts is not filled until a price reaches it. It can also lose
messages on purpose, so the order handling can be tested against failures.
No charges or slippage are modelled.
"""

from dataclasses import dataclass, replace
from decimal import Decimal


@dataclass
class Order:
    client_id: str
    symbol: str
    side: str  # "buy" or "sell"
    quantity: int
    kind: str  # "limit", "stop" or "market"
    price: Decimal | None = None
    status: str = "open"  # open, filled, cancelled or rejected
    filled: int = 0
    value: Decimal = Decimal(0)  # rupees actually paid or received

    @property
    def remaining(self) -> int:
        return self.quantity - self.filled if self.status == "open" else 0


class PracticeBroker:
    def __init__(self, max_fill_per_price: int | None = None):
        self.orders: dict[str, Order] = {}
        self.max_fill_per_price = max_fill_per_price  # set to get part fills
        self.connected = True
        self.lose_requests = 0  # the order never arrives
        self.lose_replies = 0  # the order arrives, but we are not told

    def _need_connection(self):
        if not self.connected:
            raise ConnectionError("practice broker: not connected")

    def _shares(self, symbol: str) -> int:
        return sum(
            o.filled if o.side == "buy" else -o.filled
            for o in self.orders.values()
            if o.symbol == symbol
        )

    def place(self, client_id, symbol, side, quantity, kind, price=None) -> Order:
        self._need_connection()
        if client_id in self.orders:  # a repeat never makes a second order
            return replace(self.orders[client_id])
        if self.lose_requests:
            self.lose_requests -= 1
            raise ConnectionError("practice broker: request lost")
        order = Order(client_id, symbol, side, quantity, kind, price)
        if side == "sell":
            promised = sum(
                o.remaining for o in self.orders.values() if o.symbol == symbol and o.side == "sell"
            )
            if quantity > self._shares(symbol) - promised:
                order.status = "rejected"  # would be short selling
        self.orders[client_id] = order
        if self.lose_replies:
            self.lose_replies -= 1
            raise ConnectionError("practice broker: reply lost")
        return replace(order)

    def get(self, client_id) -> Order | None:
        self._need_connection()
        order = self.orders.get(client_id)
        return None if order is None else replace(order)

    def all_orders(self) -> list[Order]:
        """Every order the broker has, like an order book."""
        self._need_connection()
        return [replace(order) for order in self.orders.values()]

    def cancel(self, client_id) -> None:
        self._need_connection()
        order = self.orders.get(client_id)
        if order is not None and order.status == "open":
            order.status = "cancelled"

    def on_price(self, symbol: str, price: Decimal) -> None:
        """The market moves. Fill whatever this price reaches."""
        for order in self.orders.values():
            if order.symbol != symbol or order.status != "open":
                continue
            if order.kind == "limit" and price > order.price:
                continue  # limit orders here are buys only
            if order.kind == "stop":
                if price > order.price:
                    continue
                order.kind = "market"  # once triggered, it sells at any price
            quantity = order.remaining
            if self.max_fill_per_price:
                quantity = min(quantity, self.max_fill_per_price)
            order.filled += quantity
            order.value += quantity * price
            if order.filled == order.quantity:
                order.status = "filled"
