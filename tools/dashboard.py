"""A page that shows the agents, the news, practice trading and the algorithm results. It only reads.

    .venv/bin/python -m streamlit run tools/dashboard.py

Then open http://127.0.0.1:8501. Practice only: it places no order and changes nothing.
"""

import sys
from datetime import datetime
from pathlib import Path

import streamlit as st

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
sys.path.insert(0, str(ROOT / "tools"))

import agent_team  # noqa: E402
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


def news_tab(folder: Path) -> None:
    rows = agent_team.read_news(folder / "news.db")
    if not rows:
        st.info("No news saved yet. Run tools/news_fetch.py.")
        return
    newest = sorted(rows, key=lambda row: row[2], reverse=True)[:60]
    st.dataframe([{"published": f"{published:%d %b %H:%M}", "share": share, "headline and summary": text}
                  for share, text, published, _ in newest], hide_index=True)


def page() -> None:
    st.set_page_config(page_title="50 GEMS agents", layout="wide")
    st.title("50 GEMS: agents")
    st.warning("Practice only, not advice. No strategy has passed a test.")
    folder = data_folder()
    agents, news, practice, algorithms = st.tabs(["Agents", "News", "Practice trading", "Algorithm results"])
    with agents:
        agents_tab(folder)
    with news:
        news_tab(folder)
    with practice:
        st.text("\n".join(practice_day.review(folder)))
    with algorithms:
        st.code("\n".join(results.table(results.compare(folder))), language=None)


page()
