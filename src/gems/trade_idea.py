"""The trade idea: what Half A (the brain) hands to Half B (the hands).

See docs/trade-idea.md. Changing these fields needs both partners to agree.
It checks only that an idea makes sense. Money limits belong to the risk engine.
"""

from dataclasses import dataclass
from datetime import datetime
from decimal import Decimal

ANSWERS = ("for", "against", "abstain")


@dataclass(frozen=True)
class AgentAnswer:
    agent: str
    family: str
    answer: str
    note: str = ""

    def __post_init__(self):
        if not self.agent or not self.family:
            raise ValueError("an agent answer needs an agent and a family")
        if self.answer not in ANSWERS:
            raise ValueError(f"answer must be one of {ANSWERS}, not {self.answer!r}")


@dataclass(frozen=True)
class TradeIdea:
    idea_id: str
    symbol: str
    strategy: str
    buy_price: Decimal
    stop_price: Decimal
    target_price: Decimal
    created_at: datetime
    expires_at: datetime
    agent_answers: tuple[AgentAnswer, ...] = ()
    reasons: tuple[str, ...] = ()
    expected_r_after_costs: Decimal | None = None

    def __post_init__(self):
        if not self.idea_id or not self.symbol or not self.strategy:
            raise ValueError("idea_id, symbol and strategy are required")
        prices = (self.buy_price, self.stop_price, self.target_price)
        if not all(isinstance(p, Decimal) and p.is_finite() and p > 0 for p in prices):
            raise ValueError("prices must be Decimal numbers above zero")
        if not self.stop_price < self.buy_price < self.target_price:
            raise ValueError("need stop < buy < target (buying only)")
        if self.created_at.utcoffset() is None or self.expires_at.utcoffset() is None:
            raise ValueError("times must include a time zone")
        if self.expires_at <= self.created_at:
            raise ValueError("expires_at must be after created_at")

    def is_expired(self, now: datetime) -> bool:
        return now >= self.expires_at

    @classmethod
    def from_dict(cls, data: dict) -> "TradeIdea":
        """Build from JSON-style data. A missing field raises an error."""
        for name in ("buy_price", "stop_price", "target_price"):
            if not isinstance(data[name], str):
                raise ValueError(f"{name} must be written as text, such as \"100.00\"")
        expected = data["expected_r_after_costs"]
        return cls(
            idea_id=data["idea_id"],
            symbol=data["symbol"],
            strategy=data["strategy"],
            buy_price=Decimal(data["buy_price"]),
            stop_price=Decimal(data["stop_price"]),
            target_price=Decimal(data["target_price"]),
            created_at=datetime.fromisoformat(data["created_at"]),
            expires_at=datetime.fromisoformat(data["expires_at"]),
            agent_answers=tuple(AgentAnswer(**a) for a in data["agent_answers"]),
            reasons=tuple(data["reasons"]),
            expected_r_after_costs=None if expected is None else Decimal(expected),
        )
