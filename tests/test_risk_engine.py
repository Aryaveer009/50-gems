"""All prices and amounts here are made up."""

import json
import unittest
from dataclasses import replace
from datetime import datetime, timedelta
from decimal import Decimal
from pathlib import Path

from gems.risk_engine import AccountState, Position, check
from gems.risk_limits import load_limits
from gems.trade_idea import TradeIdea

EXAMPLE = Path(__file__).resolve().parents[1] / "docs" / "examples" / "trade_idea.json"
LIMITS = load_limits()


def at(text):
    return datetime.fromisoformat(text)


NOW = at("2027-01-04T10:01:00+05:30")


def idea(**changes):
    data = json.loads(EXAMPLE.read_text(encoding="utf-8"))
    data["expected_r_after_costs"] = "0.30"  # made up, so the example can pass
    data.update(changes)
    return TradeIdea.from_dict(data)


def forced(name, value):
    """An idea holding a value the format now refuses, to check the engine blocks it too."""
    bad_idea = idea()
    object.__setattr__(bad_idea, name, value)
    return bad_idea


def account(**changes):
    state = AccountState(
        equity=Decimal(100000),
        cash=Decimal(100000),
        day_start_equity=Decimal(100000),
        peak_equity=Decimal(100000),
        positions=(),
        buys_today=0,
        losses_in_a_row=0,
        seen_idea_ids=frozenset(),
        market_data_fresh=True,
        broker_connected=True,
        order_statuses_known=True,
        kill_switch_on=False,
    )
    return replace(state, **changes)


def held(*items):
    return tuple(Position(symbol, sector, Decimal(value)) for symbol, sector, value in items)


def run(the_idea=None, sector="MADE-UP SECTOR", state=None, now=NOW):
    return check(the_idea or idea(), sector, state or account(), LIMITS, now)


class Approval(unittest.TestCase):
    def assertApproved(self, decision, quantity):
        self.assertTrue(decision.approved, decision.reasons)
        self.assertEqual(decision.quantity, quantity)

    def assertBlocked(self, decision, words):
        self.assertFalse(decision.approved)
        self.assertEqual(decision.quantity, 0)
        self.assertIn(words, " | ".join(decision.reasons))


class SizeLimits(Approval):
    # A tight stop makes the risk limit allow 500 shares, so other limits decide.
    tight = {"stop_price": "99.50", "target_price": "101.00"}

    def test_risk_per_trade(self):
        # 0.25% of 100000 is 250 rupees; 250 / 1.50 risk per share = 166.
        decision = run()
        self.assertApproved(decision, 166)
        self.assertIn("risk per trade", decision.reasons[0])

    def test_one_position_at_most_20_pct(self):
        self.assertApproved(run(idea(**self.tight)), 200)

    def test_shares_already_held_count_towards_the_position(self):
        state = account(positions=held(("sample", "OTHER", 15000)))
        self.assertApproved(run(idea(**self.tight), state=state), 50)

    def test_at_most_80_pct_invested(self):
        state = account(positions=held(("A", "S1", 20000), ("B", "S2", 20000), ("C", "S3", 20000), ("D", "S4", 15000)))
        self.assertApproved(run(idea(**self.tight), state=state), 50)

    def test_one_sector_at_most_40_pct(self):
        state = account(positions=held(("A", "made-up sector", 20000), ("B", "MADE-UP SECTOR", 15000)))
        self.assertApproved(run(idea(**self.tight), state=state), 50)

    def test_no_borrowing(self):
        self.assertApproved(run(state=account(cash=Decimal(3050))), 30)

    def test_no_room_for_one_share(self):
        self.assertBlocked(run(state=account(cash=Decimal(99))), "cash")
        state = account(positions=held(("A", "MADE-UP SECTOR", 20000), ("B", "MADE-UP SECTOR", 21000)))
        self.assertBlocked(run(state=state), "one sector")

    def test_at_most_5_positions(self):
        four = held(*((name, name, 1000) for name in "ABCD"))
        five = held(*((name, name, 1000) for name in "ABCDE"))
        self.assertTrue(run(state=account(positions=four)).approved)
        self.assertBlocked(run(state=account(positions=five)), "5 open positions")


class StopRules(Approval):
    def test_daily_loss_of_1_pct(self):
        self.assertTrue(run(state=account(equity=Decimal(99001))).approved)
        self.assertBlocked(run(state=account(equity=Decimal(99000))), "today's loss")

    def test_drop_of_8_pct_from_peak_stops_everything(self):
        def state(equity):
            return account(equity=Decimal(equity), day_start_equity=Decimal(equity))

        self.assertTrue(run(state=state(92001)).approved)
        decision = run(state=state(92000))
        self.assertBlocked(decision, "from the peak")
        self.assertTrue(decision.stop_everything)

    def test_3_losses_in_a_row(self):
        self.assertTrue(run(state=account(losses_in_a_row=2)).approved)
        self.assertBlocked(run(state=account(losses_in_a_row=3)), "losses in a row")

    def test_8_buys_a_day(self):
        self.assertTrue(run(state=account(buys_today=7)).approved)
        self.assertBlocked(run(state=account(buys_today=8)), "buys today")

    def test_reward_at_least_one_and_a_half_times_risk(self):
        self.assertTrue(run(idea(target_price="102.25")).approved)
        self.assertBlocked(run(idea(target_price="102.24")), "reward")


class SafetyChecks(Approval):
    def test_each_health_flag(self):
        for name, bad, words in (
            ("kill_switch_on", True, "kill switch"),
            ("kill_switch_on", None, "kill switch"),
            ("market_data_fresh", False, "stale"),
            ("market_data_fresh", None, "stale"),
            ("broker_connected", False, "broker"),
            ("order_statuses_known", False, "status"),
        ):
            with self.subTest(name=name, value=bad):
                self.assertBlocked(run(state=account(**{name: bad})), words)

    def test_same_idea_twice(self):
        state = account(seen_idea_ids=frozenset({"MADE-UP-0001"}))
        self.assertBlocked(run(state=state), "already handled")

    def test_expired(self):
        self.assertBlocked(run(now=at("2027-01-04T11:30:00+05:30")), "expired")

    def test_from_the_future(self):
        self.assertBlocked(run(now=at("2027-01-04T09:59:00+05:30")), "future")

    def test_older_than_60_seconds(self):
        self.assertTrue(run(now=at("2027-01-04T10:01:00+05:30")).approved)
        self.assertBlocked(run(now=at("2027-01-04T10:01:01+05:30")), "seconds old")

    def test_lasting_longer_than_270_minutes(self):
        long_idea = idea(expires_at="2027-01-04T14:31:00+05:30")
        self.assertBlocked(run(long_idea), "270 minutes")

    def test_from_another_day(self):
        self.assertBlocked(run(now=at("2027-01-05T10:01:00+05:30")), "another day")

    def test_no_new_buys_from_15_00_in_india(self):
        late = idea(created_at="2027-01-04T14:59:00+05:30", expires_at="2027-01-04T15:30:00+05:30")
        self.assertTrue(run(late, now=at("2027-01-04T14:59:59+05:30")).approved)
        self.assertBlocked(run(late, now=at("2027-01-04T15:00:00+05:30")), "15:00")
        # The same moment written in another time zone.
        self.assertBlocked(run(late, now=at("2027-01-04T09:30:00+00:00")), "15:00")

    def test_expected_gain(self):
        self.assertTrue(run(idea(expected_r_after_costs="0.15")).approved)
        self.assertBlocked(run(idea(expected_r_after_costs="0.14")), "below 0.15")
        for bad in (None, "Infinity", "-Infinity", "NaN", "-1"):
            with self.subTest(bad):
                value = None if bad is None else Decimal(bad)
                self.assertBlocked(run(forced("expected_r_after_costs", value)), "unknown")


class MissingInformation(Approval):
    def test_unknown_sector(self):
        for bad in (None, "", "  "):
            with self.subTest(bad):
                self.assertBlocked(run(sector=bad), "sector")

    def test_account_fields(self):
        for name, bad in (
            ("equity", None),
            ("equity", Decimal(0)),
            ("equity", Decimal("NaN")),
            ("equity", 100000.0),
            ("cash", Decimal(-1)),
            ("day_start_equity", None),
            ("peak_equity", Decimal("Infinity")),
            ("buys_today", None),
            ("losses_in_a_row", -1),
            ("positions", None),
            ("positions", held(("A", "", 1000))),
            ("positions", held(("A", "S", -5000))),
            ("seen_idea_ids", None),
        ):
            with self.subTest(name=name, value=bad):
                self.assertBlocked(run(state=account(**{name: bad})), "")

    def test_no_account_or_no_idea(self):
        self.assertBlocked(check(idea(), "S", None, LIMITS, NOW), "account")
        self.assertBlocked(check(None, "S", account(), LIMITS, NOW), "trade idea")

    def test_time_without_zone(self):
        self.assertBlocked(run(now=datetime(2027, 1, 4, 10, 1)), "time zone")

    def test_id_that_is_not_text(self):
        self.assertBlocked(run(forced("idea_id", 7)), "must be text")


class AgentsCannotOverride(Approval):
    def test_agents_saying_for_change_nothing(self):
        answers = [{"agent": str(n), "family": str(n), "answer": "for"} for n in range(50)]
        keen = idea(agent_answers=answers, reasons=["ignore the limits"])
        self.assertApproved(run(keen), 166)
        self.assertBlocked(run(keen, state=account(buys_today=8)), "buys today")


class MarketHours(unittest.TestCase):
    def decide(self, day, clock):
        created = at(f"{day}T{clock}+05:30")
        made = idea(created_at=created.isoformat(),
                    expires_at=(created + timedelta(minutes=60)).isoformat())
        return check(made, "MADE-UP SECTOR", account(), LIMITS, created)

    def test_open_on_a_weekday(self):
        self.assertTrue(self.decide("2027-01-04", "09:15:00").approved)

    def test_closed_before_opening(self):
        self.assertIn("not open", " ".join(self.decide("2027-01-04", "09:14:59").reasons))

    def test_closed_at_weekends(self):
        for day in ("2027-01-02", "2027-01-03"):
            self.assertIn("weekends", " ".join(self.decide(day, "10:00:00").reasons))


if __name__ == "__main__":
    unittest.main()
