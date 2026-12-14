"""A made-up trade from idea to sold, and what happens when things go wrong."""

import unittest
from datetime import timedelta
from decimal import Decimal

from gems.execution import Execution
from gems.practice_broker import PracticeBroker

from tests.test_risk_engine import LIMITS, NOW, at, idea

D = Decimal


class Base(unittest.TestCase):
    def setUp(self):
        self.start()

    def start(self, **broker_options):
        self.broker = PracticeBroker(**broker_options)
        self.run_ = Execution(self.broker, LIMITS, D(100000))

    def submit(self, the_idea=None, now=NOW, fresh=True):
        return self.run_.submit(the_idea or idea(), "MADE-UP SECTOR", now, fresh)

    def price(self, value, seconds=1, symbol="SAMPLE", now=None):
        self.run_.on_price(symbol, D(value), now or NOW + timedelta(seconds=seconds))

    def trade(self, idea_id="MADE-UP-0001"):
        return self.run_.trades[idea_id]

    def held(self):
        return self.run_.held(self.trade())

    def stopped_shares(self):
        return sum(o.remaining for o in self.broker.orders.values() if o.kind == "stop")

    def buys(self):
        return [o for o in self.broker.orders.values() if o.side == "buy"]

    def assertSold(self, reason, cash):
        self.assertEqual(self.held(), 0)
        self.assertTrue(self.trade().closed)
        self.assertEqual(self.trade().exit_reason, reason)
        self.assertEqual(sum(o.remaining for o in self.broker.orders.values()), 0)
        self.assertEqual(self.run_.cash(), D(cash))


class IdeaToSold(Base):
    def test_accepted_is_not_filled(self):
        self.assertTrue(self.submit().approved)
        self.assertEqual(self.buys()[0].status, "open")
        self.assertEqual(self.held(), 0)
        self.assertEqual(self.run_.cash(), D(100000))

    def test_sold_at_target(self):
        self.submit()
        self.price("100.00")
        self.assertEqual(self.held(), 166)
        self.assertEqual(self.stopped_shares(), 166)
        self.price("103.00", 2)  # target seen, market sell sent
        self.price("103.00", 3)
        self.assertSold("target", "100498.00")  # 166 x 3.00, before charges
        self.assertEqual(self.run_.losses_in_a_row, 0)

    def test_sold_at_stop(self):
        self.submit()
        self.price("100.00")
        self.price("98.50", 2)
        self.assertSold("stop", "99751.00")
        self.assertEqual(self.run_.losses_in_a_row, 1)

    def test_price_jumping_past_the_stop_sells_worse(self):
        self.submit()
        self.price("100.00")
        self.price("97.00", 2)
        self.assertSold("stop", "99502.00")

    def test_fill_already_below_the_stop_is_sold_at_once(self):
        self.submit()
        self.price("98.00")
        self.price("99.00", 2)
        self.assertEqual(self.trade().exit_reason, "stop")
        self.assertEqual(self.held(), 0)

    def test_unfilled_buy_is_cancelled_after_60_seconds(self):
        self.submit()
        self.price("101.00", 59)
        self.assertEqual(self.buys()[0].status, "open")
        self.price("100.00", 60)  # too late: cancelled before this price
        self.assertEqual(self.buys()[0].status, "cancelled")
        self.assertEqual(self.held(), 0)
        self.assertTrue(self.trade().closed)

    def test_sold_when_the_time_limit_ends(self):
        self.submit()
        self.price("100.00")
        end = at("2027-01-04T11:30:00+05:30")
        self.price("101.00", now=end)
        self.price("101.00", now=end + timedelta(seconds=1))
        self.assertSold("time limit", "100166.00")

    def test_everything_sold_at_15_00(self):
        late = idea(created_at="2027-01-04T14:30:00+05:30", expires_at="2027-01-04T16:00:00+05:30")
        start = at("2027-01-04T14:30:00+05:30")
        self.submit(late, now=start)
        self.price("100.00", now=start + timedelta(seconds=1))
        self.run_.sync(at("2027-01-04T15:00:00+05:30"))  # no price needed to act
        self.assertEqual(self.stopped_shares(), 0)
        self.price("100.00", now=at("2027-01-04T15:00:01+05:30"))
        self.assertSold("15:00", "100000.00")

    def test_every_part_fill_gets_a_stop(self):
        self.start(max_fill_per_price=100)
        self.submit()
        self.price("100.00")
        self.assertEqual((self.held(), self.stopped_shares()), (100, 100))
        self.price("100.00", 2)
        self.assertEqual((self.held(), self.stopped_shares()), (166, 166))
        self.price("98.00", 3)
        self.price("98.00", 4)
        self.assertSold("stop", "99668.00")


class ThingsGoingWrong(Base):
    def test_the_same_idea_twice_makes_one_order(self):
        self.submit()
        self.assertFalse(self.submit().approved)
        self.assertEqual(len(self.buys()), 1)

    def test_lost_reply_does_not_duplicate_the_buy(self):
        self.broker.lose_replies = 1
        self.submit()
        self.assertFalse(self.submit().approved)
        self.assertEqual(len(self.buys()), 1)
        self.price("100.00")
        self.assertEqual((self.held(), self.stopped_shares()), (166, 166))

    def test_lost_buy_is_not_sent_again(self):
        self.broker.lose_requests = 1
        self.submit()
        self.price("100.00")
        self.assertEqual(self.buys(), [])
        self.assertTrue(self.trade().closed)

    def test_lost_stop_is_sent_again(self):
        self.submit()
        self.broker.lose_requests = 1
        self.price("100.00")
        self.run_.sync(NOW + timedelta(seconds=2))
        self.assertEqual(self.stopped_shares(), 166)

    def test_lost_stop_reply_does_not_make_two_stops(self):
        self.submit()
        self.broker.lose_replies = 1
        self.price("100.00")
        self.run_.sync(NOW + timedelta(seconds=2))
        self.assertEqual(self.stopped_shares(), 166)

    def test_no_buying_while_disconnected(self):
        self.broker.connected = False
        self.assertFalse(self.submit().approved)
        self.assertEqual(self.broker.orders, {})
        self.broker.connected = True
        self.assertTrue(self.submit().approved)

    def test_stop_on_a_part_fill_cancels_the_rest_of_the_buy(self):
        self.start(max_fill_per_price=100)
        self.submit()
        self.price("100.00")
        stop = self.broker.orders["MADE-UP-0001:stop:1"]
        stop.filled, stop.value, stop.status = 100, D("9850.00"), "filled"
        self.run_.sync(NOW + timedelta(seconds=2))
        self.assertEqual(self.buys()[0].status, "cancelled")
        self.assertSold("stop", "99850.00")

    def test_rest_of_a_part_fill_is_cancelled_after_60_seconds(self):
        self.start(max_fill_per_price=100)
        self.submit()
        self.price("100.00")
        self.price("101.00", 60)
        self.assertEqual(self.buys()[0].status, "cancelled")
        self.assertEqual((self.held(), self.stopped_shares()), (100, 100))

    def test_nonsense_price_or_time_is_refused(self):
        for bad in ("0", "-1", "NaN"):
            with self.subTest(bad), self.assertRaises(ValueError):
                self.price(bad)
        with self.assertRaises(ValueError):
            self.run_.sync(NOW.replace(tzinfo=None))

    def test_stale_data_blocks(self):
        self.assertFalse(self.submit(fresh=False).approved)
        self.assertEqual(self.broker.orders, {})

    def test_stop_keeps_working_while_disconnected(self):
        self.submit()
        self.price("100.00")
        self.broker.connected = False
        self.price("98.50", 2)
        self.assertEqual(self.broker.orders["MADE-UP-0001:stop:1"].status, "filled")
        self.broker.connected = True
        self.run_.sync(NOW + timedelta(seconds=3))
        self.assertSold("stop", "99751.00")

    def test_broker_refuses_short_selling(self):
        order = self.broker.place("x", "SAMPLE", "sell", 1, "market")
        self.assertEqual(order.status, "rejected")

    def test_refused_stop_means_sell_at_once(self):
        real = self.broker.place

        def refuse_stops(order_id, symbol, side, quantity, kind, price=None):
            if kind == "stop":
                quantity += 1000  # more than held, so the broker rejects it
            return real(order_id, symbol, side, quantity, kind, price)

        self.broker.place = refuse_stops
        self.submit()
        self.price("100.00")
        self.price("100.00", 2)
        self.assertSold("stop order refused", "100000.00")

    def test_8_pct_drop_stops_everything(self):
        self.submit()
        self.price("100.00")
        self.price("50.00", 2)
        self.assertTrue(self.run_.halted)
        later = idea(idea_id="MADE-UP-0002", symbol="OTHER",
                     created_at="2027-01-04T10:01:00+05:30")
        decision = self.submit(later, now=NOW + timedelta(seconds=3))
        self.assertIn("kill switch", " ".join(decision.reasons))

    def test_8_pct_drop_also_sells_the_other_shares(self):
        self.submit()
        self.assertTrue(self.submit(idea(idea_id="MADE-UP-0002", symbol="OTHER")).approved)
        self.price("100.00")
        self.price("100.00", symbol="OTHER")
        self.price("50.00", 2)  # SAMPLE crashes; OTHER has not moved
        self.price("100.00", 3, symbol="OTHER")
        other = self.trade("MADE-UP-0002")
        self.assertEqual(other.exit_reason, "stop everything")
        self.assertEqual(self.run_.held(other), 0)

    def test_waiting_for_a_price_does_not_send_a_second_sell(self):
        self.submit()
        self.price("100.00")
        self.price("103.00", 2)
        self.run_.sync(NOW + timedelta(seconds=3))
        self.run_.sync(NOW + timedelta(seconds=4))
        sells = [o for o in self.broker.orders.values() if o.side == "sell" and o.kind == "market"]
        self.assertEqual(len(sells), 1)

    def test_money_for_an_unfilled_buy_is_set_aside(self):
        self.submit()
        self.assertEqual(self.run_.account_state(True).cash, D(83400))

    def test_broker_ignores_a_repeated_order(self):
        self.broker.place("x", "SAMPLE", "buy", 5, "limit", D(100))
        self.broker.on_price("SAMPLE", D(100))
        again = self.broker.place("x", "SAMPLE", "buy", 5, "limit", D(100))
        self.assertEqual((again.status, again.filled), ("filled", 5))

    def test_three_losses_stop_new_buying(self):
        for n in (1, 2, 3):
            the_idea = idea(idea_id=f"MADE-UP-{n}", symbol=f"S{n}")
            self.assertTrue(self.submit(the_idea).approved)
            self.price("100.00", symbol=f"S{n}")
            self.price("98.50", 2, symbol=f"S{n}")
        fourth = self.submit(idea(idea_id="MADE-UP-4", symbol="S4"))
        self.assertIn("losses in a row", " ".join(fourth.reasons))


if __name__ == "__main__":
    unittest.main()
