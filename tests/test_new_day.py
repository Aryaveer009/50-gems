"""Moving from one trading day to the next. All prices are made up."""

import unittest
from datetime import timedelta

from gems.kill_switch import STOP_BUYING

from tests.test_execution import D
from tests.test_recovery import WithFiles
from tests.test_risk_engine import NOW, at, idea

NEXT_MORNING = at("2027-01-05T10:00:10+05:30")


def tomorrow(idea_id="MADE-UP-0002"):
    return idea(idea_id=idea_id, created_at="2027-01-05T10:00:00+05:30",
                expires_at="2027-01-05T11:30:00+05:30")


class NewDay(WithFiles):
    def lose_one(self):
        self.submit()
        self.price("100.00")
        self.price("98.50", 2)
        self.price("98.50", 3)

    def test_a_finished_day_is_cleared(self):
        self.lose_one()
        self.restart()
        self.assertTrue(self.submit(tomorrow(), now=NEXT_MORNING).approved)
        state = self.run_.account_state(True)
        self.assertEqual((state.buys_today, state.losses_in_a_row), (1, 0))
        self.assertEqual(state.day_start_equity, D("99751.00"))
        self.assertEqual(self.run_.cash(), D("99751.00"))
        self.assertIsNone(self.run_.switch.state())

    def test_the_high_point_is_carried_over(self):
        self.lose_one()
        self.run_.sync(NEXT_MORNING)
        self.assertEqual(self.run_.peak_equity, D("100000.00"))

    def test_counts_stay_during_the_same_day(self):
        self.lose_one()
        self.run_.sync(at("2027-01-04T23:59:00+05:30"))
        self.assertEqual(self.run_.account_state(True).losses_in_a_row, 1)

    def test_yesterdays_idea_id_is_never_used_again(self):
        self.lose_one()
        self.restart()
        self.run_.sync(NEXT_MORNING)
        self.restart()
        decision = self.submit(tomorrow("MADE-UP-0001"), now=NEXT_MORNING)
        self.assertIn("already handled", " ".join(decision.reasons))

    def test_shares_left_from_yesterday_are_sold_and_the_switch_goes_on(self):
        self.submit()
        self.price("100.00")
        self.restart()
        self.run_.sync(NEXT_MORNING)
        self.assertEqual(self.run_.switch.state(), STOP_BUYING)
        self.assertFalse(self.submit(tomorrow(), now=NEXT_MORNING).approved)
        self.broker.on_price("SAMPLE", D("100.00"))
        self.run_.sync(NEXT_MORNING + timedelta(seconds=1))
        self.run_.sync(NEXT_MORNING + timedelta(seconds=2))
        self.assertEqual(self.run_.trades, {})  # cleared once it was sold
        self.assertEqual(self.run_.cash(), D("100000.00"))
        self.assertEqual(self.run_.switch.state(), STOP_BUYING)  # the owner releases it

    def test_an_unfilled_buy_from_yesterday_is_cancelled_first(self):
        self.submit()
        self.restart()
        self.run_.sync(NEXT_MORNING)
        self.assertEqual(self.buys()[0].status, "cancelled")
        self.assertEqual(self.run_.switch.state(), STOP_BUYING)

    def test_no_new_day_while_the_broker_cannot_be_read(self):
        self.lose_one()
        self.broker.connected = False
        self.run_.sync(NEXT_MORNING)
        self.assertEqual(self.run_.account_state(True).losses_in_a_row, 1)

    def test_an_earlier_date_never_clears_the_counts(self):
        self.lose_one()
        self.run_.sync(at("2027-01-03T10:00:00+05:30"))  # the clock is wrong
        self.assertEqual(self.run_.account_state(True).losses_in_a_row, 1)

    def test_a_clock_that_goes_backwards_blocks(self):
        self.lose_one()
        self.run_.sync(NEXT_MORNING)
        self.submit(tomorrow(), now=NEXT_MORNING)
        decision = self.submit(now=NOW + timedelta(seconds=5))
        self.assertIn("another day", decision.reasons[0])
        self.assertEqual(len(self.run_.trades), 1)


if __name__ == "__main__":
    unittest.main()
