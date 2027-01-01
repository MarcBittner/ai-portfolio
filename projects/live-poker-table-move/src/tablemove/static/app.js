"use strict";
const $ = (id) => document.getElementById(id);
const el = (tag, text, cls) => {
  const node = document.createElement(tag);
  if (text !== undefined) node.textContent = text;
  if (cls) node.className = cls;
  return node;
};
const svg = (tag, attrs, text) => {
  const node = document.createElementNS("http://www.w3.org/2000/svg", tag);
  for (const [name, value] of Object.entries(attrs)) node.setAttribute(name, value);
  if (text !== undefined) node.textContent = text;
  return node;
};
const fmt = (n) => n.toLocaleString("en-US");
const clock = (seconds) => {
  const h = Math.floor(seconds / 3600), m = Math.floor(seconds / 60) % 60;
  return `${h % 12 || 12}:${String(m).padStart(2, "0")}`;
};

let start = null, latest = null, step = 0, turn = 0;

function drawChart(r) {
  const box = $("chart");
  box.replaceChildren();
  const width = Math.max(box.clientWidth, 280), height = width < 500 ? 230 : 270;
  const left = 32, right = 10, top = 30, bottom = 28;
  const values = r.minutes.filter((v) => v !== null);
  const max = Math.max(5, Math.ceil(Math.max(...values)));
  const x = (i) => left + (i / (r.minutes.length - 1)) * (width - left - right);
  const y = (v) => top + (1 - v / max) * (height - top - bottom);
  const atTime = (t) => x((t - r.chart_from) / 60);
  const chart = svg("svg", { viewBox: `0 0 ${width} ${height}`, role: "img",
    "aria-label": `Wait after a click: ${r.wait_before} seconds before the move, ${r.wait_after} after. Limit 2 seconds.` });
  for (let v = 0; v <= max; v += 1) {
    chart.append(svg("line", { x1: left, x2: width - right, y1: y(v), y2: y(v), stroke: v ? "#e1e0d9" : "#c3c2b7" }));
    chart.append(svg("text", { x: left - 6, y: y(v) + 4, "text-anchor": "end", fill: "#898781" }, `${v} s`));
  }
  const every = width < 500 ? 15 * 60 : 5 * 60;
  for (let t = Math.ceil(r.chart_from / every) * every; t <= r.chart_from + (r.minutes.length - 1) * 60; t += every) {
    chart.append(svg("text", { x: atTime(t), y: height - 8, "text-anchor": "middle", fill: "#898781" }, clock(t)));
  }
  chart.append(svg("line", { x1: left, x2: width - right, y1: y(2), y2: y(2), stroke: "#c22f2f", "stroke-width": 1.5, "stroke-dasharray": "6 4" }));
  chart.append(svg("text", { x: width - right, y: y(2) - 6, "text-anchor": "end", fill: "#52514e" }, "2-second limit"));
  const moveX = atTime(r.press);
  chart.append(svg("line", { x1: moveX, x2: moveX, y1: top - 12, y2: height - bottom, stroke: "#52514e", "stroke-width": 1.5 }));
  chart.append(svg("text", { x: moveX + (moveX > width * 0.65 ? -6 : 6), y: top - 10, fill: "#0b0b0b",
    "text-anchor": moveX > width * 0.65 ? "end" : "start", "font-weight": 600 }, `Tables move ${clock(r.press)} PM`));
  let path = "", pen = "M";
  r.minutes.forEach((v, i) => {
    if (v === null) { pen = "M"; return; }
    path += `${pen}${x(i).toFixed(1)},${y(v).toFixed(1)}`;
    pen = "L";
  });
  chart.append(svg("path", { d: path, fill: "none", stroke: "#2a78d6", "stroke-width": 2, "stroke-linejoin": "round" }));
  if (r.choice === "break") {
    chart.append(svg("text", { x: atTime(r.press + 150), y: y(0.5), "text-anchor": "middle", fill: "#52514e" }, "break"));
  }
  const cross = svg("line", { y1: top, y2: height - bottom, stroke: "#898781", visibility: "hidden" });
  const dot = svg("circle", { r: 4, fill: "#2a78d6", stroke: "#fcfcfb", "stroke-width": 2, visibility: "hidden" });
  chart.append(cross, dot);
  const tip = el("div", "", "tip");
  tip.hidden = true;
  const point = (event) => {
    const rect = chart.getBoundingClientRect();
    const px = (event.clientX - rect.left) * (width / rect.width);
    const i = Math.max(0, Math.min(r.minutes.length - 1, Math.round(((px - left) / (width - left - right)) * (r.minutes.length - 1))));
    const v = r.minutes[i];
    cross.setAttribute("x1", x(i)); cross.setAttribute("x2", x(i)); cross.setAttribute("visibility", "visible");
    dot.setAttribute("visibility", v === null ? "hidden" : "visible");
    if (v !== null) { dot.setAttribute("cx", x(i)); dot.setAttribute("cy", y(v)); }
    tip.textContent = `${clock(r.chart_from + i * 60)} PM: ${v === null ? "break, hardly a click" : v + " seconds"}`;
    tip.hidden = false;
    tip.style.top = "36px";
    tip.style.left = `${Math.min(x(i) + 8, width - tip.offsetWidth - 6)}px`;
  };
  chart.addEventListener("pointermove", point);
  chart.addEventListener("pointerdown", point);
  chart.addEventListener("pointerleave", () => { tip.hidden = true; cross.setAttribute("visibility", "hidden"); dot.setAttribute("visibility", "hidden"); });
  box.append(chart, tip);
}

function countRows(r) {
  const rows = [
    ["Chips in play: bought in, and counted", "chips_expected", "chips_counted"],
    ["Hands: numbers given out, and hands found in the log", "hands_numbered", "hands_found"],
    ["Clicks: received at the front door, and written down", "clicks_received", "clicks_written"],
  ];
  $("count").replaceChildren(...rows.map(([label, a, b]) => {
    const tr = el("tr");
    const th = el("th", label);
    th.scope = "row";
    tr.append(th);
    for (const [when, part] of [["Before the move", r.before], ["After it", r.after]]) {
      const td = el("td");
      td.append(el("span", when, "when"), el("span", `${fmt(part[a])} = ${fmt(part[b])}`, part[a] === part[b] ? "ok" : "bad"));
      if (part[a] !== part[b]) td.lastChild.textContent = `${fmt(part[a])} is not ${fmt(part[b])}`;
      tr.append(td);
    }
    return tr;
  }));
  const same = r.after.replayed - r.after.replay_failed;
  let text = `PokerKit, a public poker program, played ${r.after.replayed} hands at the moved tables again from the log: `
    + `${same} end with the same chips on every seat.`;
  if (r.stale_refused) text += ` The old server tried to write ${r.stale_refused} times after losing a table. Each try was refused.`;
  if (r.faults.length) text = `The count failed: ${r.faults.join(", ")}. ` + text;
  $("replayed").textContent = text;
  $("replayed").className = r.faults.length || r.after.replay_failed ? "bad" : "note";
}

function show(r) {
  latest = r;
  $("result").hidden = false;
  $("sentence").textContent = r.sentence;
  $("release").textContent = r.release;
  drawChart(r);
  countRows(r);
  $("leader").replaceChildren(...r.leader.map((line) => el("li", line)));
  $("copied").textContent = "";
}

async function move() {
  const button = $("go"), mine = ++turn;
  button.disabled = true;
  $("status").textContent = "Playing the evening and moving the tables. This takes a few seconds.";
  try {
    const response = await fetch("/api/move", { method: "POST", headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ choice: $("choice").value }) });
    const body = await response.json();
    if (!response.ok) throw new Error(typeof body.detail === "string" ? body.detail : "The move could not run.");
    if (mine !== turn) return;
    $("status").textContent = "";
    show(body);
    $("sentence").scrollIntoView({ behavior: "smooth", block: "start" });
    tourRefresh();
  } catch (error) {
    if (mine === turn) $("status").textContent = `${error.message} Press the button to try again.`;
  } finally {
    button.disabled = false;
  }
}

function trialsTable(saved) {
  const troubles = { none: "Nothing goes wrong", wake: "The old server wakes up late and writes",
    dies: "The new server dies just after taking the table", mid_click: "The click comes in the middle of the move",
    resend: "The answer is lost and the click is sent again" };
  // A list, not an object: an object would put the number keys first.
  const ways = [["move", "This move"], ["30", "Usual way, 30 s wait"], ["120", "Usual way, 2 min wait"]];
  const rows = [];
  const lost = { move: 0, 30: 0, 120: 0 };
  let asGood = true;
  for (const [key, name] of Object.entries(troubles)) {
    const row = saved.rows[key];
    const head = el("tr"), th = el("th", name);
    th.colSpan = 5;
    th.scope = "rowgroup";
    head.append(th);
    rows.push(head);
    for (const [way, label] of ways) {
      const n = row[way];
      lost[way] += n.hands_lost;
      const tr = el("tr", undefined, way === "move" ? "ours" : "");
      tr.append(el("td", label), el("td", String(n.hands_lost)), el("td", String(n.chips_off)),
        el("td", String(n.clicks_wrong)), el("td", `${n.longest_pause} s`));
      rows.push(tr);
    }
    const a = row.move, b = row["120"];
    asGood = asGood && b.clicks_wrong <= a.clicks_wrong && b.chips_off <= a.chips_off && b.longest_pause <= a.longest_pause;
  }
  $("trials").replaceChildren(...rows);
  $("made").textContent = `Counted ${saved.made_at}. Every move starts in the middle of a hand, the hardest moment. `
    + "Players think 4 or 8 seconds on average, with a rare long think.";
  $("honest").textContent = `Hands lost in all 1,000: this move ${lost.move}, the usual way ${lost[30]} with 30 seconds and ${lost[120]} with 2 minutes. `
    + (asGood ? "In chips, clicks and the longest wait, the usual way with 2 minutes is as good in every row. Its weak spot is a long hand."
      : "In some rows the usual way with 2 minutes also does as well on chips, clicks or waiting. Its weak spot is a long hand.");
}

const STEPS = [
  ["go", "1 of 4. Press “Move the tables”. The whole evening is played and counted."],
  ["sentence", "2 of 4. Read the answer, then the line falling under the limit and the count below it."],
  ["choice", "3 of 4. Pick “At the next break” and press the button again. See what waiting costs."],
  ["proof", "4 of 4. Open “How it is checked” for the 1,000 moves beside the usual way."],
];

function tourRefresh() {
  document.querySelectorAll(".spot").forEach((n) => n.classList.remove("spot"));
  $("guide").hidden = !step;
  if (!step) return;
  const [target, text] = STEPS[step - 1];
  $("guide-text").textContent = step === 2 && !latest ? "2 of 4. Press “Move the tables” first; the answer appears below it." : text;
  $(target).classList.add("spot");
  if (step !== 1 && !$(target).closest("[hidden]")) $(target).scrollIntoView({ block: "center" });
  $("guide-next").textContent = step === STEPS.length ? "Finish" : "Next";
}

function reset() {
  turn += 1;
  latest = null;
  step = 0;
  $("result").hidden = true;
  $("proof").open = false;
  $("status").textContent = "";
  if (start) $("choice").value = start.best;
  tourRefresh();
  window.scrollTo(0, 0);
}

$("go").addEventListener("click", move);
$("reset").addEventListener("click", reset);
$("tour").addEventListener("click", () => { step = 1; tourRefresh(); });
$("guide-close").addEventListener("click", () => { step = 0; tourRefresh(); });
$("guide-next").addEventListener("click", () => { step = step === STEPS.length ? 0 : step + 1; tourRefresh(); });
$("copy").addEventListener("click", async () => {
  const text = latest.leader.join("\n");
  try {
    await navigator.clipboard.writeText(text);
    $("copied").textContent = "Copied.";
  } catch {
    const range = document.createRange();
    range.selectNodeContents($("leader"));
    window.getSelection().removeAllRanges();
    window.getSelection().addRange(range);
    $("copied").textContent = "This browser does not allow copying for you. The sentences are selected: copy them now.";
  }
});
window.addEventListener("resize", () => { if (latest) drawChart(latest); });

fetch("/api/start").then((r) => r.json()).then((body) => {
  start = body;
  $("choice").value = body.best;
  $("starts").textContent = `Starts on “${body.names[body.best]}”: in rehearsal it left the fewest clicks waiting over 2 seconds.`;
  $("compare").textContent = body.comparison;
  trialsTable(body.trials);
}).catch(() => { $("status").textContent = "The page could not load its data. Reload to try again."; });
