"""Company figures and public notices reaching the agents. Every figure and notice here is made up."""

import json
import sys
import tempfile
import unittest
from datetime import date, datetime, timedelta
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "tools"))

import agent_team  # noqa: E402
import company_fetch  # noqa: E402
import gov_news  # noqa: E402

from gems.bars import INDIA  # noqa: E402

FETCHED = datetime(2027, 1, 4, 8, 45, tzinfo=INDIA)


def fetch(url):
    history = lambda new, old: [{"value": new, "period": "Mar 2026", "change": "+1.00%"},
                                {"value": old, "period": "Mar 2025", "change": "+1.00%"}]
    if "INE_BROKEN" in url:
        return "not json"
    if url.endswith("key-ratios"):
        data = [{"name": "P/E", "company_value": "10.00", "sector_value": "20.00"},
                {"name": "Quick Ratio", "company_value": "1.00", "sector_value": "1.00"}]
    elif url.endswith("income-statement"):
        data = {"income_statement": [{"category": "revenue", "history": history(200.0, 100.0)},
                                     {"category": "net_profit", "history": history(5.0, 10.0)}]}
    else:
        data = {"history": [{"total_asset": 200.0, "total_liability": 50.0, "period": "Mar 2026"}]}
    return json.dumps({"status": "success", "data": data})


class Company(unittest.TestCase):
    def setUp(self):
        temporary = tempfile.TemporaryDirectory()
        self.addCleanup(temporary.cleanup)
        self.folder = Path(temporary.name)
        (self.folder / "watch.txt").write_text("AAA=NSE_EQ|INE_A\nBBB=NSE_EQ|INE_BROKEN\n", encoding="utf-8")

    def test_saves_the_figures_and_one_failure_does_not_stop_the_rest(self):
        lines = company_fetch.update(self.folder, fetch, lambda: FETCHED)
        self.assertEqual(lines, ["  saved for 1 of 2 companies", "  could not be read: BBB"])
        facts = company_fetch.read(self.folder / "company.db", FETCHED)["AAA"]
        self.assertEqual((facts["profit_rose"], facts["revenue_rose"], facts["owes_percent"]), (False, True, 25))
        self.assertEqual(facts["ratios"], {"P/E": ["10.00", "20.00"]})

    def test_an_earlier_moment_does_not_see_figures_saved_later(self):
        company_fetch.update(self.folder, fetch, lambda: FETCHED)
        self.assertEqual(company_fetch.read(self.folder / "company.db", FETCHED - timedelta(seconds=1)), {})

    def test_looking_creates_nothing(self):
        self.assertEqual(company_fetch.read(self.folder / "company.db", FETCHED), {})
        self.assertFalse((self.folder / "company.db").exists())


class Agents(unittest.TestCase):
    def world(self, notices=(), company=None):
        return agent_team.World(date(2027, 1, 4), FETCHED + timedelta(hours=3), {}, {"AAA": []}, {}, [], False,
                                company or {}, list(notices))

    def test_agent_three_says_what_it_knows_and_does_not_vote(self):
        facts = {"period": "Mar 2026", "profit_change": "-50.00%", "owes_percent": 90, "ratios": {}}
        report = agent_team.events_agent(self.world(company={"AAA": facts}), {"AAA": "Financial Services"})["AAA"]
        self.assertEqual(report.vote, 0)
        self.assertEqual(report.notes[1:], ("year to Mar 2026: profit -50.00%",
                                            "owes 90% of what it owns (normal for a bank or lender)"))
        none = agent_team.events_agent(self.world())["AAA"]
        self.assertEqual(none.notes[1], "no company figures had been saved by this time")

    def test_only_recent_notices_about_the_industry_reach_a_share(self):
        notices = [("Government", "Higher duty on made-up vehicles", FETCHED),
                   ("Government", "Higher duty on made-up cigarettes", FETCHED),
                   ("Government", "Old tax on vehicles", FETCHED - timedelta(days=5)),
                   ("Government", "Vehicles tax announced later", FETCHED + timedelta(days=1))]
        found = agent_team.notices_for(self.world(notices), "Automobile")
        self.assertEqual(found, ["Government: Higher duty on made-up vehicles"])
        self.assertEqual(agent_team.notices_for(self.world(notices), None), [])

    def test_a_word_alone_is_not_enough(self):
        self.assertFalse(gov_news.may_touch("A minister opens a highway", "Construction"))
        self.assertTrue(gov_news.may_touch("New rules for highway construction", "Construction"))
        self.assertFalse(gov_news.may_touch("New GST on drugs", "IT"))


if __name__ == "__main__":
    unittest.main()
