"""A page that shows the agents, the news, practice trading and the algorithm results. It only reads.

    .venv/bin/python -m streamlit run tools/dashboard.py

Then open http://127.0.0.1:8501. Practice only: it places no order. The one thing it can change is the
emergency stop, which it can turn on but never off.
"""

import sys
from datetime import datetime
from pathlib import Path

import streamlit as st

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
sys.path.insert(0, str(ROOT / "tools"))

import agent_team  # noqa: E402
import control_room  # noqa: E402
import gov_news  # noqa: E402
import practice_day  # noqa: E402
import results  # noqa: E402

from gems.bar_store import BarStore  # noqa: E402
from gems.bars import INDIA  # noqa: E402
from gems.kill_switch import KillSwitch, data_folder  # noqa: E402
from gems.risk_limits import load_limits  # noqa: E402
from gems.run_history_test import read_sectors  # noqa: E402

MARK = {1: "for", -1: "against", 0: "-"}


def agents_tab(folder: Path) -> None:
    if not (folder / "prices.db").exists():
        st.info("No prices have been collected yet.")
        return
    days = BarStore(folder / "prices.db").days()
    if not days:
        st.info("No prices have been collected yet.")
        return
    day = st.selectbox("Day", days[::-1])
    asked = st.time_input("As it stood at (empty: the latest bars)", value=None, step=300)
    world = agent_team.look(folder, day, asked, datetime.now(INDIA))
    sectors = read_sectors(ROOT / "config" / "nifty50" / "sectors.txt")
    limits = load_limits()
    judged = agent_team.judge(world, sectors, limits, KillSwitch(folder / "kill_switch.txt"))
    st.caption(f"Bars up to {world.at.astimezone(INDIA):%H:%M}" + (". THESE BARS ARE OLD." if world.stale else ""))
    up, down = agent_team.leaning(world, judged)
    left, right = st.columns(2)
    left.success("**Leaning up:** " + (", ".join(up) or "none"))
    right.error("**Leaning down:** " + (", ".join(down) or "none"))
    st.caption("How the day has gone so far, from news, chart and group. It does not predict.")
    rows = []
    for share, (decision, reason, _) in sorted(judged["calls"].items(), key=lambda item: (item[1][0], item[0])):
        row = {"share": share, "decision": decision, "why": reason}
        if share in world.shares:
            row |= {"news": MARK[judged["news"][share].vote], "chart": MARK[judged["technical"][share].vote],
                    "group": MARK[judged["screen"][share].vote],
                    "entry": judged["fresh"][share].strategy if share in judged["fresh"] else "-"}
        rows.append(row)
    st.dataframe(rows, hide_index=True)
    if world.shares:
        share = st.selectbox("All ten agents on", sorted(world.shares))
        for name, notes in agent_team.agent_lines(share, world, judged, sectors, limits, "this page saves nothing"):
            st.markdown(f"**{name}**  \n" + "  \n".join(notes))


@st.fragment(run_every=60)
def control_tab(folder: Path) -> None:
    """Everything at once, refreshed each minute. No prices and no headline text."""
    now = datetime.now(INDIA)
    st.caption(f"Refreshes each minute. Last: {now:%H:%M} India time.")
    for title, lines in (("Collection", control_room.collection(folder, now)),
                         ("News", control_room.news(folder, now)),
                         ("Practice trading", control_room.practice(folder))):
        st.markdown(f"**{title}**  \n" + "  \n".join(lines))
    when, cards, table = control_room.team(folder, now)
    st.subheader("The ten agents")
    st.caption(when)
    for start in range(0, len(cards), 2):
        for column, card in zip(st.columns(2), cards[start:start + 2]):
            with column.container(border=True):
                st.markdown(f"**{card['agent']}**: {card['job']}")
                st.write(card["now"])
    if table:
        st.subheader("Decision on each share")
        st.dataframe(table, hide_index=True)
    trades = control_room.practice_trades(folder)
    st.subheader("Practice trades (execution)")
    if trades:
        st.dataframe(trades, hide_index=True)
    else:
        st.info("No practice trades yet.")
    st.subheader("Research: every strategy written down")
    st.dataframe(control_room.research(), hide_index=True)


def news_tab(folder: Path) -> None:
    notices = gov_news.read(folder / "news.db")
    st.subheader("Government, Reserve Bank and SEBI")
    if notices:
        st.caption("Not matched to shares and not judged. 'tax or rates' marks ones worth reading.")
        st.dataframe(sorted(notices, key=lambda notice: not notice["read this"]), hide_index=True)
    else:
        st.info("No notices saved yet. Run tools/news_fetch.py.")
    st.subheader("Your shares")
    rows = agent_team.read_news(folder / "news.db")
    if not rows:
        st.info("No news saved yet. Run tools/news_fetch.py.")
        return
    newest = sorted(rows, key=lambda row: row[2], reverse=True)[:60]
    st.dataframe([{"published": f"{published:%d %b %H:%M}", "share": share, "headline and summary": text}
                  for share, text, published, _ in newest], hide_index=True)


def emergency_stop(folder: Path) -> None:
    """Anything may turn the stop on. Only the owner turns it off, by typing in a terminal."""
    switch = KillSwitch(folder / "kill_switch.txt")
    if switch.state() is None:
        if not st.button("EMERGENCY STOP", type="primary", help="No new practice buying, and sell what is held"):
            st.caption("Emergency stop: off")
            return
        try:
            switch.engage(sell_everything=True)
        except OSError:
            st.error("The stop could not be saved. Stop the collector with Ctrl+C.")
            return
        st.rerun()  # so the button is gone
    st.error(f"EMERGENCY STOP IS ON: {switch.state()}. To release it, type this in a terminal, in the project folder:")
    st.code(".venv/bin/python src/gems/kill_switch.py release", language="bash")


def practice_tab(folder: Path) -> None:
    st.text("\n".join(practice_day.review(folder)))
    made = [float(trade["r_after_costs"]) for trade in practice_day.recorded(folder)]
    if not made:
        st.info("No practice trades yet, so there is no profit chart.")
        return
    st.metric("Biggest drop", f"{results.worst_drop(made):.1f} R")
    total, line = 0.0, []
    for number, r in enumerate(made, 1):
        total += r
        line.append({"trade": number, "total R": round(total, 2)})
    st.line_chart(line, x="trade", y="total R")


def results_tab(folder: Path) -> None:
    rows = results.compare(folder)
    st.code("\n".join(results.table(rows)), language=None)
    points = results.curves(rows)
    if points:
        st.caption("Running total after costs on the saved days, one line for each algorithm.")
        st.line_chart(points, x="trade", y="total R", color="algorithm")


def page() -> None:
    st.set_page_config(page_title="50 GEMS agents", layout="wide")
    st.title("50 GEMS: agents")
    st.warning("Practice only, not advice. No strategy has passed a test.")
    folder = data_folder()
    emergency_stop(folder)
    control, agents, news, practice, algorithms = st.tabs(
        ["Control room", "Agents", "News", "Practice trading", "Algorithm results"])
    with control:
        control_tab(folder)
    with agents:
        agents_tab(folder)
    with news:
        news_tab(folder)
    with practice:
        practice_tab(folder)
    with algorithms:
        results_tab(folder)


page()
