"""Four simple agents each do one job and vote on every watched share. Practice only, not advice.

    .venv/bin/python tools/agent_panel.py                      (the last day collected, up to now)
    .venv/bin/python tools/agent_panel.py 2026-12-23 11:00     (what they would have said at 11:00)
    .venv/bin/python tools/agent_panel.py --prices             (also show buy, stop and target)
    .venv/bin/python tools/agent_panel.py score                (how often the 11:00 calls came true)

The agents are plain rules on the saved bars: no AI model, no cost, and nothing leaves this computer.
There is no news agent yet. Nothing here has been shown to predict anything, and no order is placed.
Upstox prices are for private use, so do not share what --prices shows.
"""

import sys
from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from datetime import date, datetime, time, timedelta
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
sys.path.insert(0, str(Path(__file__).resolve().parent))

from idea_scan import average_prices, signals, whole_from_open  # noqa: E402

from gems.bar_store import BarStore  # noqa: E402
from gems.bars import INDIA, Bar  # noqa: E402
from gems.kill_switch import data_folder  # noqa: E402
from gems.trade_idea import TradeIdea  # noqa: E402

HOUR = 12  # bars
NEEDED = HOUR + 1  # bars before anyone has a view, so nothing before 10:20
VOLUME_TIMES = 1.5
AGREE = 2  # net votes needed to call a share bullish or bearish
FRESH_SIGNAL = timedelta(minutes=15)
OLD_AFTER = timedelta(minutes=10)
SCORE_AT = time(11, 0)
LAST_BAR_ENDS = time(15, 5)  # the bar that starts at 15:00

Shares = Mapping[str, Sequence[Bar]]
Votes = dict[str, tuple[int, str]]  # share: +1 up, -1 down or 0 no view, and why


def chart_agent(shares: Shares) -> Votes:
    votes = {}
    for symbol, bars in shares.items():
        now, average, earlier = bars[-1].close, average_prices(bars)[-1], bars[-1 - HOUR].close
        if now > average and now > earlier:
            votes[symbol] = (1, "above the day's average price and higher than an hour ago")
        elif now < average and now < earlier:
            votes[symbol] = (-1, "below the day's average price and lower than an hour ago")
        else:
            votes[symbol] = (0, "no clear direction")
    return votes


def volume_agent(shares: Shares) -> Votes:
    votes = {}
    for symbol, bars in shares.items():
        up = sum(bar.volume for bar in bars[-HOUR:] if bar.close > bar.open)
        down = sum(bar.volume for bar in bars[-HOUR:] if bar.close < bar.open)
        if up and up >= VOLUME_TIMES * down:
            votes[symbol] = (1, "much more trading in rising bars than falling ones this hour")
        elif down and down >= VOLUME_TIMES * up:
            votes[symbol] = (-1, "much more trading in falling bars than rising ones this hour")
        else:
            votes[symbol] = (0, "buying and selling look alike")
    return votes


def strength_agent(shares: Shares) -> Votes:
    moves = {symbol: bars[-1].close / bars[0].open for symbol, bars in shares.items()}
    ranked = sorted(moves, key=lambda symbol: (moves[symbol], symbol), reverse=True)
    third = len(ranked) // 3
    votes = {symbol: (0, "in the middle of the group") for symbol in ranked}
    for symbol in ranked[:third]:
        votes[symbol] = (1, f"one of the {third} strongest since the open")
    for symbol in ranked[len(ranked) - third:]:
        votes[symbol] = (-1, f"one of the {third} weakest since the open")
    return votes


def market_agent(shares: Shares) -> Votes:
    """The same vote for every share: is the whole watched group rising or falling?"""
    up = sum(bars[-1].close > bars[0].open for bars in shares.values())
    vote = 1 if up * 10 >= 7 * len(shares) else -1 if up * 10 <= 3 * len(shares) else 0
    return {symbol: (vote, f"{up} of {len(shares)} shares are above their open") for symbol in shares}


AGENTS = {"chart": chart_agent, "volume": volume_agent, "strength": strength_agent, "market": market_agent}


@dataclass(frozen=True)
class Call:
    symbol: str
    total: int
    votes: dict[str, tuple[int, str]]  # agent: (vote, why)
    entry: TradeIdea | None  # the latest strategy idea, if one spoke just now

    @property
    def view(self) -> str:
        return "BULLISH" if self.total >= AGREE else "BEARISH" if self.total <= -AGREE else "NO VIEW"


def usable(day_bars: Shares, at: datetime) -> dict[str, list[Bar]]:
    """Only bars finished by `at`, and only shares with every one of them since 09:15."""
    result = {}
    for symbol, bars in day_bars.items():
        whole = whole_from_open([bar for bar in bars if bar.end <= at])
        if len(whole) >= NEEDED and at - whole[-1].end < timedelta(minutes=5):
            result[symbol] = whole
    return result


def panel(shares: Shares, at: datetime) -> list[Call]:
    """Every agent votes on its own; this code, not an agent, adds the votes up."""
    votes = {name: agent(shares) for name, agent in AGENTS.items()}
    calls = []
    for symbol, bars in shares.items():
        mine = {name: votes[name][symbol] for name in AGENTS}
        recent = [idea for idea in signals(bars, shares) if at - idea.created_at < FRESH_SIGNAL]
        entry = max(recent, key=lambda idea: idea.created_at, default=None)
        calls.append(Call(symbol, sum(vote for vote, _ in mine.values()), mine, entry))
    return sorted(calls, key=lambda call: (-call.total, call.symbol))


def score(store: BarStore) -> dict[str, int]:
    """For every whole day: the calls at 11:00 against where each share was at the end."""
    count = dict.fromkeys(("days", "shares", "higher", "lower",
                           "bullish", "bullish_right", "bearish", "bearish_right"), 0)
    for day in store.days():
        day_bars = {symbol: store.day(symbol, day) for symbol in store.symbols()}
        complete = {}
        for symbol, bars in day_bars.items():
            whole = whole_from_open(bars)
            if whole and whole[-1].end.astimezone(INDIA).time() >= LAST_BAR_ENDS:
                complete[symbol] = whole
        at = datetime.combine(day, SCORE_AT, INDIA)
        shares = usable(complete, at)
        if not shares:
            continue
        count["days"] += 1
        for call in panel(shares, at):
            then, end = shares[call.symbol][-1].close, complete[call.symbol][-1].close
            count["shares"] += 1
            count["higher"] += end > then
            count["lower"] += end < then
            if call.view == "BULLISH":
                count["bullish"] += 1
                count["bullish_right"] += end > then
            elif call.view == "BEARISH":
                count["bearish"] += 1
                count["bearish_right"] += end < then
    return count


def _print_score(count: Mapping[str, int]) -> None:
    print(f"Calls made at {SCORE_AT:%H:%M}, checked against the end of the day. Days used: {count['days']}")
    print(f"  bullish calls that ended higher: {count['bullish_right']} of {count['bullish']}")
    print(f"  bearish calls that ended lower:  {count['bearish_right']} of {count['bearish']}")
    print(f"  to compare, of ALL shares: {count['higher']} ended higher and "
          f"{count['lower']} lower, of {count['shares']}")
    print("A few days prove nothing. The calls matter only if they beat the comparison over many weeks.")


def _print_call(call: Call, show_prices: bool) -> None:
    print(f"\n{call.symbol}  {call.view}  ({call.total:+d} of {len(AGENTS)})")
    for name, (vote, why) in call.votes.items():
        print(f"    {name:<9}{'up  ' if vote > 0 else 'down' if vote < 0 else '-   '}  {why}")
    if call.view == "BEARISH":
        print("    when: leave it. This project only buys.")
    elif call.view == "BULLISH" and call.entry is None:
        print("    when: wait. No entry idea has spoken in the last 15 minutes.")
    elif call.view == "BULLISH":
        idea = call.entry
        print(f"    when: {idea.strategy} spoke at {idea.created_at.astimezone(INDIA):%H:%M} (practice)")
        if show_prices:
            print(f"    how:  buy {idea.buy_price}, stop {idea.stop_price}, target {idea.target_price}, "
                  f"out by {idea.expires_at.astimezone(INDIA):%H:%M}")


def main(arguments: Sequence[str], folder: Path | None = None,
         clock=lambda: datetime.now(INDIA)) -> int:
    words = [word for word in arguments if word != "--prices"]
    path = (folder or data_folder()) / "prices.db"
    if not path.exists():
        print("No prices have been collected yet.")
        return 1
    store = BarStore(path)
    if words == ["score"]:
        _print_score(score(store))
        return 0
    days = store.days()
    try:
        day = date.fromisoformat(words[0]) if words else max(days, default=None)
        asked = time.fromisoformat(words[1]) if len(words) > 1 else None
    except ValueError:
        print("Write it like 2026-12-23 11:00, or the word score.")
        return 2
    if day not in days or len(words) > 2:
        print("No bars are saved for that day.")
        return 1

    day_bars = {symbol: store.day(symbol, day) for symbol in store.symbols()}
    day_bars = {symbol: bars for symbol, bars in day_bars.items() if bars}
    ends = [whole[-1].end for whole in map(whole_from_open, day_bars.values()) if whole]
    if asked:
        at = datetime.combine(day, asked, INDIA)
    else:
        # Some shares also have a 15:05 bar. It is not needed, and must not leave the others out.
        at = min(max(ends, default=datetime.combine(day, time(9, 15), INDIA)),
                 datetime.combine(day, LAST_BAR_ENDS, INDIA))
    shares = usable(day_bars, at)

    print(f"{day}, bars up to {at.astimezone(INDIA):%H:%M}. PRACTICE ONLY, NOT ADVICE. "
          "No agent has been shown to be right.")
    left_out = sorted(set(day_bars) - set(shares))
    if left_out:
        print(f"Left out (a bar is missing, or it is too early): {', '.join(left_out)}")
    if not shares:
        print("No view: the agents need every bar from 09:15, and at least 13 of them.")
        return 0
    now = clock().astimezone(INDIA)
    if day == now.date() and now.time() < time(15, 10) and now - at > OLD_AFTER:
        print("THESE BARS ARE OLD. Do not act on them.")
    for call in panel(shares, at):
        _print_call(call, "--prices" in arguments)
    print("\nNews: no agent yet.")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
