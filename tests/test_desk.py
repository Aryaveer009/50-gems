"""tools/desk.py and the desk page's addresses, on made-up data only."""

import json
import os
import sys
import tempfile
import threading
import unittest
from datetime import date, datetime, timedelta
from decimal import Decimal
from http.client import HTTPConnection
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "tools"))

import desk  # noqa: E402
import live_quotes  # noqa: E402
import news_fetch  # noqa: E402
import web_api  # noqa: E402

from gems.bar_store import BarStore  # noqa: E402
from gems.bars import BAR_LENGTH, INDIA, Bar  # noqa: E402

DAY = date(2027, 1, 4)  # a Monday
OPENING = datetime(2027, 1, 4, 9, 15, tzinfo=INDIA)


def rising(count):
    bars = []
    for i in range(count):
        low = Decimal(100) + i
        bars.append(Bar("SAMPLE", OPENING + i * BAR_LENGTH, low, low + 1, low, low + 1, volume=1000))
    return bars


class Folder(unittest.TestCase):
    """A made-up data folder. No tests of its own."""

    def setUp(self):
        temporary = tempfile.TemporaryDirectory()
        self.addCleanup(temporary.cleanup)
        self.folder = Path(temporary.name)
        (self.folder / "watch.txt").write_text("SAMPLE=NSE_EQ|X\n", encoding="utf-8")

    def save(self, count):
        store = BarStore(self.folder / "prices.db")
        for bar in rising(count):
            store.save(bar)

    def headline(self, text, seen=OPENING):
        row = ("https://example.com/" + text, "SAMPLE", text, "", seen.isoformat())
        news_fetch.save(self.folder / "news.db", [row], seen)

    def check(self, result, name):
        return next(c for c in result["checks"] if c["name"] == name)


class DeskData(Folder):
    def test_the_supervisor_sees_a_stopped_collector(self):
        self.save(3)
        result = desk.supervise(self.folder, OPENING.replace(hour=11))
        self.assertEqual(self.check(result, "Prices")["status"], "problem")
        self.assertEqual(self.check(result, "Agents")["status"], "problem")
        self.assertEqual(result["status"], "problem")

    def test_fresh_bars_are_ok_and_nothing_is_due_at_night(self):
        self.save(20)
        now = OPENING + 20 * BAR_LENGTH + timedelta(minutes=1)
        self.assertEqual(self.check(desk.supervise(self.folder, now), "Prices")["status"], "ok")
        night = desk.supervise(self.folder, OPENING.replace(hour=22))
        self.assertEqual(self.check(night, "Prices")["status"], "resting")

    def test_the_news_watcher_is_late_when_its_log_is_old(self):
        log = self.folder / "news-watch.log"
        log.write_text("ran\n", encoding="utf-8")
        old = (OPENING - timedelta(hours=2)).timestamp()
        os.utime(log, (old, old))
        self.assertEqual(self.check(desk.supervise(self.folder, OPENING), "News watcher")["status"], "problem")

    def test_the_feed_holds_news_and_the_chart(self):
        self.save(20)
        self.headline("Made-up record profit")
        said = desk.feed(self.folder, DAY)
        self.assertEqual({item["from"] for item in said} & {"News", "Chart"}, {"News", "Chart"})
        self.assertEqual([i["mood"] for i in said if i["from"] == "News"], [1])

    def test_news_impact_measures_the_next_hour(self):
        self.save(20)
        self.headline("Made-up record profit")
        impact = desk.news_impact(self.folder)
        self.assertEqual(impact["good"], {"count": 1, "averagePct": 12.0})
        self.assertIsNone(impact["bad"]["averagePct"])

    def test_an_empty_folder_is_shown_and_nothing_is_made(self):
        with tempfile.TemporaryDirectory() as empty:
            body = desk.snapshot(Path(empty), OPENING)
            self.assertEqual(body["watch"], [])
            self.assertEqual(os.listdir(empty), [])


class Live(Folder):
    REPLY = json.dumps({"status": "success", "data": {"NSE_EQ:SAMPLE": {
        "instrument_token": "NSE_EQ|X", "last_price": 110.0, "cp": 100.0}}})

    def test_it_asks_only_upstox_and_not_more_often_than_needed(self):
        asked = []
        quotes = live_quotes.LiveQuotes(self.folder, lambda url: asked.append(url) or self.REPLY)
        first = quotes(OPENING)
        quotes(OPENING + timedelta(seconds=1))
        self.assertEqual(len(asked), 1)
        self.assertTrue(asked[0].startswith("https://api.upstox.com/"))
        self.assertEqual(first["quotes"], {"SAMPLE": {"last": 110.0, "prevClose": 100.0}})
        self.assertTrue(first["marketOpen"])
        quotes(OPENING + timedelta(seconds=4))
        self.assertEqual(len(asked), 2)

    def test_a_bad_reply_keeps_the_last_prices_and_says_so(self):
        replies = [self.REPLY, "not json"]
        quotes = live_quotes.LiveQuotes(self.folder, lambda url: replies.pop(0))
        quotes(OPENING)
        later = quotes(OPENING + timedelta(seconds=10))
        self.assertIn("SAMPLE", later["quotes"])
        self.assertIn("not in the expected form", later["error"])

    def test_the_exchange_is_closed_at_night_and_at_weekends(self):
        self.assertFalse(live_quotes.exchange_open(OPENING.replace(hour=20)))
        self.assertFalse(live_quotes.exchange_open(OPENING + timedelta(days=5)))


class DeskPage(Folder):
    def setUp(self):
        super().setUp()
        self.save(20)
        server = web_api.make_server(self.folder, port=0, clock=lambda: OPENING.replace(hour=16))
        self.addCleanup(server.server_close)
        self.addCleanup(server.shutdown)
        threading.Thread(target=server.serve_forever, daemon=True).start()
        self.port = server.server_address[1]

    def ask(self, path, host=None):
        connection = HTTPConnection("127.0.0.1", self.port, timeout=20)
        connection.request("GET", path, headers={"Host": host or f"127.0.0.1:{self.port}"})
        reply = connection.getresponse()
        data = reply.read()
        connection.close()
        return reply.status, data

    def test_the_page_and_its_files_are_served(self):
        for path in ("/desk", "/desk.js", "/desk_chart.js", "/chart.js"):
            self.assertEqual(self.ask(path)[0], 200, path)
        status, data = self.ask("/api/desk")
        self.assertEqual(status, 200)
        self.assertEqual(len(json.loads(data)["agents"]), 11)

    def test_another_host_and_other_files_are_refused(self):
        self.assertEqual(self.ask("/desk", host="example.com")[0], 403)
        self.assertEqual(self.ask("/../config/risk.yaml")[0], 404)
        self.assertEqual(self.ask("/desk.py")[0], 404)

    def test_history_gives_every_saved_bar(self):
        status, data = self.ask("/api/history?symbol=SAMPLE")
        self.assertEqual((status, len(json.loads(data)["bars"])), (200, 20))
        self.assertEqual(self.ask("/api/history?symbol=NOPE")[0], 404)

    def test_each_agent_has_its_own_page(self):
        for number in range(1, 12):
            status, data = self.ask(f"/api/agent?number={number}")
            self.assertEqual(status, 200, number)
            page = json.loads(data)
            self.assertTrue(page["agent"].startswith(f"{number} "), page["agent"])
            self.assertTrue(all(len(row) == len(page["columns"]) for row in page["rows"]))
        for wrong in ("0", "12", "x", ""):
            self.assertEqual(self.ask(f"/api/agent?number={wrong}")[0], 404, wrong)

    def test_without_a_price_source_live_prices_are_off(self):
        status, data = self.ask("/api/live")
        self.assertEqual((status, json.loads(data)["quotes"]), (200, {}))

    def test_the_page_never_puts_outside_text_in_as_html(self):
        script = self.ask("/desk.js")[1].decode()
        self.assertNotIn("innerHTML", script)
        self.assertNotIn("innerHTML", self.ask("/desk_chart.js")[1].decode())


if __name__ == "__main__":
    unittest.main()
