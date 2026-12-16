# Research notes

Owner: Half B
Source files: web pages read 13 to 15 December 2026
Last checked: 2026-12-16

Not code. Looked up or told. Check again before relying on any of it.

**Brokers** [researched 2026-12-13]
- Fyers: its API terms forbid using data for paper trading or technical tools. https://fyers.in/terms-and-conditions-api
- Upstox: allows paper trading, backtesting and storing data for private use only. No sharing. https://upstox.com/developer/api-documentation/api-usage-policy/
- Upstox: a read-only "Analytics Token", valid one year, cannot place orders. https://upstox.com/developer/api-documentation/analytics-token/
- Account opening is free (a processing fee is possible). Annual maintenance charge was zero in the first year and then 300 rupees plus GST for a non-BSDA account. Check again.

**Angel One and MCP** [researched 2026-12-15]
- No official Angel One MCP found, only community ones. The one that was read needs client code, password and TOTP secret, and can place real orders. Not used.
- Angel One: orders through the API are accepted only from a registered static IP from 1 April 2026. https://smartapi.angelone.in/exchange-regulations Its data-use terms could not be read: UNKNOWN.
- Upstox has an official MCP that is read-only (holdings, orders, positions, funds, profile). https://upstox.com/developer/api-documentation/mcp-integration/

**Legal and market, not checked by a lawyer** [researched]
- Paper trading for private use was described as fine.
- SEBI lets individuals run their own algorithm through a broker. Orders need a registered IP. Family only, not other investors. Selling signals needs SEBI registration.
- A SEBI study found about 7 in 10 individual intraday traders lost money in FY23.
- Abroad: RBI's LRS lets residents buy shares overseas up to USD 250,000 a year; no margin or forex trading abroad.
- Our strategy is not proven better than other bots.

**Ideas, not decisions** [said]
- A platform with live charts like TradingView, India first.
- 50 agents: start with 5 to 8 roles, score each against real outcomes. At stage 4 in the plan.
- A second brain in Obsidian, shared by both halves.
