# Live price connection

Owner: Half B
Source files: src/gems/upstox_feed.py, src/gems/upstox_proto/, tests/test_upstox_feed.py (pull request 22, open)
Last checked: 2026-12-16

Collects live Upstox prices into 5-minute bars in `data/prices.db`. **Read-only. No order code.** [code]
- The token is read from `~/.gems/upstox_token` and sent only to api.upstox.com to get a one-time `wss://` address. The price stream carries no token. Other addresses are refused. [code]
- Lost connection or a minute of silence in market hours: the bar being built is thrown away, and it reconnects with growing waits (up to 60 s). A refused token stops it. [code]
- Uses Upstox's message format file (downloaded 16 Dec), turned into Python with `protoc` 37.0. [code]
- Run: `.venv/bin/python src/gems/upstox_feed.py "NAME=NSE_EQ|CODE" ...` (keep the quotes). Stop with Ctrl+C.
- **Never connected to Upstox.** Tested on made-up messages and a local server. [said]

- A bar is closed 15 s after it ends by this computer's clock, so late last prices are not lost. (Was 2 s; found by a dress rehearsal on 16 Dec. In pull request 24.) A dropped connection loses one bar, so that day is not clean. [code]

See [Price feed](Price%20feed.md), [Bar store](Bar%20store.md), [Bar checker](Bar%20checker.md).
