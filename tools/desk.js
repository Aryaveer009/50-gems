// The live desk page. Everything from outside (headlines above all) goes in as text, never as HTML.
"use strict";

const $ = (id) => document.getElementById(id);
const FACES = ["#7e57c2", "#2962ff", "#8d6e63", "#0097a7", "#f9a825", "#5c6bc0", "#26a69a", "#ef5350",
  "#ff7043", "#78909c", "#ec407a"];
let desk = null, live = {quotes: {}, marketOpen: false}, chosen = null, loaded = "";

function add(parent, tag, text, kind) {
  const node = document.createElement(tag);
  if (text !== undefined) node.textContent = text;
  if (kind) node.className = kind;
  parent.appendChild(node);
  return node;
}

function fill(id, rows, draw) {
  const box = $(id);
  box.replaceChildren();
  rows.forEach((row, i) => draw(box, row, i));
}

const way = (n) => (n > 0 ? "up" : n < 0 ? "down" : "");
const signed = (n) => (n > 0 ? "+" : "") + n.toFixed(2) + "%";
const plain = (text) => text.replaceAll("_", " ").toLowerCase();

async function ask(path) {
  const reply = await fetch(path, {cache: "no-store"});
  if (!reply.ok) throw new Error(reply.status);
  return reply.json();
}

// The newest price and the change: from Upstox if there is one, else from the saved bars.
function priceOf(row) {
  const q = live.quotes[row.symbol];
  if (q) return {last: q.last, change: q.prevClose ? (q.last / q.prevClose - 1) * 100 : null};
  return {last: row.last, change: row.changePct};
}

function choose(symbol) {
  chosen = symbol;
  loaded = "";
  showPrices();
  drawChart().catch(() => {});
}

function showPrices() {
  if (!desk) return;
  fill("tape", desk.watch, (box, w) => {
    const p = priceOf(w);
    const node = add(box, "div", undefined, "tick" + (w.symbol === chosen ? " chosen" : ""));
    add(node, "b", w.symbol);
    add(node, "span", p.last === null ? "-" : p.last.toFixed(2));
    add(node, "small", p.change === null ? "" : signed(p.change), way(p.change));
    node.onclick = () => choose(w.symbol);
  });
  fill("watch", desk.watch, (box, w) => {
    const p = priceOf(w);
    const node = add(box, "div", undefined, "row" + (w.symbol === chosen ? " chosen" : ""));
    add(node, "b", w.symbol);
    add(node, "span", p.last === null ? "-" : p.last.toFixed(2));
    add(node, "span", p.change === null ? "" : signed(p.change), way(p.change));
    node.onclick = () => choose(w.symbol);
  });
  const row = desk.watch.find((w) => w.symbol === chosen);
  if (!row) return;
  const p = priceOf(row);
  $("symbol").textContent = chosen;
  $("price").textContent = p.last === null ? "-" : p.last.toFixed(2);
  $("price").className = way(p.change);
  $("change").textContent = p.change === null ? "" : signed(p.change);
  $("change").className = way(p.change);
  $("votes").replaceChildren();
  [["News", row.news], ["Chart", row.chart], ["Group", row.group]].forEach(([name, vote]) => {
    add($("votes"), "span", name + " " + vote, "chip " + (vote === "for" ? "up" : vote === "against" ? "down" : ""));
    $("votes").append(" ");
  });
  $("why").textContent = (desk.day || "") + ". Agents say: " + plain(row.decision)
    + (row.why ? ", " + row.why : "");
}

// The bars are read again only when there is a new one.
async function drawChart() {
  if (!chosen || !desk) return;
  const share = chosen, key = share + desk.when;
  if (key === loaded) return;
  const data = await ask("/api/history?symbol=" + encodeURIComponent(share));
  if (share !== chosen) return;
  DeskChart.load(share, data);
  loaded = key;
  grow();
}

function grow() {
  const q = live.quotes[chosen];
  if (q && live.marketOpen && live.at) DeskChart.tick(chosen, q.last, live.at);
}

// Each agent's own page, at /desk#agent-4 and so on.
async function showAgent() {
  const found = location.hash.match(/^#agent-(\d{1,2})$/);
  $("agentview").className = found ? "open" : "";
  if (!found) return;
  const page = await ask("/api/agent?number=" + found[1]);
  $("agentname").textContent = page.agent;
  $("agentjob").textContent = page.job;
  $("agentnow").textContent = page.now;
  $("agenttable").replaceChildren();
  const table = add($("agenttable"), "table");
  const head = add(table, "tr");
  page.columns.forEach((name) => add(head, "th", name));
  page.rows.forEach((cells) => {
    const row = add(table, "tr");
    cells.forEach((cell) => add(row, "td", cell));
  });
  fill("agentposts", page.posts, post);
  if (!page.posts.length) add($("agentposts"), "div", "Nothing posted under its own name today.", "note");
}

function post(box, f) {
  const node = add(box, "div", undefined, "post");
  add(node, "time", f.time);
  add(node, "span", f.from, "tag " + f.from);
  add(node, "b", f.symbol);
  add(node, "span", f.text, f.mood > 0 ? "up" : f.mood < 0 ? "down" : "");
}

function showDesk() {
  $("supervisor").textContent = "Supervisor: " + (desk.supervisor.status === "ok" ? "all working"
    : desk.supervisor.status === "resting" ? "nothing due right now" : "PROBLEM");
  $("supervisor").className = "pill " + (desk.supervisor.status === "resting" ? "" : desk.supervisor.status);
  $("clean").textContent = "Clean days " + desk.cleanDays + " / " + desk.cleanDaysNeeded;
  $("stop").textContent = desk.stop ? "STOP IS ON" : "EMERGENCY STOP";
  $("stop").disabled = !!desk.stop;

  fill("feed", desk.feed, post);
  if (!desk.feed.length) add($("feed"), "div", "Nothing has been said yet on this day.", "note");
  fill("checks", desk.supervisor.checks, (box, c) => {
    const node = add(box, "div", undefined, "check");
    add(node, "i", undefined, "dot " + c.status);
    add(node, "span", c.name);
    add(node, "span", c.detail);
  });
  fill("agents", desk.agents, (box, a, i) => {
    const space = a.agent.indexOf(" ");
    const node = add(box, "div", undefined, "card");
    add(node, "div", a.agent.slice(space + 1, space + 2), "face").style.background = FACES[i % FACES.length];
    const body = add(node, "div");
    add(body, "b", a.agent.slice(space + 1));
    add(body, "small", a.job);
    add(body, "p", a.now);
    node.onclick = () => { location.hash = "agent-" + (i + 1); };
  });
  const impact = desk.newsImpact;
  $("impact").replaceChildren();
  [["Good-sounding", impact.good], ["Bad-sounding", impact.bad], ["Other", impact.other]].forEach(([name, m]) =>
    add($("impact"), "div", name + ": " + (m.count ? signed(m.averagePct) + " in the next hour, over " + m.count
      : "none measured yet")));
  add($("impact"), "div", "Means little until there are hundreds.");
  $("practice").replaceChildren();
  desk.practice.forEach((line) => add($("practice"), "div", line));
  desk.trades.slice(0, 8).forEach((t) =>
    add($("practice"), "div", t.day + " " + t.share + " " + t["why it ended"] + " " + t["R after costs"] + " R"));
}

// One question of each kind at a time, however slow the answer.
function every(seconds, work) {
  let busy = false;
  const run = async () => {
    if (busy) return;
    busy = true;
    try {
      await work();
    } catch (error) {
      $("updated").textContent = "The desk service is not answering";
      $("updated").className = "pill problem";
    } finally {
      busy = false;
    }
  };
  run();
  setInterval(run, seconds * 1000);
}

$("stop").onclick = async () => {
  if (!confirm("Turn on the emergency stop? No new practice buying, and what is held is sold. "
    + "Only a command typed in the terminal releases it.")) return;
  await fetch("/api/stop", {method: "POST"});
  location.reload();
};

DeskChart.start();
$("close").onclick = () => { history.pushState("", "", location.pathname); showAgent(); };
window.addEventListener("hashchange", () => showAgent().catch(() => {}));

every(10, async () => {
  desk = await ask("/api/desk");
  if (!chosen && desk.watch.length) chosen = desk.watch[0].symbol;
  showDesk();
  showPrices();
  await drawChart();
  await showAgent();
});

every(3, async () => {
  live = await ask("/api/live");
  showPrices();
  grow();
  const off = live.error || !live.marketOpen;
  $("market").textContent = "";
  add($("market"), "i", undefined, "dot " + (off ? "" : "live"));
  $("market").append(live.error ? "No live prices" : live.marketOpen ? "LIVE" : "Market closed");
  $("updated").textContent = live.at ? live.at.slice(11, 19) + " India" : live.error || "";
  $("updated").className = "pill";
});
