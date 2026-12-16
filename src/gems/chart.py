"""Draws the practice screen's price chart. It only shows; it decides nothing.

Drawn with TradingView's Lightweight Charts (see vendor/lightweight_charts). The library is
placed inside the page, so the chart loads nothing from the internet.
"""

import json
from datetime import timedelta, timezone
from pathlib import Path

from gems.bars import BAR_LENGTH, INDIA
from gems.price_feed import bar_start

LIBRARY = Path(__file__).resolve().parent / "vendor" / "lightweight_charts" / \
    "lightweight-charts.standalone.production.js"
HEIGHT = 480

# Checked to stay readable and tell apart on the dark chart, also with colour blindness.
ROSE, FELL, TRADE, ENTRY = "#3d8bfd", "#ef5350", "#b86ef0", "#d1d4dc"
FLAT = "#898781"
ROOM = timedelta(minutes=30)  # empty space after the story, for the price labels


def clock_seconds(moment) -> int:
    """The India clock time as if it were UTC, so every browser shows it unchanged."""
    return int(moment.astimezone(INDIA).replace(tzinfo=timezone.utc).timestamp())


def _candle(start, open_, high, low, close) -> dict:
    candle = {"time": clock_seconds(start), "open": float(open_), "high": float(high),
              "low": float(low), "close": float(close)}
    if close == open_:  # it did not move, so it is neither blue nor red
        candle.update(color=FLAT, wickColor=FLAT)
    return candle


def chart_payload(data: dict) -> dict:
    """`data` is what Demo.chart() returns, turned into what the chart draws."""
    candles = [_candle(b.start, b.open, b.high, b.low, b.close) for b in data["bars"]]

    # Prices after the idea build up candles of their own, as on a live chart.
    forming: dict = {}
    for price in data["prices"]:
        forming.setdefault(bar_start(price["time"]), []).append(price["price"])
    candles += [_candle(start, seen[0], max(seen), min(seen), seen[-1])
                for start, seen in sorted(forming.items())]

    # A line through the latest price of each 5 minutes, from the last finished candle on.
    path = []
    if forming:
        path = [{"time": candles[len(data["bars"]) - 1]["time"], "value": float(data["bars"][-1].close)}]
        path += [{"time": clock_seconds(start), "value": float(seen[-1])}
                 for start, seen in sorted(forming.items())]

    since = bar_start(data["since"])
    last = max([since, bar_start(data["until"])] + list(forming)) + ROOM
    after_idea = []
    moment = since
    while moment <= last:
        after_idea.append(clock_seconds(moment))
        moment += BAR_LENGTH
    have = {candle["time"] for candle in candles}

    levels = {name: float(price) for name, price in data["levels"]}
    markers = [
        {"time": clock_seconds(bar_start(fill["time"])), "color": TRADE,
         "position": "belowBar" if fill["side"] == "Bought" else "aboveBar",
         "shape": "arrowUp" if fill["side"] == "Bought" else "arrowDown",
         "text": f"{fill['side']} {fill['shares']}"}
        for fill in data["fills"]
    ]
    return {
        "label": "SAMPLE  5 min",
        "candles": candles + [{"time": t} for t in after_idea if t not in have],
        "buy": levels["Buy at"],
        "gain": [{"time": t, "value": levels["Target"]} for t in after_idea],
        "risk": [{"time": t, "value": levels["Stop"]} for t in after_idea],
        "lines": [{"price": levels["Target"], "title": "Target", "color": ROSE},
                  {"price": levels["Buy at"], "title": "Buy", "color": ENTRY},
                  {"price": levels["Stop"], "title": "Stop", "color": FELL}],
        "markers": sorted(markers, key=lambda marker: marker["time"]),
        "path": path,
    }


PAGE = """<!doctype html><meta charset="utf-8">
<style>
  html, body {margin:0; background:#0e111a; font-family:system-ui, sans-serif;}
  #box {position:relative; height:%(height)dpx; background:#131722; border:1px solid #232838;
        border-radius:10px; overflow:hidden;}
  #chart {position:absolute; inset:0;}
  #legend {position:absolute; top:9px; left:12px; z-index:3; font-size:12px; color:#d1d4dc;
           pointer-events:none; font-variant-numeric:tabular-nums;}
</style>
<div id="box"><div id="legend"></div><div id="chart"></div></div>
<script>%(library)s</script>
<script>
const P = %(payload)s;
const L = LightweightCharts;
const chart = L.createChart(document.getElementById("chart"), {
  autoSize: true,
  layout: {background: {type: "solid", color: "#131722"}, textColor: "#868b98", attributionLogo: true},
  grid: {vertLines: {color: "#1f2433"}, horzLines: {color: "#1f2433"}},
  crosshair: {mode: 0},
  rightPriceScale: {borderColor: "#232838", scaleMargins: {top: 0.12, bottom: 0.08}},
  timeScale: {borderColor: "#232838", timeVisible: true, secondsVisible: false},
});
const clear = "rgba(0,0,0,0)";
const quiet = {baseValue: {type: "price", price: P.buy}, lineWidth: 1, priceLineVisible: false,
               lastValueVisible: false, crosshairMarkerVisible: false};
chart.addSeries(L.BaselineSeries, Object.assign({}, quiet, {
  topFillColor1: "rgba(61,139,253,0.22)", topFillColor2: "rgba(61,139,253,0.10)",
  bottomFillColor1: clear, bottomFillColor2: clear, topLineColor: clear, bottomLineColor: clear,
})).setData(P.gain);
chart.addSeries(L.BaselineSeries, Object.assign({}, quiet, {
  topFillColor1: clear, topFillColor2: clear,
  bottomFillColor1: "rgba(239,83,80,0.10)", bottomFillColor2: "rgba(239,83,80,0.22)",
  topLineColor: clear, bottomLineColor: clear,
})).setData(P.risk);
const candles = chart.addSeries(L.CandlestickSeries, {
  upColor: "%(rose)s", downColor: "%(fell)s", wickUpColor: "%(rose)s", wickDownColor: "%(fell)s",
  borderVisible: false,
});
candles.setData(P.candles);
chart.addSeries(L.LineSeries, {color: "#d1d4dc", lineWidth: 2, pointMarkersVisible: true,
  pointMarkersRadius: 3, priceLineVisible: false, lastValueVisible: false,
  crosshairMarkerVisible: false}).setData(P.path);
P.lines.forEach(line => candles.createPriceLine(
  {price: line.price, title: line.title, color: line.color, lineWidth: 1, lineStyle: 2,
   axisLabelVisible: true}));
L.createSeriesMarkers(candles, P.markers);
(P.overlays || []).forEach(line => chart.addSeries(L.LineSeries, {color: line.color, lineWidth: 2,
  priceLineVisible: false, lastValueVisible: false, crosshairMarkerVisible: false}).setData(line.points));
// Fit everything in now, and again whenever the chart changes size.
new ResizeObserver(() => chart.timeScale().fitContent()).observe(document.getElementById("box"));

// The numbers of the candle under the pointer, or of the newest one.
const newest = P.candles.filter(c => c.open !== undefined).slice(-1)[0];
const show = c => document.getElementById("legend").textContent =
  P.label + "    O " + c.open.toFixed(2) + "   H " + c.high.toFixed(2) +
  "   L " + c.low.toFixed(2) + "   C " + c.close.toFixed(2);
show(newest);
chart.subscribeCrosshairMove(move => {
  const under = move.seriesData.get(candles);
  show(under && under.open !== undefined ? under : newest);
});
</script>
"""


AVERAGE_COLOURS = [ENTRY, TRADE]  # told apart from the candles also with colour blindness


def market_payload(symbol: str, bars: list, times: list, minutes: int = 5, lines=()) -> dict:
    """Collected bars for one share. A wanted time with no bar stays empty."""
    have = {bar.start: bar for bar in bars}
    return {
        "label": f"{symbol}  {minutes} min",
        "overlays": [
            {"name": name, "color": AVERAGE_COLOURS[i % len(AVERAGE_COLOURS)],
             "points": [{"time": clock_seconds(t), "value": float(v)} for t, v in points]}
            for i, (name, points) in enumerate(lines)
        ],
        "candles": [
            _candle(moment, b.open, b.high, b.low, b.close) if (b := have.get(moment))
            else {"time": clock_seconds(moment)}
            for moment in sorted(set(have) | set(times))
        ],
        "buy": 0, "gain": [], "risk": [], "lines": [], "markers": [], "path": [],
    }


def _page(payload: dict) -> str:
    return PAGE % {
        "height": HEIGHT - 2,
        "library": LIBRARY.read_text(encoding="utf-8"),
        "payload": json.dumps(payload).replace("<", "\\u003c"),
        "rose": ROSE,
        "fell": FELL,
    }


def price_chart(data: dict) -> str:
    """A whole web page holding the practice chart, to be shown inside the screen."""
    return _page(chart_payload(data))


def market_chart(symbol: str, bars: list, times: list, minutes: int = 5, lines=()) -> str:
    """The same chart for collected prices."""
    return _page(market_payload(symbol, bars, times, minutes, lines))
