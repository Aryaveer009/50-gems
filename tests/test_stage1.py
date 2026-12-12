"""Stage 1 from end to end: the breakout strategy's idea is bought and then sold.

All prices are made up. So is the expected gain: the strategy gives none, and the
risk engine blocks an idea without one. Nothing here says the strategy makes money.
"""

import unittest
from dataclasses import replace
from datetime import timedelta
from decimal import Decimal

from gems.execution import Execution
from gems.practice_broker import PracticeBroker
from gems.risk_limits import load_limits
from gems.strategies.breakout import evaluate
from tests.test_breakout import day


def submit(idea):
    execution = Execution(PracticeBroker(), load_limits(), Decimal(100000))
    decision = execution.submit(idea, "MADE-UP SECTOR", idea.created_at, True)
    return execution, decision


class StageOne(unittest.TestCase):
    def test_idea_as_the_strategy_makes_it_is_blocked(self):
        execution, decision = submit(evaluate(day()))
        self.assertFalse(decision.approved)
        self.assertEqual(execution.trades, {})

    def test_with_a_made_up_gain_it_goes_from_idea_to_sold(self):
        idea = replace(evaluate(day()), expected_r_after_costs=Decimal("0.20"))
        execution, decision = submit(idea)
        self.assertTrue(decision.approved, decision.reasons)

        now = idea.created_at
        for price in (idea.buy_price, idea.target_price, idea.target_price):
            now += timedelta(seconds=10)
            execution.on_price(idea.symbol, price, now)

        trade = execution.trades[idea.idea_id]
        self.assertEqual((trade.closed, trade.exit_reason, execution.held(trade)), (True, "target", 0))


if __name__ == "__main__":
    unittest.main()
