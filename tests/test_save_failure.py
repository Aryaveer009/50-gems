"""When the saved file cannot be written. All prices are made up."""

import sqlite3
import unittest
from datetime import timedelta

from gems.kill_switch import STOP_BUYING
from tests.test_execution import D
from tests.test_recovery import WithFiles
from tests.test_risk_engine import NOW, idea

LOCKED = sqlite3.OperationalError("database is locked")


class SaveFails(WithFiles):
    def break_saving(self, error=LOCKED, after=0):
        """Saving works `after` more times, then fails."""
        left = [after]

        def broken(state):
            if left[0] > 0:
                left[0] -= 1
                return real(state)
            raise error

        real = self.run_.store.save

        self.run_.store.save = broken

    def mend_saving(self):
        del self.run_.store.save  # back to the real method

    def break_the_switch_file(self):
        def broken(sell_everything=False):
            raise OSError("disk full")

        self.run_.switch.engage = broken

    def test_a_buy_is_not_sent_when_it_cannot_be_saved_first(self):
        for error in (LOCKED, OSError("disk full")):
            with self.subTest(type(error).__name__):
                self.setUp()
                self.start()
                self.break_saving(error)
                decision = self.submit()
                self.assertFalse(decision.approved)
                self.assertTrue(decision.reasons)
                self.assertEqual(self.broker.orders, {})  # nothing left the program
                self.assertEqual(self.run_.trades, {})
                self.assertIsNone(self.run_.day)
                self.assertEqual(self.run_.switch.state(), STOP_BUYING)

    def test_a_buy_that_fails_to_save_just_before_sending_is_not_sent_and_leaves_no_trace(self):
        self.break_saving(after=1)  # the look before it works, the save before sending does not
        decision = self.submit()
        self.assertFalse(decision.approved)
        self.assertEqual(self.broker.orders, {})
        self.assertEqual((self.run_.trades, self.run_.sent, self.run_.day), ({}, set(), None))
        self.assertEqual(self.run_.switch.state(), STOP_BUYING)

    def test_a_held_trade_is_still_protected_and_sold_when_saving_fails(self):
        self.submit()
        self.price("100.00")
        self.assertEqual(self.stopped_shares(), 166)
        self.break_saving()
        self.price("98.50", 2)  # must not crash, and the stop still sells
        self.assertSold("stop", "99751.00")

    def test_a_stop_is_still_sent_when_saving_fails_just_after_a_buy_fills(self):
        self.submit()
        self.break_saving()
        self.price("100.00")  # filled, and the stop goes out even though it cannot be saved
        self.assertEqual((self.held(), self.stopped_shares()), (166, 166))
        self.assertEqual(self.run_.switch.state(), STOP_BUYING)

    def test_nothing_new_is_bought_while_saving_fails_even_if_the_switch_file_cannot_be_written(self):
        self.break_saving()
        self.break_the_switch_file()
        self.assertFalse(self.submit().approved)  # does not crash
        self.assertEqual(self.broker.orders, {})
        self.mend_saving()
        self.assertTrue(self.submit().approved)  # a save works again, so buying works again

    def test_a_failed_save_at_the_end_of_a_look_does_not_crash_it(self):
        self.break_saving()
        self.run_.sync(NOW + timedelta(seconds=1))
        self.assertEqual(self.run_.switch.state(), STOP_BUYING)

    def test_a_missing_record_blocks_buying_even_if_the_switch_file_cannot_be_written(self):
        real = self.run_.store.record_trade

        def broken(record):
            raise OSError("disk full")

        self.run_.store.record_trade = broken
        self.break_the_switch_file()
        self.submit()
        self.price("100.00")
        self.price("98.50", 2)  # sold, record fails, nothing crashes
        self.assertFalse(self.trade().closed)
        second = idea(idea_id="MADE-UP-0002", created_at="2027-01-04T10:01:00+05:30",
                      expires_at="2027-01-04T11:30:00+05:30")
        self.assertFalse(self.submit(second).approved)
        self.run_.store.record_trade = real
        self.run_.sync(NOW + timedelta(seconds=5))
        self.assertTrue(self.trade().closed)
        self.assertTrue(self.submit(second, NOW + timedelta(seconds=5)).approved)


if __name__ == "__main__":
    unittest.main()
