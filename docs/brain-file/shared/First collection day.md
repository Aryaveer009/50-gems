# First collection day

Owner: Half B
Source files: src/gems/check_setup.py, collect_day.py, upstox_feed.py
Last checked: 2026-12-16

Each of us does this on our own computer, with our own Upstox account and key. Written for a Mac.
It works once pull requests 22, 23, 24 and 28 are merged and pulled.

## Once
In the project folder:

```bash
python3.11 -m venv .venv && .venv/bin/python -m pip install -r requirements.txt
```

```bash
mkdir -p ~/.gems && chmod 700 ~/.gems
```

List the shares in `data/watch.txt`, one `NAME=NSE_EQ|CODE` per line. The codes come from Upstox's instrument list.

## The evening before (market can be closed)
1. **Upstox:** Developer Apps → Analytics tab → Generate Token.
2. **Save the key.** In Terminal, run this **before** copying the key, then paste at the prompt and press Return. Nothing shows when you paste.

   ```bash
   read -rs "T?Paste the key, then press Return: " && (umask 077; printf '%s' "$T" > ~/.gems/upstox_token); unset T
   ```
3. **Check everything:**

   ```bash
   .venv/bin/python src/gems/check_setup.py
   ```
   You want the last line to say `Ready for a collection day.`

## The morning (before 9:10, a market day)
Plug in the Mac, keep the lid open, then:

```bash
.venv/bin/python src/gems/collect_day.py
```

Leave that window alone. It stops by itself at 15:10.

## What good looks like
- `Waiting until 09:10 India time.` then `connected`
- From about 9:20, a `saved RELIANCE 09:15 close ...` line for each share every 5 minutes
- At the end: `70 of 70 bars match` for each share, and `Clean days: 1 of the 10 needed.`
- To watch it on the chart, open the screen and press **Market**.

## If you see this
| Message | What it means | What to do |
|---|---|---|
| `No token found` | The key file is missing | Save the key (step 2) |
| `The token file ... is empty` | Nothing was pasted | Save the key again |
| `Other users can read ...` | The key file is not private | Run the `chmod 600` line it shows |
| `Upstox refused the token` | Wrong or expired key, or account not ready | Generate a new one and save it |
| `WARN no price came for: ...` | A share code may be wrong | Check `data/watch.txt` |
| `FAIL no message from the price stream` | Connected but heard nothing | Check the internet, run the check again |
| `lost the connection` then `connected` | A short drop. It retried | Nothing to do. That one bar is lost, so the day is not clean |
| `lost the connection` again and again | The internet or Upstox has trouble | Check the internet |
| `No bar saved for 12 minutes` | Prices have stopped | Check the internet and the window |
| `Started after 09:15` | It began late | Let it run. Today cannot be a clean day |
| `Today is a market holiday` | No trading today | Nothing to do |
| `Collection stopped unexpectedly` | A fault in the program | Keep the log file and tell the other person |
| `bars do not all match` | Our bars differ from Upstox's | Keep the log file. It needs looking at |

Everything printed is also saved in `data/collect-DATE.log`.

## Never
- Never paste the key into a chat, a message or a screenshot.
- Never share the collected prices. Upstox allows private use only.
