"""tools/web_api.py over real HTTP on this computer, with made-up data only."""

import json
import sys
import tempfile
import threading
import unittest
from datetime import date, datetime
from http.client import HTTPConnection
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "tools"))

import web_api  # noqa: E402

from gems.bar_store import BarStore  # noqa: E402
from gems.bars import INDIA  # noqa: E402
from gems.store import Store  # noqa: E402

from tests.test_history_test import session  # noqa: E402

NOW = datetime(2027, 1, 5, 16, 0, tzinfo=INDIA)


class Service(unittest.TestCase):
    def setUp(self):
        temporary = tempfile.TemporaryDirectory()
        self.addCleanup(temporary.cleanup)
        self.folder = Path(temporary.name)
        (self.folder / "watch.txt").write_text("AAA=NSE_EQ|INE_A\n", encoding="utf-8")
        server = web_api.make_server(self.folder, port=0, clock=lambda: NOW)
        self.addCleanup(server.server_close)
        self.addCleanup(server.shutdown)
        threading.Thread(target=server.serve_forever, daemon=True).start()
        self.port = server.server_address[1]

    def save_days(self):
        store = BarStore(self.folder / "prices.db")
        for bar in session(date(2027, 1, 4), breakout=False) + session(date(2027, 1, 5)):
            store.save(bar)

    def ask(self, path, method="GET", origin=None, host=None):
        connection = HTTPConnection("127.0.0.1", self.port, timeout=10)
        headers = {"Host": host or f"127.0.0.1:{self.port}"}
        if origin:
            headers["Origin"] = origin
        connection.request(method, path, headers=headers)
        reply = connection.getresponse()
        data = reply.read()
        connection.close()
        is_json = (reply.getheader("Content-Type") or "").startswith("application/json")
        return reply.status, json.loads(data) if is_json else None, reply.getheader("Access-Control-Allow-Origin")

    def test_every_page_answers_with_nothing_saved(self):
        for path in ("overview", "days", "news", "practice", "algorithms", "stop"):
            self.assertEqual(self.ask(f"/api/{path}")[0], 200, path)
        self.assertEqual(self.ask("/")[0], 200)
        self.assertEqual(self.ask("/api/agents")[0], 404)
        self.assertEqual(sorted(p.name for p in self.folder.iterdir()), ["watch.txt"])  # reading creates nothing

    def test_the_pages_with_saved_days(self):
        self.save_days()
        _, overview, _ = self.ask("/api/overview")
        self.assertEqual((overview["day"], overview["cleanDays"], overview["marketOpen"]), ("2027-01-05", 2, False))
        _, table, _ = self.ask("/api/agents?day=2027-01-05&time=10:25")
        self.assertEqual([row["symbol"] for row in table["rows"]], ["AAA"])
        _, one, _ = self.ask("/api/agents/AAA?day=2027-01-05&time=11:00")
        self.assertEqual([(a["number"], a["name"]) for a in one["agents"]][:3],
                         [(1, "News"), (2, "Screening"), (3, "Company and events")])
        self.assertEqual(len(one["agents"]), 10)
        _, chart, _ = self.ask("/api/bars?day=2027-01-05&symbol=AAA")
        self.assertEqual(len(chart["bars"]), 70)
        self.assertEqual(chart["bars"][0]["time"], "2027-01-05T09:15:00+05:30")
        self.assertTrue(chart["signals"])
        _, compared, _ = self.ask("/api/algorithms")
        self.assertEqual(len(compared["rows"]), 9)
        self.assertEqual(compared["daysUsed"], 1)

    def test_bad_questions_are_refused(self):
        self.save_days()
        for path, code in (("/api/agents?day=nonsense", 400), ("/api/agents?time=99:99", 400),
                           ("/api/bars?symbol=../../etc", 404), ("/api/agents/NOPE", 404),
                           ("/api/nothing", 404), ("/../watch.txt", 404), ("/api/bars?day=2001-01-01&symbol=AAA", 404)):
            self.assertEqual(self.ask(path)[0], code, path)

    def test_only_a_page_on_this_computer_may_read(self):
        status, _, allowed = self.ask("/api/stop", origin="http://localhost:5173")
        self.assertEqual((status, allowed), (200, "http://localhost:5173"))
        for origin in ("https://example.invalid", "http://localhost.example.invalid", "null"):
            status, _, allowed = self.ask("/api/practice", origin=origin)
            self.assertEqual((status, allowed), (403, None), origin)
        self.assertEqual(self.ask("/api/practice", host="example.invalid")[0], 403)

    def test_the_stop_can_be_turned_on_but_not_off_and_not_from_elsewhere(self):
        switch = self.folder / "kill_switch.txt"
        self.assertEqual(self.ask("/api/stop", "POST", origin="https://example.invalid")[0], 403)
        self.assertFalse(switch.exists())
        status, body, _ = self.ask("/api/stop", "POST", origin="http://127.0.0.1:8080")
        self.assertEqual((status, body), (200, {"state": "sell everything"}))
        self.assertTrue(switch.exists())
        self.assertEqual(self.ask("/api/stop", "DELETE")[0], 501)
        self.assertTrue(switch.exists())

    def test_practice_trades_are_reported(self):
        Store(self.folder / "practice.db").record_trade(
            {"idea_id": "1", "day": "2027-01-05", "symbol": "AAA", "strategy": "breakout",
             "exit_reason": "stop", "r_after_costs": "-1.5"})
        _, body, _ = self.ask("/api/practice")
        self.assertEqual((body["tradesDone"], body["averageR"], body["trades"][0]["resultR"]), (1, -1.5, -1.5))


if __name__ == "__main__":
    unittest.main()
