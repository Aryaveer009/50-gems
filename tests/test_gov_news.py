"""tools/gov_news.py, on made-up feeds only. Nothing here goes on the internet."""

import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "tools"))

import agent_team  # noqa: E402
import gov_news  # noqa: E402


def feed(*items):
    body = "".join(f"<item><title>{title}</title><link>{link}</link></item>" for title, link in items)
    return b"\xef\xbb\xbf" + f"<rss><channel>{body}</channel></rss>".encode()


class Parse(unittest.TestCase):
    def test_keeps_titles_with_web_links_only(self):
        rows = gov_news.parse(feed(("A  made-up\nnotice", "https://example.invalid/1"),
                                   ("No web link", "javascript:alert(1)"), ("", "https://example.invalid/2")))
        self.assertEqual(rows, [("https://example.invalid/1", "A made-up notice", "")])

    def test_refuses_a_feed_that_defines_its_own_words(self):
        with self.assertRaises(ValueError):
            gov_news.parse(b'<!DOCTYPE x [<!ENTITY a "aaaa">]><rss/>')


class Update(unittest.TestCase):
    def test_saves_once_marks_taxes_and_survives_a_broken_feed(self):
        def get(url):
            if "rbi" in url:
                raise OSError("made-up failure")
            if "sebi" in url:
                return b"not a feed"
            return feed(("New duty on made-up goods", "https://example.invalid/1"),
                        ("A minister visits a school", "https://example.invalid/2"))

        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "news.db"
            self.assertEqual(gov_news.read(path), [])
            self.assertFalse(path.exists())
            first, again = gov_news.update(path, get), gov_news.update(path, get)
            notices = gov_news.read(path)
            self.assertEqual(agent_team.read_news(path), [])  # no share news yet: no crash
        self.assertIn("2 notices, 2 new", first[0])
        self.assertIn("2 notices, 0 new", again[0])
        self.assertIn("could not be read (OSError)", first[1])
        self.assertIn("could not be read (ParseError)", first[2])
        self.assertEqual([n["read this"] for n in notices], ["tax or rates", ""])


if __name__ == "__main__":
    unittest.main()
