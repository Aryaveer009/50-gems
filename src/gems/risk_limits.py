"""Reads config/risk.yaml. If anything looks wrong it raises, so nothing trades.

The file is a flat list of "name: value" lines, so no YAML library is needed.
"""

from dataclasses import dataclass, fields
from datetime import time
from decimal import Decimal, InvalidOperation
from pathlib import Path

DEFAULT_PATH = Path(__file__).resolve().parents[2] / "config" / "risk.yaml"


@dataclass(frozen=True)
class RiskLimits:
    risk_per_trade_pct: Decimal
    max_position_pct: Decimal
    max_invested_pct: Decimal
    max_open_positions: int
    max_sector_pct: Decimal
    daily_loss_stop_pct: Decimal
    max_losses_in_a_row: int
    max_buys_per_day: int
    max_drop_from_peak_pct: Decimal
    min_reward_to_risk: Decimal
    stop_required: bool
    borrowing_allowed: bool
    short_selling_allowed: bool
    live_trading_enabled: bool
    live_max_rupees_per_day: int
    live_hand_approved_buys_before_automatic: int
    min_expected_r_after_costs: Decimal
    oldest_idea_seconds: int
    oldest_price_seconds: int
    longest_idea_minutes: int
    sell_everything_at: time
    market_opens_at: time


# Settings the code can only handle one way. Anything else is refused.
_MUST_BE = {
    "stop_required": True,
    "borrowing_allowed": False,
    "short_selling_allowed": False,
    "live_trading_enabled": False,
}


def _value(name: str, kind: type, text: str):
    if kind is bool:
        if text not in ("true", "false"):
            raise ValueError(f"{name} must be true or false, not {text!r}")
        return text == "true"
    if kind is time:
        if len(text) != 5 or text[2] != ":":
            raise ValueError(f"{name} must be a time such as 15:00, not {text!r}")
        return time.fromisoformat(text)  # raises ValueError for 25:00 and the like
    try:
        number = Decimal(text)
    except InvalidOperation:
        raise ValueError(f"{name} must be a number, not {text!r}") from None
    if not number.is_finite() or number <= 0:
        raise ValueError(f"{name} must be a number above zero")
    if name.endswith("_pct") and number > 100:
        raise ValueError(f"{name} cannot be above 100")
    if kind is int:
        if number != number.to_integral_value():
            raise ValueError(f"{name} must be a whole number")
        return int(number)
    return number


def load_limits(path: Path = DEFAULT_PATH) -> RiskLimits:
    kinds = {f.name: f.type for f in fields(RiskLimits)}
    found = {}
    for line in Path(path).read_text(encoding="utf-8").splitlines():
        line = line.split("#", 1)[0].strip()
        if not line:
            continue
        name, colon, text = (part.strip() for part in line.partition(":"))
        if not colon or name not in kinds:
            raise ValueError(f"unknown line in risk limits: {line!r}")
        if name in found:
            raise ValueError(f"{name} is listed twice")
        found[name] = _value(name, kinds[name], text)

    missing = sorted(set(kinds) - set(found))
    if missing:
        raise ValueError(f"risk limits are missing: {', '.join(missing)}")
    for name, required in _MUST_BE.items():
        if found[name] is not required:
            raise ValueError(f"{name} must be {str(required).lower()}: nothing else is built")
    return RiskLimits(**found)
