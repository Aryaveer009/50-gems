"""Requests to Upstox carry the program's name. Nothing goes online."""

import io
import unittest
from unittest import mock

from gems import upstox_connect
from gems.upstox_prices import PriceError

URL = "https://api.upstox.com/v2/market/holidays"


class Named(unittest.TestCase):
    def test_each_request_names_the_program_and_carries_the_key(self):
        with mock.patch.object(upstox_connect, "_NO_REDIRECTS") as opener:
            opener.open.return_value = io.BytesIO(b"{}")
            upstox_connect.named_fetch("made-up-key", base_url="https://api.upstox.com")(URL)
        request = opener.open.call_args.args[0]
        self.assertEqual(request.get_header("User-agent"), "50-gems")
        self.assertEqual(request.get_header("Authorization"), "Bearer made-up-key")

    def test_the_key_still_goes_nowhere_else(self):
        with mock.patch.object(upstox_connect, "_NO_REDIRECTS") as opener:
            with self.assertRaises(PriceError):
                upstox_connect.named_fetch("made-up-key", base_url="https://api.upstox.com")(
                    "https://example.com/x")
        opener.open.assert_not_called()


if __name__ == "__main__":
    unittest.main()
