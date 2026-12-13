"""The risk engine: decides if a trade idea may be bought, and how many shares.

Practice trading only. It never places an order. When something is missing or
unsure, the answer is "no". Agent answers cannot change any limit here.
"""

from dataclasses import dataclass
from datetime import datetime, timedelta, timezone
from decimal import Decimal

from gems.risk_limits import RiskLimits
from gems.trade_idea import TradeIdea

INDIA = timezone(timedelta(hours=5, minutes=30))


@dataclass(frozen=True)
class Position:
    """A share we hold, or have an unfilled buy order for."""

    symbol: str
    sector: str
    value: Decimal  # rupees in it, including unfilled buy orders


@dataclass(frozen=True)
class AccountState:
    """What the account looks like right now. Every field must be filled in."""

    equity: Decimal  # total capital now, with open gains and losses
    cash: Decimal  # money free to spend, not already set aside for orders
    day_start_equity: Decimal
    peak_equity: Decimal
    positions: tuple[Position, ...]
    buys_today: int
    losses_in_a_row: int
    seen_idea_ids: frozenset[str]
    market_data_fresh: bool
    broker_connected: bool
    order_statuses_known: bool
    kill_switch_on: bool


@dataclass(frozen=True)
class Decision:
    approved: bool
    quantity: int
    reasons: tuple[str, ...]
    stop_everything: bool = False  # the drop from the peak has been reached


def _blocked(*reasons: str, stop_everything: bool = False) -> Decision:
    return Decision(False, 0, reasons, stop_everything)


def _is_money(value, may_be_zero: bool = False) -> bool:
    if not isinstance(value, Decimal) or not value.is_finite():
        return False
    return value >= 0 if may_be_zero else value > 0


def _is_count(value) -> bool:
    return type(value) is int and value >= 0


def _is_name(value) -> bool:
    return isinstance(value, str) and bool(value.strip())


def _missing(idea, sector, account, now) -> list[str]:
    """Everything that is absent or the wrong kind of thing."""
    if not isinstance(idea, TradeIdea):
        return ["there is no valid trade idea"]
    if not isinstance(account, AccountState):
        return ["the account state is missing"]
    problems = []
    if not isinstance(now, datetime) or now.utcoffset() is None:
        problems.append("the current time is missing or has no time zone")
    if not _is_name(idea.idea_id) or not _is_name(idea.symbol):
        problems.append("the idea's id and symbol must be text")
    if not _is_name(sector):
        problems.append("the share's sector is not known")
    for name in ("equity", "day_start_equity", "peak_equity"):
        if not _is_money(getattr(account, name)):
            problems.append(f"{name} is missing or not above zero")
    if not _is_money(account.cash, may_be_zero=True):
        problems.append("cash is missing or below zero")
    for name in ("buys_today", "losses_in_a_row"):
        if not _is_count(getattr(account, name)):
            problems.append(f"{name} is missing or not a whole number")
    if not isinstance(account.positions, tuple) or not all(
        isinstance(p, Position)
        and _is_name(p.symbol)
        and _is_name(p.sector)
        and _is_money(p.value)
        for p in account.positions
    ):
        problems.append("the list of open positions is missing or incomplete")
    if not isinstance(account.seen_idea_ids, (set, frozenset)):
        problems.append("the list of ideas already seen is missing")
    return problems


def check(
    idea: TradeIdea,
    sector: str,
    account: AccountState,
    limits: RiskLimits,
    now: datetime,
) -> Decision:
    """Approve or block one trade idea. `sector` comes from Half B's own list."""
    problems = _missing(idea, sector, account, now)
    if problems:
        return _blocked(*problems)

    reasons = []
    # "is not True" on purpose: None or "yes" must block.
    if account.kill_switch_on is not False:
        reasons.append("the kill switch is on, or its state is unknown")
    if account.market_data_fresh is not True:
        reasons.append("market data is stale or unknown")
    if account.broker_connected is not True:
        reasons.append("the broker connection is not certain")
    if account.order_statuses_known is not True:
        reasons.append("an order's status cannot be verified")

    if idea.idea_id in account.seen_idea_ids:
        reasons.append("this idea was already handled")
    if idea.created_at > now:
        reasons.append("the idea is dated in the future")
    if idea.is_expired(now):
        reasons.append("the idea has expired")
    if now - idea.created_at > timedelta(seconds=limits.oldest_idea_seconds):
        reasons.append(f"the idea is more than {limits.oldest_idea_seconds} seconds old")
    if idea.expires_at - idea.created_at > timedelta(minutes=limits.longest_idea_minutes):
        reasons.append(f"the idea lasts longer than {limits.longest_idea_minutes} minutes")
    india_now = now.astimezone(INDIA)
    if idea.created_at.astimezone(INDIA).date() != india_now.date():
        reasons.append("the idea is from another day")
    if india_now.weekday() >= 5:
        reasons.append("the market is closed at weekends")
    if india_now.time() < limits.market_opens_at:
        reasons.append(f"it is before {limits.market_opens_at:%H:%M} India time, the market is not open")
    if india_now.time() >= limits.sell_everything_at:
        reasons.append(f"it is {limits.sell_everything_at:%H:%M} India time or later")

    expected = idea.expected_r_after_costs
    if expected is None or not _is_money(expected, may_be_zero=True):
        reasons.append("the expected gain after costs is unknown or not a normal number")
    elif expected < limits.min_expected_r_after_costs:
        reasons.append(f"the expected gain after costs is below {limits.min_expected_r_after_costs}")

    risk_each = idea.buy_price - idea.stop_price
    if (idea.target_price - idea.buy_price) / risk_each < limits.min_reward_to_risk:
        reasons.append(f"the reward is less than {limits.min_reward_to_risk} times the risk")

    equity = account.equity
    stop_everything = False
    drop = (account.peak_equity - equity) * 100 / account.peak_equity
    if drop >= limits.max_drop_from_peak_pct:
        stop_everything = True
        reasons.append(f"down {limits.max_drop_from_peak_pct}% from the peak: stop everything")
    day_loss = (account.day_start_equity - equity) * 100 / account.day_start_equity
    if day_loss >= limits.daily_loss_stop_pct:
        reasons.append(f"today's loss has reached {limits.daily_loss_stop_pct}%")
    if account.losses_in_a_row >= limits.max_losses_in_a_row:
        reasons.append(f"{account.losses_in_a_row} losses in a row")
    if account.buys_today >= limits.max_buys_per_day:
        reasons.append(f"already {account.buys_today} buys today")

    symbol = idea.symbol.strip().upper()
    sector = sector.strip().upper()
    held = {p.symbol.strip().upper() for p in account.positions}
    if symbol not in held and len(held) >= limits.max_open_positions:
        reasons.append(f"already {len(held)} open positions")

    if reasons:
        return _blocked(*reasons, stop_everything=stop_everything)

    # How many shares fit under each money limit. The smallest one wins.
    def room(percent: Decimal, used: Decimal) -> Decimal:
        return equity * percent / 100 - used

    in_symbol = sum((p.value for p in account.positions if p.symbol.strip().upper() == symbol), Decimal(0))
    in_sector = sum((p.value for p in account.positions if p.sector.strip().upper() == sector), Decimal(0))
    invested = sum((p.value for p in account.positions), Decimal(0))
    fits = {
        "risk per trade": equity * limits.risk_per_trade_pct / 100 / risk_each,
        "size of one position": room(limits.max_position_pct, in_symbol) / idea.buy_price,
        "total invested": room(limits.max_invested_pct, invested) / idea.buy_price,
        "one sector": room(limits.max_sector_pct, in_sector) / idea.buy_price,
        "cash (no borrowing)": account.cash / idea.buy_price,
    }
    tightest = min(fits, key=fits.get)
    quantity = int(fits[tightest])  # int() rounds down for positive numbers
    if quantity < 1:
        return _blocked(f"not even one share fits under the limit on {tightest}")
    return Decision(True, quantity, (f"size set by the limit on {tightest}",))
