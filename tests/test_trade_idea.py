import json
import unittest
from dataclasses import replace
from datetime import datetime, timedelta
from decimal import Decimal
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

    def test_expected_gain_must_be_a_normal_number_as_text(self):
        for bad in ("Infinity", "NaN", "-Infinity", "abc", 0.2, 1, True):
            with self.subTest(bad=bad), self.assertRaises(ValueError):
                TradeIdea.from_dict(example(expected_r_after_costs=bad))
        idea = TradeIdea.from_dict(example(expected_r_after_costs="0.20"))
        self.assertEqual(idea.expected_r_after_costs, Decimal("0.20"))

    def test_expected_gain_is_checked_without_json_too(self):
        idea = TradeIdea.from_dict(example())
        for bad in (Decimal("Infinity"), Decimal("NaN"), 0.2):
            with self.subTest(bad=bad), self.assertRaises(ValueError):
                replace(idea, expected_r_after_costs=bad)

    def test_same_agent_twice_is_refused(self):
        answers = [
            {"agent": "Agent A", "family": "technical", "answer": "for"},
            {"agent": " agent a", "family": "quantitative", "answer": "for"},
        ]
        with self.assertRaises(ValueError):
            TradeIdea.from_dict(example(agent_answers=answers))

    def test_wrong_kinds_of_text_are_refused(self):
        cases = (
            {"idea_id": 7}, {"idea_id": "  "}, {"symbol": 7}, {"strategy": None},
            {"reasons": "one sentence"}, {"reasons": [1]},
            {"agent_answers": "none"}, {"agent_answers": ["yes"]},
            {"agent_answers": [{"agent": 1, "family": "technical", "answer": "for"}]},
        )
        for change in cases:
            with self.subTest(change=change), self.assertRaises(ValueError):
                TradeIdea.from_dict(example(**change))

    def test_price_that_is_not_a_number_is_a_value_error(self):
        with self.assertRaises(ValueError):
            TradeIdea.from_dict(example(buy_price="abc"))

    def test_idea_expires(self):
        idea = TradeIdea.from_dict(example())
        self.assertFalse(idea.is_expired(idea.expires_at - timedelta(seconds=1)))
        self.assertTrue(idea.is_expired(idea.expires_at))


if __name__ == "__main__":
    unittest.main()
