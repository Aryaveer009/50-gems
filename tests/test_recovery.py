"""The program stops and starts again. The broker carried on without it."""

import tempfile
import unittest
from datetime import timedelta
from decimal import Decimal
from pathlib import Path

from gems.execution import Execution
from gems.kill_switch import KillSwitch
from gems.store import Store

from tests.test_execution import Base, D
from tests.test_risk_engine import LIMITS, NOW, at, idea


class Crash(Exception):
    """The program dies. Not a connection error, so nothing catches it."""


class Restart(Base):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.folder = Path(folder.name)
        super().setUp()

    def start(self, **broker_options):
        super().start(**broker_options)
        self.restart()

    def restart(self):
        self.run_ = Execution(self.broker, LIMITS, D(100000),
                              KillSwitch(self.folder / "kill.txt"),
                              Store(self.folder / "practice.db"))

    def crash_when_sending(self, kind, after_it_arrives):
        real = self.broker.place

        def place(order_id, symbol, side, quantity, order_kind, price=None):
            if order_kind != kind:
                return real(order_id, symbol, side, quantity, order_kind, price)
            if after_it_arrives:
                real(order_id, symbol, side, quantity, order_kind, price)
            self.broker.place = real
            raise Crash

        self.broker.place = place

    def test_held_shares_and_their_stop_are_remembered(self):
        self.submit()
        self.price("100.00")
        self.restart()
        self.run_.sync(NOW + timedelta(seconds=2))
        self.assertEqual((self.held(), self.stopped_shares()), (166, 166))
        self.assertEqual(self.run_.cash(), D("83400.00"))
        self.price("103.00", 3)
        self.price("103.00", 4)
        self.assertSold("target", "100498.00")

    def test_the_same_idea_is_still_refused(self):
        self.submit()
        self.restart()
        self.assertIn("already handled", " ".join(self.submit().reasons))
        self.assertEqual(len(self.buys()), 1)

    def test_an_unfilled_buy_is_still_cancelled_after_60_seconds(self):
        self.submit()
        self.restart()
        self.run_.sync(NOW + timedelta(seconds=60))
        self.assertEqual(self.buys()[0].status, "cancelled")

    def test_buy_that_fills_while_off_gets_a_stop(self):
        self.submit()
        self.broker.on_price("SAMPLE", D("100.00"))  # the program is not running
        self.restart()
        self.run_.sync(NOW + timedelta(seconds=30))
        self.assertEqual((self.held(), self.stopped_shares()), (166, 166))
        self.assertEqual(self.run_.equity(), D("100000.00"))

    def test_stop_that_fills_while_off_is_counted(self):
        self.submit()
        self.price("100.00")
        self.broker.on_price("SAMPLE", D("98.50"))
        self.restart()
        self.run_.sync(NOW + timedelta(seconds=30))
        self.assertSold("stop", "99751.00")
        self.assertEqual(self.run_.losses_in_a_row, 1)
        self.restart()
        self.run_.sync(NOW + timedelta(seconds=31))
        self.assertEqual(self.run_.losses_in_a_row, 1)  # not counted twice

    def test_crash_just_after_sending_the_buy(self):
        self.crash_when_sending("limit", after_it_arrives=True)
        with self.assertRaises(Crash):
            self.submit()
        self.restart()
        self.assertFalse(self.submit().approved)
        self.price("100.00")
        self.assertEqual(len(self.buys()), 1)
        self.assertEqual((self.held(), self.stopped_shares()), (166, 166))

    def test_crash_before_the_buy_leaves_does_not_send_it_later(self):
        self.crash_when_sending("limit", after_it_arrives=False)
        with self.assertRaises(Crash):
            self.submit()
        self.restart()
        self.price("100.00")
        self.assertEqual(self.buys(), [])
        self.assertFalse(self.submit().approved)

    def test_crash_around_sending_the_stop_leaves_exactly_one_stop(self):
        for arrived in (True, False):
            with self.subTest(arrived=arrived):
                for file in self.folder.iterdir():
                    file.unlink()
                self.start()
                self.submit()
                self.crash_when_sending("stop", after_it_arrives=arrived)
                with self.assertRaises(Crash):
                    self.price("100.00")
                self.restart()
                self.run_.sync(NOW + timedelta(seconds=2))
                self.assertEqual(self.stopped_shares(), 166)

    def test_an_order_the_broker_cannot_find_blocks_and_is_not_resent(self):
        self.submit()
        self.price("100.00")
        lost = self.broker.orders.pop("MADE-UP-0001:stop:1")
        self.restart()
        other = idea(idea_id="MADE-UP-0002", symbol="OTHER")
        decision = self.submit(other)
        self.assertIn("status cannot be verified", " ".join(decision.reasons))
        self.assertEqual([o.kind for o in self.broker.orders.values()], ["limit"])
        self.broker.orders[lost.client_id] = lost  # it turns up again
        self.assertTrue(self.submit(other).approved)

    def test_an_old_price_does_not_sell_after_a_restart(self):
        self.submit()
        self.price("100.00")
        self.run_.last_price["SAMPLE"] = D("103.00")
        self.run_._save()
        self.restart()
        self.run_.sync(NOW + timedelta(seconds=2))
        self.assertEqual((self.held(), self.stopped_shares()), (166, 166))

    def test_nothing_is_trusted_until_the_broker_is_read_again(self):
        self.submit()
        self.restart()
        self.assertFalse(self.run_.account_state(True).order_statuses_known)

    def test_the_high_point_is_remembered_after_a_fall(self):
        self.submit()
        self.price("100.00")
        self.price("101.00", 2)
        self.price("99.00", 3)
        self.restart()
        self.run_.sync(NOW + timedelta(seconds=4))
        self.assertEqual(self.run_.peak_equity, D("100166.00"))

    def test_nothing_is_sold_for_a_trade_with_an_order_that_cannot_be_found(self):
        self.submit()
        self.price("100.00")
        self.broker.orders.pop("MADE-UP-0001:stop:1")
        self.restart()
        self.price("103.00", 2)
        self.price("103.00", 3)
        self.assertEqual([o.kind for o in self.broker.orders.values()], ["limit"])

    def test_counts_and_peak_are_remembered(self):
        self.submit()
        self.price("100.00")
        self.price("103.00", 2)
        self.price("103.00", 3)
        self.restart()
        self.run_.sync(NOW + timedelta(seconds=4))
        self.assertEqual(self.run_.peak_equity, D("100498.00"))
        self.assertEqual(self.run_.account_state(True).buys_today, 1)

    def test_kill_switch_is_still_on_after_a_restart(self):
        self.run_.switch.engage()
        self.restart()
        self.assertFalse(self.submit().approved)

    def test_no_buying_on_a_record_from_another_day(self):
        self.submit()
        self.restart()
        tomorrow = idea(idea_id="MADE-UP-0002", created_at="2027-01-05T10:00:00+05:30",
                        expires_at="2027-01-05T11:30:00+05:30")
        decision = self.submit(tomorrow, now=at("2027-01-05T10:00:10+05:30"))
        self.assertFalse(decision.approved)
        self.assertIn("another day", decision.reasons[0])

    def test_a_damaged_record_stops_the_start(self):
        (self.folder / "practice.db").write_bytes(b"not a database at all, just text" * 10)
        with self.assertRaises(Exception):
            self.restart()

    def test_nothing_is_sent_if_it_cannot_be_saved(self):
        def full_disk(state):
            raise OSError("disk full")

        self.run_.store.save = full_disk
        with self.assertRaises(OSError):
            self.submit()
        self.assertEqual(self.broker.orders, {})


if __name__ == "__main__":
    unittest.main()
