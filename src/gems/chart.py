"""Draws the practice screen's price chart. It only shows; it decides nothing."""

from datetime import timedelta

import altair as alt

from gems.bars import BAR_LENGTH, INDIA

# Checked to stay readable and tell apart on a light and a dark page.
ROSE, FELL, TRADE = "#257de0", "#ec4647", "#008a17"
GREY = "#898781"


def wall_clock(moment) -> str:
    """The India clock time, marked UTC so every browser shows it unchanged."""
    return moment.astimezone(INDIA).replace(tzinfo=None).isoformat() + "Z"


def _data(rows: list[dict]):
    return alt.Data(values=rows)


def price_chart(data: dict):
    """`data` is what Demo.chart() returns: candles, price dots, trades and levels."""
    bars = data["bars"]
    start = bars[0].start - timedelta(minutes=2)
    last = max([bars[-1].end] + [dot["time"] for dot in data["prices"]] + [data["until"]])
    end = last + (last - start) * 0.22  # room for the level names
    x_scale = alt.Scale(type="utc", domain=[wall_clock(start), wall_clock(end)])
    x_axis = alt.Axis(format="%H:%M", title="India time", grid=False)
    y_scale = alt.Scale(zero=False, padding=24)

    def x(field):
        return alt.X(f"{field}:T", scale=x_scale, axis=x_axis)

    def y(field):
        return alt.Y(f"{field}:Q", scale=y_scale, title="Price (₹)")

    candles = _data([
        {
            "from": wall_clock(bar.start + timedelta(seconds=40)),
            "to": wall_clock(bar.end - timedelta(seconds=40)),
            "middle": wall_clock(bar.start + BAR_LENGTH / 2),
            "clock": bar.start.astimezone(INDIA).strftime("%H:%M"),
            "open": float(bar.open), "high": float(bar.high),
            "low": float(bar.low), "close": float(bar.close),
            "moved": "rose" if bar.close > bar.open else "fell" if bar.close < bar.open else "flat",
        }
        for bar in bars
    ])
    colour = alt.Color("moved:N", legend=None,
                       scale=alt.Scale(domain=["rose", "fell", "flat"], range=[ROSE, FELL, GREY]))
    stroke = alt.Stroke("moved:N", legend=None,
                        scale=alt.Scale(domain=["rose", "fell", "flat"], range=[ROSE, FELL, GREY]))
    bar_tip = [alt.Tooltip("clock:N", title="Candle from")] + [
        alt.Tooltip(f"{name}:Q", title=name.title(), format=".2f")
        for name in ("open", "high", "low", "close")
    ]
    wicks = alt.Chart(candles).mark_rule().encode(
        x=x("middle"), y=y("low"), y2="high:Q", color=colour, tooltip=bar_tip)
    bodies = alt.Chart(candles).mark_rect(strokeWidth=1.5).encode(
        x=x("from"), x2="to:T", y=y("open"), y2="close:Q",
        color=colour, stroke=stroke, tooltip=bar_tip)

    levels = _data([
        {"at": wall_clock(end), "price": float(price), "name": f"{name} ₹{price:,.2f}"}
        for name, price in data["levels"]
    ])
    lines = alt.Chart(levels).mark_rule(strokeDash=[5, 4], color=GREY).encode(y=y("price"))
    names = alt.Chart(levels).mark_text(align="right", dy=-7, color=GREY).encode(
        x=x("at"), y=y("price"), text="name:N")
    layers = [wicks, bodies, lines, names]

    if data["prices"]:
        dots = _data([
            {"time": wall_clock(d["time"]), "price": float(d["price"]),
             "clock": d["time"].astimezone(INDIA).strftime("%H:%M:%S")}
            for d in data["prices"]
        ])
        layers.append(alt.Chart(dots).mark_point(filled=True, size=55, color=GREY, opacity=1).encode(
            x=x("time"), y=y("price"),
            tooltip=[alt.Tooltip("clock:N", title="Made-up price at"),
                     alt.Tooltip("price:Q", title="Price", format=".2f")]))

    # The buy's name goes beside it, clear of the candle that broke out.
    for side, shape, label in (
        ("Bought", "triangle-up", {"align": "left", "dx": 10, "dy": 14}),
        ("Sold", "triangle-down", {"dy": -16}),
    ):
        rows = [
            {"time": wall_clock(f["time"]), "price": float(f["price"]), "shares": f["shares"],
             "name": f"{side} {f['shares']}",
             "clock": f["time"].astimezone(INDIA).strftime("%H:%M:%S")}
            for f in data["fills"] if f["side"] == side
        ]
        if not rows:
            continue
        marks = alt.Chart(_data(rows))
        layers.append(marks.mark_point(shape=shape, filled=True, size=220, color=TRADE, opacity=1).encode(
            x=x("time"), y=y("price"),
            tooltip=[alt.Tooltip("name:N", title="Bot"),
                     alt.Tooltip("price:Q", title="Price", format=".2f"),
                     alt.Tooltip("clock:N", title="At")]))
        layers.append(marks.mark_text(color=TRADE, fontWeight="bold", **label).encode(
            x=x("time"), y=y("price"), text="name:N"))

    return alt.layer(*layers).properties(height=360)
