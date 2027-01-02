"""The local service that feeds the web page with what this computer has saved. Practice only.

    .venv/bin/python tools/web_api.py          (then the page reads http://127.0.0.1:8503)

The live desk page is at http://127.0.0.1:8503/desk (tools/desk.py), and /analytics (tools/analytics.py).

Only this computer can reach it, and only a page served from this computer may read its answers, because
the prices and headlines are for your own use. It places no order. The one thing it can change is the
emergency stop, which it can turn on but never off.

Times of bars and ideas are India time, written in full. marketOpen is a guess from the clock: it does not
know the holidays, so it also wants some prices saved today once the market should have been open a while.
"""

import json
import re
import sys
import threading
from collections.abc import Callable
from contextlib import closing
from datetime import date, datetime, time, timedelta
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import parse_qs, urlsplit
import sqlite3

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
sys.path.insert(0, str(ROOT / "tools"))

import agent_team  # noqa: E402
import analytics  # noqa: E402
import desk  # noqa: E402
import live_quotes  # noqa: E402
import gov_news  # noqa: E402
import practice_day  # noqa: E402
import results  # noqa: E402
from idea_scan import average_prices, signals, whole_from_open  # noqa: E402

from gems import collection_report, upstox_feed  # noqa: E402
from gems.bar_store import BarStore  # noqa: E402
from gems.bars import BAR_LENGTH, INDIA  # noqa: E402
from gems.collect_day import read_watch  # noqa: E402
from gems.kill_switch import KillSwitch, data_folder  # noqa: E402
from gems.risk_limits import load_limits  # noqa: E402
from gems.run_history_test import read_sectors  # noqa: E402

PORT = 8503
LOCAL_PAGE = re.compile(r"http://(localhost|127\.0\.0\.1)(:\d{1,5})?")
AGENT_NAMES = ("News", "Screening", "Company and events", "Technical", "Signals", "Validation", "Bull case",
               "Bear case", "Risk", "Journal")
VERDICTS = {"TOO FEW": "Too few trades", "FAIL": "Failed", "NEEDS THE HISTORY TEST": "Needs the history test"}
JOBS = (("News", "08:45", "news-fetch.log"), ("Prices", "09:00", None), ("Agents", "10:21 to 15:06", "agent-team.log"))


class NotFound(Exception):
    pass


class BadRequest(Exception):
    pass


def _clock() -> datetime:
    return datetime.now(INDIA)


def _sectors() -> dict:
    return read_sectors(ROOT / "config" / "nifty50" / "sectors.txt")


def _store(folder: Path) -> BarStore | None:
    return BarStore(folder / "prices.db") if (folder / "prices.db").exists() else None


def _days(folder: Path) -> list[date]:
    store = _store(folder)
    return store.days() if store else []


def _watched(folder: Path) -> list[str]:
    try:
        return list(upstox_feed.parse_shares(read_watch(folder / "watch.txt")).values())
    except (OSError, ValueError):
        return []


def _asked_day(folder: Path, query: dict) -> date:
    days = _days(folder)
    if not days:
        raise NotFound("no prices have been saved yet")
    text = query.get("day")
    if not text:
        return days[-1]
    try:
        day = date.fromisoformat(text)
    except ValueError:
        raise BadRequest("write the day like 2026-12-23") from None
    if day not in days:
        raise NotFound("no prices are saved for that day")
    return day


def _look(folder: Path, query: dict, now: datetime):
    """The agents' view of one moment, and their reports."""
    day = _asked_day(folder, query)
    asked = None
    if query.get("time"):
        if not re.fullmatch(r"\d\d:\d\d", query["time"]):
            raise BadRequest("write the time like 11:20")
        try:
            asked = time.fromisoformat(query["time"])
        except ValueError:
            raise BadRequest("write the time like 11:20") from None
    world = agent_team.look(folder, day, asked, now)
    judged = agent_team.judge(world, _sectors(), load_limits(), KillSwitch(folder / "kill_switch.txt"))
    return world, judged


def _job_status(folder: Path, log: str | None, now: datetime) -> str:
    if log is None:  # prices: judged by what was saved today
        store = _store(folder)
        today = now.date()
        if not store or today not in store.days():
            return "not run"
        for share in _watched(folder):
            bars = store.day(share, today)
            if not bars or len(whole_from_open(bars)) != len(bars):
                return "failed"
        return "ok"
    path = folder / log
    if not path.exists() or datetime.fromtimestamp(path.stat().st_mtime, INDIA).date() != now.date():
        return "not run"
    last = path.read_text(encoding="utf-8", errors="replace").splitlines()[-40:]
    return "failed" if any("Traceback" in line for line in last) else "ok"


def clean_days(folder: Path) -> int:
    store, shares = _store(folder), _watched(folder)
    if not store or not shares:
        return 0
    limits = load_limits()
    return sum(day.weekday() < 5 and not collection_report.missing_bars(store, shares, day, limits)
               for day in store.days())


def overview(folder: Path, query: dict, now: datetime) -> dict:
    today_saved = now.date() in _days(folder)
    in_hours = now.weekday() < 5 and time(9, 15) <= now.time() < upstox_feed.MARKET_CLOSES
    answer = {
        "marketOpen": in_hours and (today_saved or now.time() < time(9, 30)),
        "day": None, "pricesUpTo": None, "stale": True,
        "cleanDays": clean_days(folder), "cleanDaysNeeded": collection_report.CLEAN_DAYS_NEEDED,
        "jobs": [{"name": name, "time": when, "status": _job_status(folder, log, now)} for name, when, log in JOBS],
        "leaningUp": [], "leaningDown": [], "candidates": [],
    }
    if not _days(folder):
        return answer
    world, judged = _look(folder, {}, now)
    up, down = agent_team.leaning(world, judged)
    answer.update(
        day=world.day.isoformat(), pricesUpTo=f"{world.at.astimezone(INDIA):%H:%M}",
        stale=world.stale or world.day != now.date(), leaningUp=up, leaningDown=down,
        candidates=[{"symbol": share, "algorithm": judged["fresh"][share].strategy, "reason": reason}
                    for share, (decision, reason, _) in sorted(judged["calls"].items())
                    if decision == "PAPER_CANDIDATE"])
    return answer


def days(folder: Path, query: dict, now: datetime) -> list[str]:
    return [day.isoformat() for day in _days(folder)]


def agents(folder: Path, query: dict, now: datetime) -> dict:
    world, judged = _look(folder, query, now)
    rows = []
    for share, (decision, reason, _) in sorted(judged["calls"].items()):
        seen = share in world.shares
        rows.append({"symbol": share, "decision": decision, "reason": reason,
                     "news": judged["news"][share].vote if seen else None,
                     "chart": judged["technical"][share].vote if seen else None,
                     "group": judged["screen"][share].vote if seen else None,
                     "entry": judged["fresh"][share].strategy if share in judged["fresh"] else None})
    return {"pricesUpTo": f"{world.at.astimezone(INDIA):%H:%M}", "stale": world.stale, "rows": rows}


def one_share(folder: Path, share: str, query: dict, now: datetime) -> dict:
    world, judged = _look(folder, query, now)
    if share not in judged["calls"]:
        raise NotFound("no prices for that share at that time")
    decision, reason, _ = judged["calls"][share]
    cards = []
    if share in world.shares:
        lines = agent_team.agent_lines(share, world, judged, _sectors(), load_limits(), "this page saves nothing")
        cards = [{"number": number, "name": name, "lines": list(notes)}
                 for number, (name, (_, notes)) in enumerate(zip(AGENT_NAMES, lines), 1)]
    return {"symbol": share, "decision": decision, "reason": reason, "agents": cards}


def bars(folder: Path, query: dict, now: datetime) -> dict:
    day = _asked_day(folder, query)
    store = _store(folder)
    share = query.get("symbol", "")
    if share not in store.symbols():
        raise NotFound("no prices for that share")
    saved = store.day(share, day)
    averages = average_prices(saved)
    group = {symbol: store.day(symbol, day) for symbol in store.symbols()}
    earlier = {past: {symbol: store.day(symbol, past) for symbol in store.symbols()}
               for past in store.days() if past < day}
    written = lambda moment: moment.astimezone(INDIA).isoformat()
    return {
        "bars": [{"time": written(b.start), "open": float(b.open), "high": float(b.high), "low": float(b.low),
                  "close": float(b.close), "volume": b.volume, "average": round(float(average), 2)}
                 for b, average in zip(saved, averages)],
        # An idea is made when a bar ends; give that bar's start, so the mark sits on the right candle.
        "signals": [{"time": written(idea.created_at - BAR_LENGTH), "algorithm": idea.strategy}
                    for idea in signals(saved, group, earlier)],
    }


def news(folder: Path, query: dict, now: datetime) -> dict:
    notices = [{"source": n["from"], "title": n["notice"], "date": n["date"], "link": n["link"],
                "taxOrRates": bool(n["read this"])} for n in gov_news.read(folder / "news.db")]
    shares = []
    if (folder / "news.db").exists():
        with closing(sqlite3.connect(folder / "news.db")) as db:
            if db.execute("SELECT 1 FROM sqlite_master WHERE name = 'news'").fetchone():
                rows = db.execute("SELECT symbol, published_at, heading FROM news ORDER BY published_at DESC "
                                  "LIMIT 60").fetchall()
                shares = [{"symbol": s, "date": d, "headline": h} for s, d, h in rows]
    return {"notices": notices, "shares": shares}


def practice(folder: Path, query: dict, now: datetime) -> dict:
    days_file = folder / "practice-days.txt"
    done = len(set(days_file.read_text(encoding="utf-8").split())) if days_file.exists() else 0
    trades = practice_day.recorded(folder)
    made = [float(t["r_after_costs"]) for t in trades]
    return {
        "daysDone": done, "daysNeeded": practice_day.DAYS_WANTED,
        "tradesDone": len(trades), "tradesNeeded": practice_day.TRADES_WANTED,
        "averageR": sum(made) / len(made) if made else None,
        "biggestDropR": results.worst_drop(made) if made else None,
        "trades": [{"day": t.get("day"), "symbol": t.get("symbol"), "algorithm": t.get("strategy"),
                    "exitReason": t.get("exit_reason"), "resultR": float(t["r_after_costs"])} for t in trades],
    }


def algorithms(folder: Path, query: dict, now: datetime) -> dict:
    rows = results.compare(folder)
    answer = []
    for row in rows:
        none = not row["trades"]
        total, curve = 0.0, []
        for r in row["results"]:
            total += r
            curve.append(round(total, 2))
        answer.append({
            "name": row["algorithm"], "trades": row["trades"],
            "wonShare": None if none else row["won"],
            "beforeCosts": None if none else row["before_costs"], "afterCosts": None if none else row["average"],
            "avgWin": None if none else row["average_win"], "avgLoss": None if none else row["average_loss"],
            "profitFactor": row["profit_factor"], "worstDrop": None if none else row["worst_drop"],
            "sharpe": row["sharpe"], "sortino": row["sortino"],
            "losingStreak": None if none else row["losing_streak"],
            "verdict": VERDICTS[row["verdict"]], "curve": curve})
    return {"daysUsed": rows[0]["days"] if rows else 0, "rows": answer}


def stop_state(folder: Path, query: dict, now: datetime) -> dict:
    return {"state": KillSwitch(folder / "kill_switch.txt").state()}


DESK_SECONDS = 15  # the page asks every 5 seconds; the answer is worked out at most this often
_desk_kept: dict[Path, tuple[float, dict]] = {}


def desk_state(folder: Path, query: dict, now: datetime) -> dict:
    kept = _desk_kept.get(folder)
    if kept and 0 <= now.timestamp() - kept[0] < DESK_SECONDS:
        return kept[1]
    body = desk.snapshot(folder, now)
    _desk_kept[folder] = (now.timestamp(), body)
    return body


def history(folder: Path, query: dict, now: datetime) -> dict:
    body = desk.history(folder, query.get("symbol", ""))
    if body is None:
        raise NotFound("no prices for that share")
    return body


def agent_page(folder: Path, query: dict, now: datetime) -> dict:
    number = query.get("number", "")
    body = desk.agent_page(folder, now, int(number)) if re.fullmatch(r"\d{1,2}", number) else None
    if body is None:
        raise NotFound("there is no such agent")
    return body


_analytics_kept: dict[Path, tuple[tuple, dict]] = {}


def analytics_page(folder: Path, query: dict, now: datetime) -> dict:
    """Worked out again only when a price file changes."""
    found = analytics.source(folder)
    changed = tuple((str(p), p.stat().st_mtime_ns) for p in (found, folder / "funds-daily.db", folder / "watch.txt")
                    if p and p.exists())
    kept = _analytics_kept.get(folder)
    if not kept or kept[0] != changed:
        kept = _analytics_kept[folder] = (changed, analytics.snapshot(folder))
    return kept[1]


def company_page(folder: Path, query: dict, now: datetime) -> dict:
    share = query.get("symbol", "")
    body = analytics.company(folder, share, now) if re.fullmatch(r"[A-Z0-9&-]{1,20}", share) else None
    if body is None:
        raise NotFound("no prices for that share")
    return body


# The page's own files. Nothing else on disk can be asked for.
FILES = {
    "/desk": (ROOT / "tools" / "desk.html", "text/html; charset=utf-8"),
    "/desk.js": (ROOT / "tools" / "desk.js", "text/javascript; charset=utf-8"),
    "/desk_chart.js": (ROOT / "tools" / "desk_chart.js", "text/javascript; charset=utf-8"),
    "/analytics": (ROOT / "tools" / "analytics.html", "text/html; charset=utf-8"),
    "/analytics.js": (ROOT / "tools" / "analytics.js", "text/javascript; charset=utf-8"),
    "/chart.js": (ROOT / "src" / "gems" / "vendor" / "lightweight_charts" /
                  "lightweight-charts.standalone.production.js", "text/javascript; charset=utf-8"),
}
PAGE_RULES = "default-src 'self'; style-src 'self' 'unsafe-inline'; img-src 'self' data:; frame-ancestors 'none'"

PAGES: dict[str, Callable] = {
    "/api/analytics": analytics_page, "/api/company": company_page,
    "/api/desk": desk_state, "/api/history": history, "/api/agent": agent_page,
    "/api/overview": overview, "/api/days": days, "/api/agents": agents, "/api/bars": bars,
    "/api/news": news, "/api/practice": practice, "/api/algorithms": algorithms, "/api/stop": stop_state,
}


def answer(folder: Path, path: str, query: dict, now: datetime):
    if path == "/":
        return {"service": "50 GEMS local service, practice only", "addresses": sorted(PAGES)}
    if path in PAGES:
        return PAGES[path](folder, query, now)
    found = re.fullmatch(r"/api/agents/([A-Z0-9&-]{1,20})", path)
    if found:
        return one_share(folder, found[1], query, now)
    raise NotFound("there is nothing at this address")


def make_server(folder: Path, port: int = PORT, clock: Callable[[], datetime] = _clock,
                live: Callable[[datetime], dict] | None = None) -> ThreadingHTTPServer:
    """`live` gives the newest prices. Without it the service stays off the internet."""
    lock = threading.Lock()  # one question to Upstox at a time

    class Handler(BaseHTTPRequestHandler):
        def _allowed(self) -> bool:
            """Refuse anything that did not come to this computer by its own name, or from a page elsewhere."""
            mine = self.server.server_address[1]
            if self.headers.get("Host") not in (f"127.0.0.1:{mine}", f"localhost:{mine}"):
                return False  # a site that points its own name at this computer
            origin = self.headers.get("Origin")
            return origin is None or LOCAL_PAGE.fullmatch(origin) is not None

        def _send(self, code: int, body=None) -> None:
            data = b"" if body is None else json.dumps(body, allow_nan=False).encode()
            self.send_response(code)
            origin = self.headers.get("Origin")
            if origin and LOCAL_PAGE.fullmatch(origin):
                self.send_header("Access-Control-Allow-Origin", origin)
                self.send_header("Access-Control-Allow-Methods", "GET, POST")
                self.send_header("Access-Control-Allow-Headers", "Content-Type")
            self.send_header("Vary", "Origin")
            self.send_header("Cache-Control", "no-store")
            self.send_header("X-Content-Type-Options", "nosniff")
            if body is not None:
                self.send_header("Content-Type", "application/json; charset=utf-8")
            self.send_header("Content-Length", str(len(data)))
            self.end_headers()
            self.wfile.write(data)

        def _send_file(self, path: Path, kind: str) -> None:
            data = path.read_bytes()
            self.send_response(200)
            self.send_header("Content-Type", kind)
            self.send_header("Content-Security-Policy", PAGE_RULES)
            self.send_header("Cache-Control", "no-store")
            self.send_header("X-Content-Type-Options", "nosniff")
            self.send_header("Content-Length", str(len(data)))
            self.end_headers()
            self.wfile.write(data)

        def do_OPTIONS(self) -> None:
            self._send(204 if self._allowed() else 403)

        def do_GET(self) -> None:
            if not self._allowed():
                return self._send(403, {"error": "only a page on this computer may ask"})
            parts = urlsplit(self.path)
            if parts.path in FILES:
                return self._send_file(*FILES[parts.path])
            query = {name: values[0] for name, values in parse_qs(parts.query).items()}
            if parts.path == "/api/live":
                if live is None:
                    return self._send(200, {"quotes": {}, "marketOpen": False, "error": "live prices are off"})
                with lock:
                    return self._send(200, live(clock()))
            try:
                body = answer(folder, parts.path, query, clock())
            except NotFound as error:
                return self._send(404, {"error": str(error)})
            except BadRequest as error:
                return self._send(400, {"error": str(error)})
            except Exception as error:  # say what kind, never file paths or contents
                print(f"could not answer {parts.path}: {type(error).__name__}")
                return self._send(500, {"error": type(error).__name__})
            self._send(200, body)

        def do_POST(self) -> None:
            if not self._allowed():
                return self._send(403, {"error": "only a page on this computer may ask"})
            if urlsplit(self.path).path != "/api/stop":
                return self._send(404, {"error": "there is nothing at this address"})
            switch = KillSwitch(folder / "kill_switch.txt")
            _desk_kept.clear()  # the page must show the stop at once
            try:
                switch.engage(sell_everything=True)
            except OSError:
                return self._send(500, {"error": "the stop could not be saved: stop the collector with Ctrl+C"})
            self._send(200, {"state": switch.state()})

        def log_message(self, format: str, *args) -> None:
            pass  # no record of what was asked

    return ThreadingHTTPServer(("127.0.0.1", port), Handler)


def main() -> int:
    try:
        server = make_server(data_folder(), live=live_quotes.LiveQuotes(data_folder()))
    except OSError:
        print(f"Port {PORT} is busy. Is the service already running?")
        return 1
    print(f"Local service on http://127.0.0.1:{PORT} (this computer only). Stop with Ctrl+C.")
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        print("stopped")
    finally:
        server.server_close()
    return 0


if __name__ == "__main__":
    sys.exit(main())
