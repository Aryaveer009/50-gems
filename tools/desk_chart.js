// The desk's chart: timeframes, chart types, studies and drawing. It only shows; it decides nothing.
"use strict";

const DeskChart = (() => {
  const L = LightweightCharts;
  const UP = "#26a69a", DOWN = "#ef5350";
  const FRAMES = [["5m", 5], ["15m", 15], ["30m", 30], ["1h", 60]];
  const TYPES = ["Candles", "Bars", "Line", "Area", "Heikin Ashi"];
  const STUDIES = ["Signals", "VWAP", "SMA 20", "EMA 9", "EMA 21", "Bollinger", "Donchian", "Supertrend", "Volume",
    "RSI", "MACD", "Stochastic", "ATR", "ADX"];
  const quiet = {priceLineVisible: false, lastValueVisible: false, crosshairMarkerVisible: false};

  const state = {frame: 5, type: "Candles", studies: new Set(["Signals", "VWAP", "Volume"]), tool: null};
  let chart, main, extras = [], bars = [], ideas = [], symbol = null, firstPoint = null;
  let shown = [];

  // The India clock time as if it were UTC, so the axis shows it unchanged.
  const clock = (text) => Date.UTC(+text.slice(0, 4), +text.slice(5, 7) - 1, +text.slice(8, 10),
    +text.slice(11, 13), +text.slice(14, 16)) / 1000;
  const dayOf = (time) => Math.floor(time / 86400);
  const OPENS = 9 * 3600 + 15 * 60;
  const bucket = (time, minutes) => {
    const open = dayOf(time) * 86400 + OPENS;
    return open + Math.floor((time - open) / (minutes * 60)) * minutes * 60;
  };

  // Joins 5-minute bars into longer ones, never across two days.
  function join(five, minutes) {
    const out = [];
    for (const b of five) {
      const start = bucket(b.time, minutes);
      const last = out[out.length - 1];
      if (last && last.time === start) {
        last.high = Math.max(last.high, b.high);
        last.low = Math.min(last.low, b.low);
        last.close = b.close;
        last.volume += b.volume;
      } else {
        out.push({time: start, open: b.open, high: b.high, low: b.low, close: b.close, volume: b.volume});
      }
    }
    return out;
  }

  function heikin(rows) {
    const out = [];
    for (const b of rows) {
      const close = (b.open + b.high + b.low + b.close) / 4;
      const last = out[out.length - 1];
      const open = last ? (last.open + last.close) / 2 : (b.open + b.close) / 2;
      out.push({time: b.time, open, close, high: Math.max(b.high, open, close), low: Math.min(b.low, open, close)});
    }
    return out;
  }

  const mean = (values) => values.reduce((a, b) => a + b, 0) / values.length;
  const sma = (values, n) => values.map((_, i) => (i + 1 < n ? null : mean(values.slice(i + 1 - n, i + 1))));
  const ema = (values, n) => {
    const k = 2 / (n + 1);
    let last = null;
    return values.map((v) => (last = last === null ? v : v * k + last * (1 - k)));
  };
  const spread = (values, n) => values.map((_, i) => {
    if (i + 1 < n) return null;
    const part = values.slice(i + 1 - n, i + 1), middle = mean(part);
    return Math.sqrt(mean(part.map((v) => (v - middle) ** 2)));
  });
  function rsi(values, n) {
    let up = 0, down = 0;
    return values.map((v, i) => {
      if (!i) return null;
      const change = v - values[i - 1], share = Math.min(i, n);
      up = (up * (share - 1) + Math.max(change, 0)) / share;
      down = (down * (share - 1) + Math.max(-change, 0)) / share;
      return i < n ? null : down ? 100 - 100 / (1 + up / down) : 100;
    });
  }
  function vwap(rows) {
    let day = null, total = 0, volume = 0;
    return rows.map((b) => {
      if (dayOf(b.time) !== day) { day = dayOf(b.time); total = 0; volume = 0; }
      total += (b.high + b.low + b.close) / 3 * b.volume;
      volume += b.volume;
      return volume ? total / volume : b.close;
    });
  }

  // Wilder's running average, as used by ATR and ADX.
  const wilder = (values, n) => {
    let last = null;
    return values.map((v, i) => (last = last === null ? v : last + (v - last) / Math.min(i + 1, n)));
  };
  const trueRange = (rows) => rows.map((b, i) => (i ? Math.max(b.high - b.low, Math.abs(b.high - rows[i - 1].close),
    Math.abs(b.low - rows[i - 1].close)) : b.high - b.low));
  const highest = (rows, n) => rows.map((_, i) => Math.max(...rows.slice(Math.max(0, i + 1 - n), i + 1).map((b) => b.high)));
  const lowest = (rows, n) => rows.map((_, i) => Math.min(...rows.slice(Math.max(0, i + 1 - n), i + 1).map((b) => b.low)));
  function supertrend(rows, n, times) {
    const range = wilder(trueRange(rows), n);
    let upper = null, lower = null, rising = true;
    return rows.map((b, i) => {
      const middle = (b.high + b.low) / 2, above = middle + times * range[i], below = middle - times * range[i];
      const before = i ? rows[i - 1].close : b.close;
      upper = upper === null || above < upper || before > upper ? above : upper;
      lower = lower === null || below > lower || before < lower ? below : lower;
      if (rising && b.close < lower) rising = false;
      else if (!rising && b.close > upper) rising = true;
      return {rising, value: rising ? lower : upper};
    });
  }
  function adx(rows, n) {
    const up = rows.map((b, i) => (i ? b.high - rows[i - 1].high : 0));
    const down = rows.map((b, i) => (i ? rows[i - 1].low - b.low : 0));
    const range = wilder(trueRange(rows), n);
    const plus = wilder(up.map((u, i) => (u > down[i] && u > 0 ? u : 0)), n).map((v, i) => (range[i] ? 100 * v / range[i] : 0));
    const minus = wilder(down.map((d, i) => (d > up[i] && d > 0 ? d : 0)), n).map((v, i) => (range[i] ? 100 * v / range[i] : 0));
    const strength = wilder(plus.map((p, i) => (p + minus[i] ? 100 * Math.abs(p - minus[i]) / (p + minus[i]) : 0)), n);
    return {plus, minus, strength};
  }

  const points = (rows, values) => rows.map((b, i) => (values[i] === null ? {time: b.time}
    : {time: b.time, value: values[i]}));

  function line(rows, values, color, pane, options) {
    const series = chart.addSeries(L.LineSeries, Object.assign({color, lineWidth: 1}, quiet, options), pane || 0);
    series.setData(points(rows, values));
    extras.push(series);
    return series;
  }

  function histogram(data, pane, options) {
    const series = chart.addSeries(L.HistogramSeries,
      Object.assign({lastValueVisible: false, priceLineVisible: false}, options), pane || 0);
    series.setData(data);
    extras.push(series);
    return series;
  }

  function addMain() {
    const colours = {upColor: UP, downColor: DOWN};
    if (state.type === "Bars") return chart.addSeries(L.BarSeries, colours);
    if (state.type === "Line") return chart.addSeries(L.LineSeries, {color: "#2962ff", lineWidth: 2});
    if (state.type === "Area") {
      return chart.addSeries(L.AreaSeries,
        {lineColor: "#2962ff", topColor: "#2962ff55", bottomColor: "#2962ff05", lineWidth: 2});
    }
    return chart.addSeries(L.CandlestickSeries,
      Object.assign({wickUpColor: UP, wickDownColor: DOWN, borderVisible: false}, colours));
  }

  // Draws everything again from the bars held. The zoom is kept unless the share or timeframe changed.
  function render(fit) {
    if (!chart) return;
    const range = fit ? null : chart.timeScale().getVisibleLogicalRange();
    extras.forEach((s) => chart.removeSeries(s));
    extras = [];
    if (main) chart.removeSeries(main);
    shown = join(bars, state.frame);
    const closes = shown.map((b) => b.close);
    main = addMain();
    if (state.type === "Line" || state.type === "Area") {
      main.setData(shown.map((b) => ({time: b.time, value: b.close})));
    } else {
      main.setData(state.type === "Heikin Ashi" ? heikin(shown) : shown);
    }
    const on = (name) => state.studies.has(name);
    // One arrow for each candle where an entry idea spoke. Only the newest few carry their names.
    const spoke = new Map();
    ideas.forEach((s) => spoke.set(bucket(clock(s.time), state.frame), s.algorithm));
    const arrows = on("Signals") ? shown.filter((b) => spoke.has(b.time)) : [];
    L.createSeriesMarkers(main, arrows.map((b, i) => ({time: b.time, position: "belowBar", shape: "arrowUp",
      color: "#f5b942", size: 0.7, text: i >= arrows.length - 2 ? spoke.get(b.time) : ""})));
    if (on("VWAP")) line(shown, vwap(shown), "#f5b942");
    if (on("SMA 20")) line(shown, sma(closes, 20), "#2962ff");
    if (on("EMA 9")) line(shown, ema(closes, 9), "#ab47bc");
    if (on("EMA 21")) line(shown, ema(closes, 21), "#ff7043");
    if (on("Bollinger")) {
      const middle = sma(closes, 20), wide = spread(closes, 20);
      line(shown, middle, "#5c6bc088");
      line(shown, middle.map((m, i) => (m === null ? null : m + 2 * wide[i])), "#5c6bc0");
      line(shown, middle.map((m, i) => (m === null ? null : m - 2 * wide[i])), "#5c6bc0");
    }
    if (on("Donchian")) {
      line(shown, highest(shown, 20), "#26c6da");
      line(shown, lowest(shown, 20), "#26c6da");
    }
    if (on("Supertrend")) {
      const trend = supertrend(shown, 10, 3);
      line(shown, trend.map((t) => (t.rising ? t.value : null)), UP, 0, {lineWidth: 2});
      line(shown, trend.map((t) => (t.rising ? null : t.value)), DOWN, 0, {lineWidth: 2});
    }
    if (on("Volume")) {
      histogram(shown.map((b) => ({time: b.time, value: b.volume, color: b.close >= b.open ? "#26a69a55"
        : "#ef535055"})), 0, {priceScaleId: "volume", priceFormat: {type: "volume"}});
      chart.priceScale("volume").applyOptions({scaleMargins: {top: 0.82, bottom: 0}});
    }
    let pane = 1;
    if (on("RSI")) {
      const series = line(shown, rsi(closes, 14), "#ab47bc", pane, {lastValueVisible: true, title: "RSI 14"});
      [70, 30].forEach((price) => series.createPriceLine({price, color: "#787b8666", lineWidth: 1, lineStyle: 2}));
      pane += 1;
    }
    if (on("MACD")) {
      const fast = ema(closes, 12), slow = ema(closes, 26);
      const macd = fast.map((v, i) => v - slow[i]), signal = ema(macd, 9);
      histogram(shown.map((b, i) => ({time: b.time, value: macd[i] - signal[i],
        color: macd[i] >= signal[i] ? "#26a69a88" : "#ef535088"})), pane, {});
      line(shown, macd, "#2962ff", pane, {title: "MACD"});
      line(shown, signal, "#ff7043", pane);
      pane += 1;
    }
    if (on("Stochastic")) {
      const top = highest(shown, 14), bottom = lowest(shown, 14);
      const k = closes.map((c, i) => (i < 13 || top[i] === bottom[i] ? null : 100 * (c - bottom[i]) / (top[i] - bottom[i])));
      const d = k.map((v, i) => (i < 15 || k.slice(i - 2, i + 1).includes(null) ? null : mean(k.slice(i - 2, i + 1))));
      const series = line(shown, k, "#2962ff", pane, {title: "%K"});
      line(shown, d, "#ff7043", pane, {title: "%D"});
      [80, 20].forEach((price) => series.createPriceLine({price, color: "#787b8666", lineWidth: 1, lineStyle: 2}));
      pane += 1;
    }
    if (on("ATR")) {
      line(shown, wilder(trueRange(shown), 14), "#f5b942", pane, {lastValueVisible: true, title: "ATR 14"});
      pane += 1;
    }
    if (on("ADX")) {
      const found = adx(shown, 14);
      line(shown, found.strength, "#d1d4dc", pane, {title: "ADX"});
      line(shown, found.plus, UP, pane, {title: "+DI"});
      line(shown, found.minus, DOWN, pane, {title: "-DI"});
    }
    drawSaved();
    // The price keeps most of the room when studies add their own panels below it.
    chart.panes().forEach((part, i) => part.setStretchFactor(i ? 1 : 3));
    if (fit) {
      // Show the last two days or so; scroll left for the rest.
      const count = shown.length;
      chart.timeScale().setVisibleLogicalRange({from: Math.max(0, count - 150), to: count + 4});
    } else if (range) {
      chart.timeScale().setVisibleLogicalRange(range);
    }
    legend(shown[shown.length - 1]);
  }

  // Lines the user drew, kept in this browser for each share.
  const kept = () => JSON.parse(localStorage.getItem("lines " + symbol) || '{"flat": [], "slopes": []}');
  const keep = (drawn) => localStorage.setItem("lines " + symbol, JSON.stringify(drawn));

  function drawSaved() {
    const drawn = kept();
    drawn.flat.forEach((price) => main.createPriceLine({price, color: "#2962ff", lineWidth: 1, axisLabelVisible: true}));
    drawn.slopes.forEach(([from, fromPrice, to, toPrice]) => {
      const a = bucket(from, state.frame), b = bucket(to, state.frame);
      if (a === b) return;
      const ends = [{time: a, value: fromPrice}, {time: b, value: toPrice}].sort((x, y) => x.time - y.time);
      const series = chart.addSeries(L.LineSeries, Object.assign({color: "#2962ff", lineWidth: 2}, quiet));
      series.setData(ends);
      extras.push(series);
    });
  }

  function clicked(param) {
    if (!state.tool || !param.point) return;
    const price = main.coordinateToPrice(param.point.y);
    if (price === null) return;
    const drawn = kept();
    if (state.tool === "Level") {
      drawn.flat.push(price);
    } else {
      if (!param.time) return;
      if (!firstPoint) { firstPoint = [param.time, price]; return; }
      drawn.slopes.push([...firstPoint, param.time, price]);
      firstPoint = null;
    }
    keep(drawn);
    render(false);
  }

  function legend(bar) {
    const box = document.getElementById("legend");
    box.textContent = bar ? "O " + bar.open.toFixed(2) + "  H " + bar.high.toFixed(2) + "  L " + bar.low.toFixed(2)
      + "  C " + bar.close.toFixed(2) + "  Vol " + Math.round(bar.volume).toLocaleString() : "";
  }

  function buttons(id, names, isOn, pressed) {
    const box = document.getElementById(id);
    box.replaceChildren();
    names.forEach((name) => {
      const button = document.createElement("button");
      button.textContent = name;
      button.className = isOn(name) ? "on" : "";
      button.onclick = () => { pressed(name); toolbar(); };
      box.appendChild(button);
    });
  }

  function toolbar() {
    buttons("frames", FRAMES.map((f) => f[0]), (n) => FRAMES.find((f) => f[0] === n)[1] === state.frame,
      (n) => { state.frame = FRAMES.find((f) => f[0] === n)[1]; render(true); });
    buttons("types", TYPES, (n) => n === state.type, (n) => { state.type = n; render(false); });
    buttons("studies", STUDIES, (n) => state.studies.has(n), (n) => {
      if (!state.studies.delete(n)) state.studies.add(n);
      render(false);
    });
    buttons("drawing", ["Level", "Trend line", "Clear"], (n) => n === state.tool, (n) => {
      firstPoint = null;
      if (n === "Clear") { keep({flat: [], slopes: []}); state.tool = null; render(false); return; }
      state.tool = state.tool === n ? null : n;
      document.getElementById("chart").className = state.tool ? "drawing" : "";
    });
  }

  function start() {
    chart = L.createChart(document.getElementById("chart"), {
      autoSize: true,
      layout: {background: {type: "solid", color: "#131722"}, textColor: "#787b86", attributionLogo: true,
        panes: {separatorColor: "#262b3a"}},
      grid: {vertLines: {color: "#1d2231"}, horzLines: {color: "#1d2231"}},
      crosshair: {mode: 0},
      rightPriceScale: {borderColor: "#262b3a"},
      timeScale: {timeVisible: true, secondsVisible: false, borderColor: "#262b3a"},
    });
    chart.subscribeClick(clicked);
    chart.subscribeCrosshairMove((param) => {
      const bar = shown.find((b) => b.time === param.time);
      legend(bar || shown[shown.length - 1]);
    });
    toolbar();
  }

  return {
    start,
    // New bars from the computer. `data` is what /api/history answers.
    load(share, data) {
      const changedShare = share !== symbol;
      symbol = share;
      firstPoint = null;
      bars = data.bars.map((b) => ({time: clock(b.time), open: b.open, high: b.high, low: b.low, close: b.close,
        volume: b.volume}));
      ideas = data.signals;
      render(changedShare);
    },
    // A live price. During market hours the newest bar grows until the collector saves it.
    tick(share, price, at) {
      if (share !== symbol || !bars.length) return;
      const now = clock(at), start = bucket(now, 5), last = bars[bars.length - 1];
      if (start < last.time || (start === last.time && !last.growing)) return;
      if (start > last.time) {
        bars.push({time: start, open: price, high: price, low: price, close: price, volume: 0, growing: true});
      } else {
        last.high = Math.max(last.high, price);
        last.low = Math.min(last.low, price);
        last.close = price;
      }
      render(false);
    },
  };
})();
