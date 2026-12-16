"""Upstox's list of market holidays: where to ask, and how to read the answer."""

import json
from datetime import date

from gems.upstox_prices import PriceError

UPSTOX = "https://api.upstox.com"  # the only place the key is ever sent
HOLIDAYS_URL = UPSTOX + "/v2/market/holidays"


def parse_holidays(text: str) -> tuple[dict[date, str], dict[date, str]]:
    """Days NSE is closed, and days it keeps special hours, each with Upstox's description."""
    try:
        reply = json.loads(text)
        if reply["status"] != "success":
            raise PriceError("Upstox did not report success for the holiday list")
        closed, special = {}, {}
        for row in reply["data"]:
            day = date.fromisoformat(row["date"])
            if "NSE" in row["closed_exchanges"]:
                closed[day] = str(row["description"])
            elif row["holiday_type"] == "SPECIAL_TIMING":
                special[day] = str(row["description"])
    except (ValueError, KeyError, TypeError):
        raise PriceError("the holiday list was not in the expected shape") from None
    return closed, special
