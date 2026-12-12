import json
import unittest
from datetime import datetime, timedelta
from pathlib import Path

from gems.trade_idea import TradeIdea

EXAMPLE = Path(__file__).resolve().parents[1] / "docs" / "examples" / "trade_idea.json"


def example(**changes):
    data = json.loads(EXAMPLE.read_text())
    data.update(changes)
    return data


class TradeIdeaTest(unittest.TestCase):
    def test_made_up_example_loads(self):
        idea = TradeIdea.from_dict(example())
        self.assertEqual(idea.symbol, "SAMPLE")
        self.assertIsNone(idea.expected_r_after_costs)

    def test_stop_above_buy_is_refused(self):
        with self.assertRaises(ValueError):
            TradeIdea.from_dict(example(stop_price="101.00"))

    def test_target_below_buy_is_refused(self):
        with self.assertRaises(ValueError):
            TradeIdea.from_dict(example(target_price="99.00"))

    def test_price_as_a_float_is_refused(self):
        with self.assertRaises(ValueError):
            TradeIdea.from_dict(example(buy_price=100.0))

    def test_time_without_zone_is_refused(self):
        with self.assertRaises(ValueError):
            TradeIdea.from_dict(example(created_at="2027-01-04T10:00:00"))

    def test_missing_field_is_refused(self):
        data = example()
        del data["stop_price"]
        with self.assertRaises(KeyError):
            TradeIdea.from_dict(data)

    def test_unknown_agent_answer_is_refused(self):
        answers = [{"agent": "a", "family": "technical", "answer": "maybe"}]
        with self.assertRaises(ValueError):
            TradeIdea.from_dict(example(agent_answers=answers))

    def test_idea_expires(self):
        idea = TradeIdea.from_dict(example())
        self.assertFalse(idea.is_expired(idea.expires_at - timedelta(seconds=1)))
        self.assertTrue(idea.is_expired(idea.expires_at))


if __name__ == "__main__":
    unittest.main()
