"""When the saved file cannot be written. All prices are made up."""

import sqlite3
import unittest
from datetime import timedelta

from gems.execution import Execution
from gems.kill_switch import SELL_EVERYTHING, STOP_BUYING, KillSwitch
from gems.store import Store
from tests.test_execution import D
from tests.test_new_day import NEXT_MORNING
from tests.test_recovery import WithFiles
from tests.test_risk_engine import LIMITS, NOW, at, idea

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

    # ---- found in the review of pull request 19 ----

    def unsaved_stop_then_restart(self):
        """The stop is sent while saving is broken, fills only 9 shares, and the program restarts
        from a file that has never heard of it."""
        self.submit()
        self.break_saving()
        self.price("100.00")  # the buy fills and the stop goes out, but none of it can be saved
        self.broker.max_fill_per_price = 9
        self.price("98.50", 2)  # the stop sells 9 of the 166 shares
        self.broker.max_fill_per_price = None
        self.mend_saving()
        self.restart()

    def rejected(self):
        return [o for o in self.broker.orders.values() if o.status == "rejected"]

    def test_a_restart_finds_the_orders_it_sent_but_never_saved(self):
        self.unsaved_stop_then_restart()
        self.run_.sync(NOW + timedelta(seconds=10))
        self.assertEqual(self.trade().stop_ids, ["MADE-UP-0001:stop:1"])
        self.assertEqual(self.trade().stops_sent, 1)  # the next stop will not reuse its id
        self.assertEqual(self.held(), 157)  # 166 bought, 9 already sold by that stop

    def test_a_restart_also_finds_a_sell_it_never_saved(self):
        self.submit()
        self.price("100.00")  # bought and protected, all saved
        self.break_saving()
        self.run_.switch.engage(sell_everything=True)
        self.price("100.50", 2)  # the stop is cancelled and the sell goes out, unsaved
        self.mend_saving()
        self.restart()
        self.run_.sync(NOW + timedelta(seconds=10))
        self.assertEqual(self.trade().sell_ids, ["MADE-UP-0001:sell:1"])
        self.assertEqual(self.trade().sells_sent, 1)  # the next sell will not reuse its id

    def test_a_restart_after_an_unsaved_stop_still_sells_everything_without_rejected_sells(self):
        self.unsaved_stop_then_restart()
        self.run_.switch.engage(sell_everything=True)
        for seconds in (10, 11, 12, 13):
            self.price("98.00", seconds)
        self.assertEqual(self.broker._shares("SAMPLE"), 0)
        self.assertEqual(self.rejected(), [])
        self.assertTrue(self.trade().closed)

    def test_a_rejected_sell_is_not_sent_again_and_again_with_new_ids(self):
        self.submit()
        self.price("100.00")
        real = self.broker.place

        def refuse_market_sells(order_id, symbol, side, quantity, kind, price=None):
            order = real(order_id, symbol, side, quantity, kind, price)
            if kind == "market":
                self.broker.orders[order_id].status = "rejected"
            return order

        self.broker.place = refuse_market_sells
        for minute in range(1, 13):
            self.run_.sync(at("2027-01-04T15:00:00+05:30") + timedelta(minutes=minute))
        sells = [o for o in self.broker.orders.values() if o.kind == "market"]
        self.assertLessEqual(len(sells), 3)
        self.assertFalse(self.trade().closed)  # nothing hides that shares are still held
        self.assertIsNotNone(self.run_.switch.state())  # the owner should look

    def blocked_switch(self):
        """A kill switch whose file can never be written."""
        blocker = self.folder / "not-a-folder"
        blocker.write_text("x")
        self.run_.switch = KillSwitch(blocker / "kill.txt")

    def test_stop_everything_still_works_when_the_switch_file_cannot_be_written(self):
        self.submit()
        self.price("100.00")
        self.blocked_switch()
        self.run_.peak_equity = D(200000)  # an 8% drop from the peak
        self.run_.sync(NOW + timedelta(seconds=5))  # must not crash
        self.assertEqual(self.run_.switch.state(), SELL_EVERYTHING)
        self.assertTrue(self.run_.halted)

    def test_the_idea_that_reaches_the_drop_limit_does_not_crash_a_full_disk(self):
        self.blocked_switch()
        self.run_.peak_equity = D(200000)
        self.assertFalse(self.submit().approved)
        self.assertEqual(self.run_.switch.state(), SELL_EVERYTHING)

    def test_an_unfinished_day_does_not_crash_a_full_disk(self):
        self.submit()
        self.price("100.00")  # still holding
        self.blocked_switch()
        self.run_.sync(NEXT_MORNING)  # must not crash
        self.assertEqual(self.run_.switch.state(), STOP_BUYING)

    def test_a_missing_record_still_blocks_buying_after_a_restart(self):
        def broken(record):
            raise OSError("disk full")

        self.run_.store.record_trade = broken
        self.submit()
        self.price("100.00")
        self.price("98.50", 2)  # sold, record fails
        self.restart()
        self.run_.store.record_trade = broken
        second = idea(idea_id="MADE-UP-0002", created_at="2027-01-04T10:01:00+05:30",
                      expires_at="2027-01-04T11:30:00+05:30")
        self.assertFalse(self.submit(second, NOW + timedelta(seconds=10)).approved)
        del self.run_.store.record_trade
        self.run_.switch.release("RELEASE")
        self.assertTrue(self.submit(second, NOW + timedelta(seconds=11)).approved)


if __name__ == "__main__":
    unittest.main()
