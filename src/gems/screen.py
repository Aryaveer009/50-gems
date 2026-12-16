"""The practice screen. Start it from the project folder (see README.md).

It only shows what the order handling says and passes button presses on. It never
enforces or changes a money rule.
"""

import sys
from html import escape
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

import streamlit as st

from gems.chart import FELL, HEIGHT, ROSE, market_chart, price_chart
from gems.collect_day import read_watch
from gems.collection_report import CLEAN_DAYS_NEEDED
from gems.demo import STORIES, Demo
from gems.kill_switch import data_folder, default_switch
from gems.market_view import average, collected, combine
from gems.risk_limits import load_limits
from gems.upstox_feed import parse_shares

STYLE = f"""
<style>
.block-container {{padding-top: 1.6rem; padding-bottom: 2rem; max-width: 1500px;}}
.top {{display:flex; align-items:center; gap:14px; flex-wrap:wrap; margin-bottom:.4rem;}}
.brand {{font-size:1.5rem; font-weight:800; letter-spacing:.5px; color:#fff;}}
.brand span {{color:{ROSE};}}
.tag {{padding:3px 10px; border-radius:999px; font-size:.72rem; font-weight:700;
       background:#2a2410; color:#f2c94c; border:1px solid #5c4d14;}}
.ticker {{display:flex; align-items:baseline; gap:26px; flex-wrap:wrap; background:#131722;
          border:1px solid #232838; border-radius:10px; padding:12px 18px; margin:.3rem 0 .8rem;}}
.ticker .name {{font-weight:700; color:#fff;}}
.ticker .last {{font-size:1.9rem; font-weight:700; color:#fff; font-variant-numeric:tabular-nums;}}
.ticker .item {{color:#868b98; font-size:.8rem;}}
.ticker .item b {{color:#d1d4dc; font-size:.95rem; margin-left:5px; font-variant-numeric:tabular-nums;}}
.card {{background:#1a1f2b; border:1px solid #262c3a; border-radius:10px; padding:14px 16px;
        margin-bottom:.7rem;}}
.card h4 {{margin:0 0 8px; padding:0; font-size:.78rem; text-transform:uppercase;
           letter-spacing:1px; color:#868b98;}}
.row {{display:flex; justify-content:space-between; padding:3px 0; color:#868b98; font-size:.9rem;}}
.row b {{color:#e6e8ee; font-variant-numeric:tabular-nums;}}
.pill {{float:right; padding:2px 10px; border-radius:999px; font-size:.72rem; font-weight:700;
        background:#232838; color:#d1d4dc;}}
.up {{color:{ROSE} !important;}} .down {{color:{FELL} !important;}}
.step {{display:flex; gap:14px; padding:7px 0; border-bottom:1px solid #232838;}}
.step time {{color:#868b98; font-variant-numeric:tabular-nums; min-width:72px;}}
</style>
"""


FRAMES = {"5 min": 5, "15 min": 15, "1 hour": 60}
AVERAGES = (9, 20)  # candles


def rupees(value) -> str:
    return "not yet" if value is None else f"₹{value:,.2f}"


def signed(value) -> tuple[str, str]:
    """Text and colour class. The sign says the direction, not only the colour."""
    if value is None:
        return "not yet", ""
    return f"{'+' if value > 0 else '-' if value < 0 else ''}₹{abs(value):,.2f}", \
        "up" if value > 0 else "down" if value < 0 else ""


def card(title: str, rows: list[tuple], pill: str = "") -> None:
    badge = f'<span class="pill">{escape(pill)}</span>' if pill else ""
    lines = "".join(
        f'<div class="row"><span>{escape(name)}</span><b class="{colour}">{escape(str(value))}</b></div>'
        for name, value, colour in rows)
    st.markdown(f'<div class="card"><h4>{escape(title)}{badge}</h4>{lines}</div>', unsafe_allow_html=True)


st.set_page_config(page_title="50 GEMS practice", page_icon="💎", layout="wide")
st.markdown(STYLE, unsafe_allow_html=True)
st.markdown('<div class="top"><div class="brand">50 <span>GEMS</span></div>'
            '<div class="tag">PRACTICE ONLY</div></div>', unsafe_allow_html=True)
def practice_page() -> None:
    st.warning("SAMPLE DATA. Made-up share and prices. Practice only: no real orders, no broker charges.")

    pick, one, rest, again = st.columns([5, 1.4, 1.4, 1.4], vertical_alignment="bottom")
    # Streamlit forgets a box that is not on the page, so bring the story back after Market.
    st.session_state.setdefault("story_box", st.session_state.get("story", next(iter(STORIES))))
    story = pick.selectbox("Made-up price story", list(STORIES), key="story_box")
    if st.session_state.get("story") != story:
        st.session_state.story = story
        st.session_state.demo = Demo(story, default_switch())
    demo = st.session_state.demo
    one.button("Next price", key="next", on_click=demo.step, disabled=demo.done, type="primary",
               width="stretch")
    rest.button("Play to the end", key="end", on_click=demo.run_to_end, disabled=demo.done,
                width="stretch")
    again.button("Start again", key="again", on_click=lambda: st.session_state.pop("story"),
                 width="stretch")

    view = demo.view()
    data = demo.chart()
    ticker = view["ticker"]
    change, colour = signed(ticker["change"])
    st.markdown(
        '<div class="ticker"><span class="name">SAMPLE · 5 min</span>'
        f'<span class="last">{ticker["last"]:,.2f}</span>'
        f'<span class="{colour}">{change} ({ticker["change_pct"]:+.2f}%)</span>'
        f'<span class="item">Open<b>{ticker["open"]:,.2f}</b></span>'
        f'<span class="item">High<b>{ticker["high"]:,.2f}</b></span>'
        f'<span class="item">Low<b>{ticker["low"]:,.2f}</b></span>'
        f'<span class="item">India time<b>{view["time"]}</b></span></div>',
        unsafe_allow_html=True)

    left, right = st.columns([3.1, 1.15], gap="medium")

    with left:
        st.iframe(price_chart(data), height=HEIGHT)  # our own page, never anything typed in
        st.caption(
            "Each candle is 5 minutes: blue rose, red fell, grey stayed flat. Purple arrows are what the bot bought and "
            "sold. The blue area is the possible gain, the red area is what is at risk. Drag to move, "
            "scroll to zoom. Chart library: TradingView Lightweight Charts."
        )

    with right:
        card("This trade", [
            ("Buy at", rupees(demo.idea.buy_price), ""),
            ("Target", rupees(demo.idea.target_price), "up"),
            ("Stop", rupees(demo.idea.stop_price), "down"),
            ("Shares", view["shares"], ""),
            ("Could gain", rupees(view["could_gain"]), "up"),
            ("At risk", rupees(view["at_risk"]), "down"),
            ("Gain for each ₹1 risked", f"₹{view['reward_to_risk']:.1f}", ""),
        ], pill=view["stage"])
        st.info(view["status"])
        if demo.decision.approved:
            why = "; ".join(demo.decision.reasons)
            st.success(f"Risk check passed. {why[0].upper()}{why[1:]}.")
        else:
            st.error("Blocked: " + "; ".join(demo.decision.reasons))
        result, result_colour = signed(view["result"])
        card("Practice account", [
            ("Total value", rupees(view["total"]), ""),
            ("Cash", rupees(view["cash"]), ""),
            ("Shares held", view["held"], ""),
            ("Shares with a stop", view["stopped"], ""),
            ("Result, before charges", result, result_colour),
        ])
        switch = demo.execution.switch
        st.markdown("**Emergency stop**")
        a, b = st.columns(2)
        a.button("Stop new buying", key="stop", on_click=demo.emergency_stop, width="stretch")
        b.button("Sell everything", key="sell_all", on_click=demo.emergency_stop, args=(True,),
                 width="stretch")
        if switch.state() is None:
            st.caption("Off. Once on, only you can release it, in a terminal.")
        else:
            st.error(f"KILL SWITCH ON: {switch.state()}. It stays on until you release it yourself in a terminal:")
            st.code("python3.11 src/gems/kill_switch.py release", language="bash")

    happened, why_tab, orders, candles = st.tabs(["What happened", "Why this trade", "Orders", "Candles"])
    with happened:
        st.markdown("".join(f'<div class="step"><time>{when}</time><span>{escape(what)}</span></div>'
                            for when, what in view["events"]), unsafe_allow_html=True)
    with why_tab:
        for reason in demo.idea.reasons:
            st.write(reason)
        gain = demo.idea.expected_r_after_costs
        st.caption(
            "The strategy gives no expected gain: nothing has been tested yet."
            if gain is None
            else f"Expected gain {gain} of the amount risked is MADE UP, so this practice idea can be bought."
        )
    with orders:
        if view["orders"]:
            st.table(view["orders"])
        else:
            st.write("No orders.")
    with candles:
        st.table([
            {"From": f"{bar.start:%H:%M}", "Open": f"{bar.open}", "High": f"{bar.high}",
             "Low": f"{bar.low}", "Close": f"{bar.close}"}
            for bar in data["bars"]
        ])


def ticker(name: str, last, change, change_pct, items: list[tuple], frame: str = "5 min") -> None:
    text, colour = signed(change)
    extra = "".join(f'<span class="item">{escape(label)}<b>{escape(value)}</b></span>' for label, value in items)
    st.markdown(f'<div class="ticker"><span class="name">{escape(name)} · {escape(frame)}</span>'
                f'<span class="last">{last:,.2f}</span>'
                f'<span class="{colour}">{text} ({change_pct:+.2f}%)</span>{extra}</div>',
                unsafe_allow_html=True)


def keep_day(newest) -> None:
    """Remember an older day the user picked. Picking the newest follows later days again."""
    chosen = st.session_state.day
    st.session_state.older_day = None if chosen == newest else chosen


def watched_names() -> list[str] | None:
    """The shares in data/watch.txt, the ones a collection day counts. None if it cannot be read."""
    try:
        return list(parse_shares(read_watch(data_folder() / "watch.txt")).values())
    except ValueError:
        return None


@st.fragment(run_every="30s")  # picks up new bars while the collector runs
def market_page() -> None:
    found = collected(data_folder())
    if found is None:
        st.info("No prices collected yet. Save your Upstox key, then run the day's collection.")
        st.code("python3.11 -m venv .venv  # once\n.venv/bin/python src/gems/collect_day.py",
                language="bash")
        return
    limits = load_limits()
    st.caption("Prices collected from Upstox on this computer, for your private use only. "
               "Do not share them.")
    frame_col, day_col, lines_col = st.columns([2, 2, 1.4], vertical_alignment="bottom")
    frame = frame_col.radio("Candles", list(FRAMES), horizontal=True, key="frame")
    everything = sorted({d for s in found.symbols for d in found.days(s)}, reverse=True)
    older = st.session_state.get("older_day")
    st.session_state.day = older if older in everything else everything[0]
    day = day_col.selectbox("Day", everything, format_func=lambda d: f"{d:%a %d %b %Y}", key="day",
                            on_change=keep_day, args=(everything[0],))
    averages = lines_col.checkbox("Moving averages", value=True, key="averages")

    left, right = st.columns([3.1, 1.15], gap="medium")
    shares = [s for s in found.symbols if day in found.days(s)]
    today = {s: found.day(s, day, limits) for s in shares}

    def watch_line(s: str) -> str:
        arrow = "▲" if today[s].change > 0 else "▼" if today[s].change < 0 else "•"
        return f"**{s}**  {today[s].last:,.2f}  {arrow} {today[s].change_pct:+.2f}%"

    with right:
        symbol = st.radio("Watchlist", shares, format_func=watch_line, key="share")
    seen = today[symbol]
    minutes = FRAMES[frame]
    candles, times = combine(seen.bars, seen.times, minutes)
    lines = [(f"MA {n}", average(candles, times, n)) for n in AVERAGES] if averages else []
    with left:
        ticker(symbol, seen.last, seen.change, seen.change_pct,
               [("High", f"{seen.high:,.2f}"), ("Low", f"{seen.low:,.2f}"),
                ("Up to", f"{seen.until:%H:%M}")], frame)
        st.iframe(market_chart(symbol, candles, times, minutes, lines), height=HEIGHT)
        note = "A gap in the chart is a candle that was not fully saved. Nothing is filled in."
        if any(points for _, points in lines):
            note += f" Moving averages: white is {AVERAGES[0]} candles, purple is {AVERAGES[1]}."
        elif averages:
            note += f" No moving averages here: they need at least {AVERAGES[0]} candles in a row."
        st.caption(note)
    with right:
        saved = seen.expected - seen.missing
        card("This day", [("Bars saved", f"{saved} of {seen.expected}", ""),
                          ("Status", "complete" if not seen.missing else "not complete", "")])
        names = watched_names()
        clean = found.clean_days(names or found.symbols, limits)
        card("Gate 1 collection", [("Clean days", f"{clean} of {CLEAN_DAYS_NEEDED}", "")])
        st.progress(min(clean / CLEAN_DAYS_NEEDED, 1.0))
        if names is None:
            st.caption("data/watch.txt could not be read, so every saved share is counted.")


page = st.radio("View", ["Practice", "Market"], horizontal=True, label_visibility="collapsed",
                key="page")
if page == "Market":
    market_page()
else:
    practice_page()
