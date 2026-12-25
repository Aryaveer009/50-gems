"""tools/news_fetch.py, on made-up news only. Nothing is fetched."""

import io
import json
import sys
import tempfile
import unittest
from contextlib import redirect_stdout
from datetime import datetime
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "tools"))

import news_fetch  # noqa: E402

from gems.bars import INDIA  # noqa: E402

KEY = "NSE_EQ|INE002A01018"
NOW = datetime(2027, 1, 4, 8, 45, tzinfo=INDIA)


def item(link="https://example.com/1", heading="Made-up headline"):
    return {"heading": heading, "summary": "Made up.", "article_link": link,
            "published_time": int(NOW.timestamp() * 1000)}


def reply(items, pages=1):
    return json.dumps({"status": "success", "data": {KEY: items},
                       "metadata": {"page": {"total_pages": pages}}})


class NewsTest(unittest.TestCase):
    def setUp(self):
        temporary = tempfile.TemporaryDirectory()
        self.addCleanup(temporary.cleanup)
        self.folder = Path(temporary.name)
        (self.folder / "watch.txt").write_text(f"SAMPLE={KEY}\n", encoding="utf-8")

    def run_main(self, fetch, arguments=()):
        with redirect_stdout(io.StringIO()) as out:
            code = news_fetch.main(list(arguments), self.folder, fetch, lambda: NOW)
        return code, out.getvalue()

    def test_headlines_show_only_when_asked(self):
        code, out = self.run_main(lambda url: reply([item()]))
        self.assertEqual(code, 0)
        self.assertIn("1 articles, 1 new", out)
        self.assertNotIn("Made-up headline", out)
        self.assertIn("Made-up headline", self.run_main(lambda url: reply([item()]), ["--show"])[1])

    def test_the_same_article_is_saved_once(self):
        self.run_main(lambda url: reply([item()]))
        self.assertIn("0 new entries", self.run_main(lambda url: reply([item()]))[1])

    def test_every_page_is_asked_for(self):
        asked = []

        def fetch(url):
            asked.append(url)
            return reply([item(f"https://example.com/{len(asked)}")], pages=3)

        self.assertIn("3 articles", self.run_main(fetch)[1])
        self.assertTrue(all(url.startswith("https://api.upstox.com/v2/news?") for url in asked))

    def test_a_broken_entry_is_skipped(self):
        out = self.run_main(lambda url: reply([item(), {"heading": "no link"}]))[1]
        self.assertIn("1 entries were unreadable", out)

    def test_an_unexpected_reply_stops_politely(self):
        code, out = self.run_main(lambda url: "<html>")
        self.assertEqual(code, 1)
        self.assertIn("expected form", out)

    def test_a_headline_cannot_control_the_terminal(self):
        out = self.run_main(lambda url: reply([item(heading="bad\x1b[2Jnews")]), ["--show"])[1]
        self.assertNotIn("\x1b", out)


if __name__ == "__main__":
    unittest.main()
