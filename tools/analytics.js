"use strict";
// The Analytics page. Text is only ever put in as text, never as HTML: headlines come from outside.

const $ = id => document.getElementById(id);
const ask = async path => {
  const reply = await fetch(path);
  if (!reply.ok) throw new Error((await reply.json()).error || reply.status);
  return reply.json();
};
const make = (tag, text, className) => {
  const node = document.createElement(tag);
  if (text !== undefined) node.textContent = text;
  if (className) node.className = className;
  return node;
};
const percent = (v, signed) => v === null || v === undefined ? "–" : (signed && v > 0 ? "+" : "") + (v * 100).toFixed(1) + "%";
const tone = v => v === null || v === undefined || !v ? "" : v > 0 ? "up" : "down";

const COLUMNS = [
  {key: "symbol", name: "Share", show: r => [r.symbol, ""]},
  {key: "sector", name: "Sector", show: r => [r.sector.length > 22 ? r.sector.slice(0, 21) + "…" : r.sector, "dim"]},
  {key: "month", name: "1 month", show: r => [percent(r.month, true), tone(r.month)]},
  {key: "quarter", name: "3 months", show: r => [percent(r.quarter, true), tone(r.quarter)]},
  {key: "year", name: "1 year", show: r => [percent(r.year, true), tone(r.year)]},
  {key: "swing", name: "Swing", show: r => [percent(r.swing), ""]},
  {key: "fall", name: "Worst fall", show: r => [percent(r.fall), ""]},
  {key: "beta", name: "With Nifty", show: r => [r.beta === null ? "–" : r.beta.toFixed(2), ""]},
  {key: "fromHigh", name: "From year high", show: r => [percent(r.fromHigh), ""]},
  {key: "above200", name: "Above 200-day", show: r => [r.above200 === null ? "–" : r.above200 ? "yes" : "no", r.above200 ? "up" : "dim"]},
  {key: "busy", name: "Volume", show: r => [r.busy === null ? "–" : r.busy.toFixed(1) + "×", ""]},
];
const COLOURS = ["#338ced", "#e76624", "#00a888"];  // checked for colour-blind readers on this background

let data = null, chosen = null, order = {key: "year", down: true};
let chart = null, series = [];

function tiles() {
  const b = data.basket, box = $("tiles");
  box.replaceChildren();
  if (!b) return;
  [["Watch list, held equally", b.shares + " shares"],
   ["Usual swing in a year", percent(b.swing)],
   ["Worst fall in the year", percent(b.fall)],
   ["A bad day (1 in 20)", "-" + percent(b.badDay)],
   ["How much they move together", b.together === null ? "–" : b.together.toFixed(2)],
   ["Moves with the Nifty fund", b.beta === null ? "–" : b.beta.toFixed(2)]].forEach(([label, value]) => {
    const tile = make("div", undefined, "box tile");
    tile.append(make("small", label), make("b", value));
    box.append(tile);
  });
}

function heat(live) {
  const box = $("heat");
  const found = Object.entries(live.quotes).filter(([, q]) => q.prevClose)
    .map(([symbol, q]) => [symbol, q.last / q.prevClose - 1]).sort((a, b) => b[1] - a[1]);
  $("heattitle").textContent = live.marketOpen ? "Today, live" : "The last market day (market closed)";
  box.replaceChildren();
  if (!found.length) { box.append(make("div", "No live prices: " + (live.error || "waiting"), "note")); return; }
  found.forEach(([symbol, move]) => {
    const tile = make("button", undefined, "hot");
    const strength = 0.15 + 0.6 * Math.min(Math.abs(move) / 0.03, 1);
    tile.style.background = move > 0 ? `rgba(38,166,154,${strength})` : `rgba(239,83,80,${strength})`;
    tile.append(make("b", symbol), make("span", percent(move, true)));
    tile.onclick = () => choose(symbol);
    box.append(tile);
  });
}

function table() {
  const text = $("find").value.trim().toUpperCase(), sector = $("sector").value, mine = $("mine").checked;
  const rows = data.shares.filter(r => (!text || r.symbol.includes(text)) && (!sector || r.sector === sector) && (!mine || r.watched));
  rows.sort((a, b) => {
    const x = a[order.key], y = b[order.key];
    if (x === null || y === null) return (x === null) - (y === null);  // the unknown go last
    const by = typeof x === "string" ? x.localeCompare(y) : x - y;
    return order.down ? -by : by;
  });
  $("head").replaceChildren(...COLUMNS.map(c => {
    const cell = make("th", c.name + (order.key === c.key ? (order.down ? " ▾" : " ▴") : ""), order.key === c.key ? "sorted" : "");
    cell.onclick = () => { order = {key: c.key, down: order.key === c.key ? !order.down : typeof data.shares[0][c.key] !== "string"}; table(); };
    return cell;
  }));
  $("rows").replaceChildren(...rows.map(r => {
    const line = make("tr", undefined, r.symbol === chosen ? "chosen" : "");
    COLUMNS.forEach(c => { const [value, look] = c.show(r); line.append(make("td", value, look)); });
    line.onclick = () => choose(r.symbol);
    return line;
  }));
  $("count").textContent = rows.length + " shares";
}

function matrix() {
  const {names, rows} = data.correlation;
  const grid = make("table"), top = make("tr");
  top.append(make("th", ""), ...names.map(n => make("th", n)));
  grid.append(top);
  rows.forEach((row, i) => {
    const line = make("tr");
    line.append(make("th", names[i]));
    row.forEach((v, j) => {
      const cell = make("td", v === null ? "–" : v.toFixed(2));
      const end = v > 0 ? "51,140,237" : "235,98,99";  // blue together, red opposite, grey for no link
      cell.style.background = i === j || v === null ? "#1c2130"
        : `color-mix(in srgb, rgb(${end}) ${Math.round(Math.abs(v) * 80)}%, #2a2e39)`;
      if (i === j) cell.className = "dim";
      cell.title = `${names[i]} and ${names[j]}`;
      line.append(cell);
    });
    grid.append(line);
  });
  $("matrix").replaceChildren(grid);
}

const svg = (tag, attributes, text) => {
  const node = document.createElementNS("http://www.w3.org/2000/svg", tag);
  Object.entries(attributes).forEach(([name, value]) => node.setAttribute(name, value));
  if (text !== undefined) node.textContent = text;
  return node;
};

function rotation() {
  const found = data.rotation, box = $("rotation");
  if (!found.length) { box.replaceChildren(make("div", "Not enough days saved yet", "note")); return; }
  const width = 760, height = 430;
  const reach = axis => Math.max(2, ...found.flatMap(r => r.tail.map(p => Math.abs(p[axis] - 100)))) * 1.15;
  const wide = reach("strength"), tall = reach("momentum");
  const x = v => width / 2 + (v - 100) / wide * (width / 2 - 20);
  const y = v => height / 2 - (v - 100) / tall * (height / 2 - 20);
  const art = svg("svg", {viewBox: `0 0 ${width} ${height}`, role: "img", "aria-label": "Rotation against the Nifty fund"});
  [["Gaining and ahead", width - 8, 16, "end", width / 2, 0, "#26a69a14"],
   ["Ahead but fading", width - 8, height - 8, "end", width / 2, height / 2, "#f5b94212"],
   ["Behind and fading", 8, height - 8, "start", 0, height / 2, "#ef535014"],
   ["Behind but gaining", 8, 16, "start", 0, 0, "#338ced14"]].forEach(([name, tx, ty, anchor, rx, ry, fill]) => {
    art.append(svg("rect", {x: rx, y: ry, width: width / 2, height: height / 2, fill}),
      svg("text", {x: tx, y: ty, "text-anchor": anchor}, name));
  });
  art.append(svg("line", {x1: 0, x2: width, y1: height / 2, y2: height / 2, stroke: "#4a5064"}),
    svg("line", {x1: width / 2, x2: width / 2, y1: 0, y2: height, stroke: "#4a5064"}));
  const labels = [];
  found.forEach(row => {
    const last = row.tail[row.tail.length - 1], px = x(last.strength), py = y(last.momentum);
    const group = svg("g", {style: "cursor:pointer"});
    group.append(svg("title", {}, `${row.symbol}: strength ${last.strength.toFixed(1)}, momentum ${last.momentum.toFixed(1)}`),
      svg("polyline", {points: row.tail.map(p => `${x(p.strength)},${y(p.momentum)}`).join(" "), fill: "none",
        stroke: "#8a8e9b", "stroke-width": 1.5, "stroke-opacity": 0.6}),
      svg("circle", {cx: px, cy: py, r: 5, fill: "#d1d4dc", stroke: "#131722", "stroke-width": 2}));
    let ly = py - 8;
    while (labels.some(([ax, ay]) => Math.abs(ax - px) < 78 && Math.abs(ay - ly) < 12)) ly += 13;
    labels.push([px, ly]);
    const right = px < width - 90;
    group.append(svg("text", {x: right ? px + 8 : px - 8, y: ly, "text-anchor": right ? "start" : "end", class: "name"}, row.symbol));
    if (data.shares.some(s => s.symbol === row.symbol)) group.onclick = () => choose(row.symbol);
    art.append(group);
  });
  box.replaceChildren(art);
}

function parts() {
  const most = Math.max(...data.parts.map(p => p.part), 0);
  $("parts").replaceChildren(...data.parts.map(p => {
    const line = make("div", undefined, "part"), room = make("span"), bar = make("i");
    bar.style.width = Math.max(0, p.part / most * 100) + "%";
    room.append(bar);
    line.append(make("span", p.symbol), room, make("b", (p.part * 100).toFixed(0) + "%"));
    return line;
  }));
}

function riskPanel(body) {
  const r = body.risk;
  const number = v => v === null ? "–" : v.toFixed(2);
  const found = r ? [["Sharpe", number(r.sharpe)], ["Sortino", number(r.sortino)], ["Omega", number(r.omega)],
    ["Beyond the Nifty, a year", percent(r.alpha, true)], ["A bad day (1 in 20)", "-" + percent(r.badDay)],
    ["Average of the worst days", "-" + percent(r.worstDays)], ["Lean (skew)", number(r.skew)],
    ["Fat tails (3 is normal)", number(r.tails)]] : [];
  $("risk").replaceChildren(...found.flatMap(([label, value]) => [make("span", label), make("b", value)]));
  const grid = make("table"), top = make("tr");
  top.append(...["Days", "Now", "Low", "Usual", "High"].map(name => make("th", name)));
  grid.append(top, ...body.cones.map(c => {
    const line = make("tr");
    line.append(make("td", c.days), ...[c.now, c.low, c.usual, c.high].map(v => make("td", percent(v))));
    return line;
  }));
  $("cones").replaceChildren(grid);
}

function legend(lines, at) {
  $("legend").replaceChildren(...lines.map((line, i) => {
    const item = make("span"), mark = make("i");
    mark.style.background = COLOURS[i];
    const point = (at && line.points.find(p => p.time === at)) || line.points[line.points.length - 1];
    item.append(mark, make("span", `${line.name} ${point ? point.value.toFixed(1) : "–"}`));
    return item;
  }), make("span", at || "", "dim"));
}

async function choose(symbol) {
  chosen = symbol;
  table();
  const body = await ask("/api/company?symbol=" + encodeURIComponent(symbol));
  if (chosen !== symbol) return;
  const row = data.shares.find(r => r.symbol === symbol);
  $("who").textContent = symbol + (body.sector ? "  ·  " + body.sector : "");
  if (!chart) {
    chart = LightweightCharts.createChart($("compare"), {autoSize: true,
      layout: {background: {color: "#131722"}, textColor: "#8a8e9b"},
      grid: {vertLines: {color: "#1f2432"}, horzLines: {color: "#1f2432"}},
      rightPriceScale: {borderColor: "#262b3a"}, timeScale: {borderColor: "#262b3a"}});
    series = COLOURS.map(color => chart.addSeries(LightweightCharts.LineSeries,
      {color, lineWidth: 2, priceLineVisible: false, lastValueVisible: false}));
    chart.subscribeCrosshairMove(move => legend(chart.shown, typeof move.time === "string" ? move.time : null));
  }
  chart.shown = body.compare;
  series.forEach((s, i) => s.setData(body.compare[i] ? body.compare[i].points : []));
  chart.timeScale().fitContent();
  legend(body.compare);
  riskPanel(body);

  const f = body.figures, facts = [];
  if (row) facts.push(["1 year", percent(row.year, true)], ["Usual swing", percent(row.swing)],
    ["Worst fall", percent(row.fall)], ["Moves with Nifty", row.beta === null ? "–" : row.beta.toFixed(2)]);
  if (f) {
    Object.entries(f.ratios || {}).forEach(([name, [own, sector]]) => facts.push([name + " (sector)", `${own} (${sector})`]));
    if (f.revenue_change) facts.push(["Revenue change, " + f.period, f.revenue_change]);
    if (f.profit_change) facts.push(["Profit change, " + f.period, f.profit_change]);
    if (f.owes_percent !== undefined) facts.push(["Owed, share of assets", f.owes_percent + "%"]);
  }
  $("facts").replaceChildren(...facts.flatMap(([label, value]) => [make("span", label), make("b", value)]));
  $("headlines").replaceChildren(...body.headlines.map(h => {
    const line = make("div", undefined, "headline");
    line.append(make("time", String(h.date).slice(0, 10)), make("span", h.headline));
    return line;
  }));
}

async function start() {
  try { data = await ask("/api/analytics"); }
  catch (error) { $("period").textContent = "Could not load: " + error.message; return; }
  if (!data.shares.length) { $("period").textContent = "No saved prices yet"; return; }
  $("period").textContent = `${data.recent ? "" : "OLD DATA: "}a year of daily prices to ${data.to}`;
  $("period").className = data.recent ? "pill" : "pill warn";
  $("symbols").replaceChildren(...data.shares.map(r => { const o = make("option"); o.value = r.symbol; return o; }));
  const sectors = [...new Set(data.shares.map(r => r.sector).filter(Boolean))].sort();
  $("sector").replaceChildren(...[""].concat(sectors).map(name => {
    const option = make("option", name || "Every sector");
    option.value = name;
    return option;
  }));
  tiles();
  matrix();
  rotation();
  parts();
  table();
  choose((data.shares.find(r => r.watched) || data.shares[0]).symbol);
}

["find", "sector", "mine"].forEach(id => $(id).addEventListener("input", () => data && table()));
$("command").addEventListener("keydown", event => {
  if (event.key !== "Enter" || !data) return;
  const typed = $("command").value.trim().toUpperCase();
  if (typed === "DESK") { location.href = "/desk"; return; }
  const found = data.shares.find(r => r.symbol === typed) || data.shares.find(r => typed && r.symbol.startsWith(typed));
  if (found) { choose(found.symbol); $("command").value = ""; $("command").blur(); }
});
document.addEventListener("keydown", event => {
  if (event.key === "/" && !["INPUT", "SELECT"].includes(document.activeElement.tagName)) {
    event.preventDefault();
    $("command").focus();
  }
});

async function prices() {
  try { heat(await ask("/api/live")); } catch (error) { heat({quotes: {}, error: error.message}); }
  setTimeout(prices, 3000);
}

start();
prices();
