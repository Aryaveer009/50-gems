"""The trade idea: what Half A (the brain) hands to Half B (the hands).

See docs/trade-idea.md. Changing these fields needs both partners to agree.
It checks only that an idea makes sense. Money limits belong to the risk engine.
"""

from dataclasses import dataclass
from datetime import datetime
from decimal import Decimal, InvalidOperation

ANSWERS = ("for", "against", "abstain")


def _is_text(value) -> bool:
    return isinstance(value, str) and bool(value.strip())


def _number(name: str, value) -> Decimal:
    """Read a number written as text, such as "100.00"."""
    if not isinstance(value, str):
        raise ValueError(f"{name} must be written as text, such as \"100.00\"")
    try:
        return Decimal(value)
    except InvalidOperation:
        raise ValueError(f"{name} is not a number: {value!r}") from None


@dataclass(frozen=True)
class AgentAnswer:
    agent: str
    family: str
    answer: str
    note: str = ""

    def __post_init__(self):
        if not _is_text(self.agent) or not _is_text(self.family):
            raise ValueError("an agent answer needs an agent and a family, as text")
        if not isinstance(self.note, str):
            raise ValueError("an agent's note must be text")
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
        if not all(map(_is_text, (self.idea_id, self.symbol, self.strategy))):
            raise ValueError("idea_id, symbol and strategy are required, as text")
        if not isinstance(self.reasons, tuple) or not all(map(_is_text, self.reasons)):
            raise ValueError("reasons must be a list of sentences")
        if not isinstance(self.agent_answers, tuple) or not all(
            isinstance(a, AgentAnswer) for a in self.agent_answers
        ):
            raise ValueError("agent_answers must be a list of agent answers")
        names = [a.agent.strip().casefold() for a in self.agent_answers]
        if len(names) != len(set(names)):
            raise ValueError("each agent may answer only once")
        expected = self.expected_r_after_costs
        if expected is not None and not (isinstance(expected, Decimal) and expected.is_finite()):
            raise ValueError("expected_r_after_costs must be a normal number or empty")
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
        """Build from JSON-style data. A missing field raises KeyError, a bad one ValueError."""
        expected = data["expected_r_after_costs"]
        answers, reasons = data["agent_answers"], data["reasons"]
        if not isinstance(answers, list) or not all(isinstance(a, dict) for a in answers):
            raise ValueError("agent_answers must be a list of agent answers")
        if not isinstance(reasons, list):
            raise ValueError("reasons must be a list of sentences")
        try:
            agent_answers = tuple(AgentAnswer(**a) for a in answers)
        except TypeError:
            raise ValueError("an agent answer has a missing or unknown field") from None
        return cls(
            idea_id=data["idea_id"],
            symbol=data["symbol"],
            strategy=data["strategy"],
            buy_price=_number("buy_price", data["buy_price"]),
            stop_price=_number("stop_price", data["stop_price"]),
            target_price=_number("target_price", data["target_price"]),
            created_at=datetime.fromisoformat(data["created_at"]),
            expires_at=datetime.fromisoformat(data["expires_at"]),
            agent_answers=agent_answers,
            reasons=tuple(reasons),
            expected_r_after_costs=(
                None if expected is None else _number("expected_r_after_costs", expected)
            ),
        )
