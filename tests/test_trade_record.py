"""The lasting record of practice trades. All prices are made up."""

import contextlib
import io
import sqlite3
import unittest
from datetime import timedelta

from gems import trade_record
from gems.kill_switch import STOP_BUYING

from tests.test_execution import D
from tests.test_new_day import NEXT_MORNING, tomorrow
from tests.test_recovery import WithFiles
from tests.test_risk_engine import NOW


class Record(WithFiles):
    def lose_one(self):
        self.submit()
        self.price("100.00")
        self.price("98.50", 2)
        self.price("98.50", 3)

    def records(self):
        return self.run_.store.finished_trades()

    def text(self, path=None):
        out = io.StringIO()
        with contextlib.redirect_stdout(out):
            self.assertEqual(trade_record.main(path or self.folder / "practice.db"), 0)
        return out.getvalue()

    def test_a_finished_trade_is_written_down(self):
        self.lose_one()
        (record,) = self.records()
        self.assertEqual(
            {name: record[name] for name in ("idea_id", "day", "symbol", "shares", "exit_reason")},
            {"idea_id": "MADE-UP-0001", "day": "2027-01-04", "symbol": "SAMPLE",
             "shares": 166, "exit_reason": "stop"})
        self.assertEqual(D(record["sold"]) - D(record["bought"]), self.run_.cash() - D(100000))

    def test_an_unfinished_or_unfilled_trade_is_not_written(self):
        self.submit()
        self.assertEqual(self.records(), [])
        self.run_.sync(NOW + timedelta(seconds=60))
        self.assertTrue(self.run_.trades["MADE-UP-0001"].closed)
        self.assertEqual(self.records(), [])

    def fail_to_write(self, error):
        real = self.run_.store.record_trade

        def broken(record):
            self.run_.store.record_trade = real
            raise error

        self.run_.store.record_trade = broken

    def test_a_record_that_cannot_be_written_is_tried_again_not_lost(self):
        for error in (sqlite3.OperationalError("database is locked"), OSError("disk full")):
            with self.subTest(type(error).__name__):
                self.setUp()
                self.start()
                self.fail_to_write(error)
                self.submit()
                self.price("100.00")
                self.price("98.50", 2)  # the stop sells, and the record cannot be written
                trade = self.run_.trades["MADE-UP-0001"]
                self.assertFalse(trade.closed)  # not closed until it is written down
                self.assertEqual(self.run_.losses_in_a_row, 0)  # and not counted yet
                self.assertEqual(self.records(), [])
                self.assertEqual(self.run_.switch.state(), STOP_BUYING)  # the owner should look
                self.run_.sync(NOW + timedelta(seconds=10))  # the next look works
                self.assertTrue(trade.closed)
                self.assertEqual(len(self.records()), 1)
                self.assertEqual(self.run_.losses_in_a_row, 1)
                self.run_.sync(NOW + timedelta(seconds=11))
                self.assertEqual((len(self.records()), self.run_.losses_in_a_row), (1, 1))

    def test_restarting_does_not_count_it_twice(self):
        self.lose_one()
        self.restart()
        trade = self.run_.trades["MADE-UP-0001"]
        trade.closed = False  # as if it stopped just before saving that the trade had closed
        self.run_.sync(NOW + timedelta(seconds=4))
        self.assertEqual(len(self.records()), 1)

    def test_it_survives_the_next_day_and_adds_up(self):
        self.lose_one()
        self.run_.sync(NEXT_MORNING)
        self.assertEqual(self.run_.trades, {})
        self.submit(tomorrow(), now=NEXT_MORNING)
        self.run_.on_price("SAMPLE", D("100.00"), NEXT_MORNING + timedelta(seconds=1))
        self.run_.on_price("SAMPLE", D("103.00"), NEXT_MORNING + timedelta(seconds=2))
        self.run_.on_price("SAMPLE", D("103.00"), NEXT_MORNING + timedelta(seconds=3))
        records = self.records()
        self.assertEqual([r["day"] for r in records], ["2027-01-04", "2027-01-05"])
        total = sum(trade_record.profit(r) for r in records)
        self.assertEqual(total, self.run_.cash() - D(100000))  # the two records agree
        text = self.text()
        self.assertIn("2 trades on 2 days, 1 made money", text)
        self.assertIn(f"{total:+.2f} rupees BEFORE charges", text)

    def test_a_record_is_never_overwritten(self):
        self.lose_one()
        (first,) = self.records()
        self.run_.store.record_trade({**first, "sold": "999999"})
        self.assertEqual(self.records(), [first])

    def test_nothing_yet_creates_nothing(self):
        other = self.folder / "none.db"
        self.assertIn("No finished practice trades", self.text(other))
        self.assertFalse(other.exists())


if __name__ == "__main__":
    unittest.main()
