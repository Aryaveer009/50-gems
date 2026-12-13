"""The practice screen. Start it from the project folder (see README.md)."""

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

import streamlit as st

from gems.chart import price_chart
from gems.demo import STORIES, Demo
from gems.kill_switch import default_switch


def rupees(value) -> str:
    return "not yet" if value is None else f"₹{value:,.2f}"


st.set_page_config(page_title="50 GEMS practice")
st.title("50 GEMS: practice screen")
st.warning("SAMPLE DATA. Made-up share and prices. Practice only: no real orders, no broker charges.")

story = st.selectbox("Made-up price story", list(STORIES))
if st.session_state.get("story") != story:
    st.session_state.story = story
    st.session_state.demo = Demo(story, default_switch())
demo = st.session_state.demo

left, right = st.columns(2)
left.button("Next price", on_click=demo.step, disabled=demo.done, type="primary")
right.button("Start again", on_click=lambda: st.session_state.pop("story"))

st.subheader("Price chart (made-up prices)")
data = demo.chart()
st.altair_chart(price_chart(data), width="stretch")
st.caption(
    "Each candle is 5 minutes: blue rose, red fell, grey stayed flat. Grey dots are single "
    "prices after the idea. Green triangles are what the bot bought and sold."
)
with st.expander("The candles as a table"):
    st.table([
        {"From": f"{bar.start:%H:%M}", "Open": f"{bar.open}", "High": f"{bar.high}",
         "Low": f"{bar.low}", "Close": f"{bar.close}"}
        for bar in data["bars"]
    ])

st.subheader("Kill switch")
switch = demo.execution.switch
left, right = st.columns(2)
left.button("Stop new buying", key="stop", on_click=demo.emergency_stop)
right.button("Stop and sell everything", key="sell_all", on_click=demo.emergency_stop, args=(True,))
if switch.state() is None:
    st.write("Off.")
else:
    st.error(f"KILL SWITCH ON: {switch.state()}. It stays on until you release it yourself in a terminal:")
    st.code("python3.11 src/gems/kill_switch.py release", language="bash")
view = demo.view()

st.subheader(f"The trade idea, from the {demo.idea.strategy} strategy")
for reason in demo.idea.reasons:
    st.write(reason)
gain = demo.idea.expected_r_after_costs
st.caption(
    "The strategy gives no expected gain: nothing has been tested yet."
    if gain is None
    else f"Expected gain {gain} of the amount risked is MADE UP, so this practice idea can be bought."
)
a, b, c = st.columns(3)
a.metric("Buy at", rupees(demo.idea.buy_price))
b.metric("Stop", rupees(demo.idea.stop_price))
c.metric("Target", rupees(demo.idea.target_price))

st.subheader("Risk engine")
if demo.decision.approved:
    why = "; ".join(demo.decision.reasons)
    st.success(f"Approved: {demo.decision.quantity} shares. {why[0].upper()}{why[1:]}.")
else:
    st.error("Blocked: " + "; ".join(demo.decision.reasons))

st.subheader(f"Now ({view['time']} India time)")
st.info(view["status"])
a, b, c = st.columns(3)
a.metric("Price", rupees(view["price"]))
b.metric("Shares held", view["held"])
c.metric("Shares with a stop", view["stopped"])
a, b, c = st.columns(3)
a.metric("Cash", rupees(view["cash"]))
b.metric("Total value", rupees(view["total"]))
c.metric("Result, before charges", rupees(view["result"]))

st.subheader("Orders at the practice broker")
if view["orders"]:
    st.table(view["orders"])
else:
    st.write("No orders.")
