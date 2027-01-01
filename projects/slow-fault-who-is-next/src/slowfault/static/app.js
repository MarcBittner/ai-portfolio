"use strict";
const $ = (id) => document.getElementById(id);
let week = 1;
let shown = null;

function el(tag, text, attrs) {
  const node = document.createElement(tag);
  if (text !== undefined && text !== null) node.textContent = text;
  for (const [k, v] of Object.entries(attrs || {})) node.setAttribute(k, v);
  return node;
}

function row(cells, labels) {
  const tr = el("tr");
  cells.forEach((c, i) => tr.append(el("td", c, labels ? { "data-label": labels[i] } : null)));
  return tr;
}

async function call(url, body) {
  $("error").hidden = true;
  const options = body ? { method: "POST", headers: { "content-type": "application/json" }, body: JSON.stringify(body) } : {};
  try {
    const answer = await fetch(url, options);
    const data = await answer.json();
    if (!answer.ok) throw new Error(typeof data.detail === "string" ? data.detail : "The request was refused.");
    return data;
  } catch (problem) {
    $("error").textContent = problem.message;
    $("error").hidden = false;
    $("error").scrollIntoView({ block: "center" });
    return null;
  }
}

async function loadInputs() {
  const data = await call(`/api/inputs?week=${week}`);
  if (!data) return;
  $("inputs-line").textContent = `Today is ${data.today}. ${data.customers} customers, ${data.measures.length} measurements per server every hour for ${data.days} days.`;
  $("tickets").replaceChildren(...data.tickets.map((t) => {
    const card = el("article");
    card.append(el("b", `${t.name}: ${t.what}`), el("p", `"${t.text}"`), el("p", `Ticket opened ${t.opened}`, { class: "small" }));
    return card;
  }));
  $("changes-summary").textContent = `${data.changes.length} changes in the last 30 days`;
  $("changes").replaceChildren(...data.changes.map((c) => row([c.when, c.title, c.name, c.by === "customer" ? "the customer" : c.by])));
  $("event").textContent = JSON.stringify(data.event_example, null, 2);
}

const SVG = "http://www.w3.org/2000/svg";
function s(tag, attrs, text) {
  const node = document.createElementNS(SVG, tag);
  for (const [k, v] of Object.entries(attrs)) node.setAttribute(k, v);
  if (text !== undefined) node.textContent = text;
  return node;
}

function draw(data) {
  const box = $("drawing");
  const width = Math.max(300, box.clientWidth);
  const height = width < 500 ? 280 : 380;
  const left = 40, right = 10, top = 26, bottom = 24;
  const total = data.days + data.ahead;
  const x = (day) => left + (day / (total - 1)) * (width - left - right);
  const y = (value) => top + (1 - value / 100) * (height - top - bottom);
  const path = (points) => points.map((p, i) => `${i ? "L" : "M"}${x(p[0]).toFixed(1)},${y(p[1]).toFixed(1)}`).join(" ");
  const svg = s("svg", { viewBox: `0 0 ${width} ${height}`, width, height, role: "img", "aria-label": `${data.what} for each customer that got the change` });
  for (const v of [0, 25, 50, 75, 100]) {
    svg.append(s("line", { x1: left, x2: width - right, y1: y(v), y2: y(v), stroke: v === 100 ? "#c0362c" : "#e3e7ed", "stroke-dasharray": v === 100 ? "6 4" : "0" }));
    svg.append(s("text", { x: left - 6, y: y(v) + 4, "text-anchor": "end" }, `${v}%`));
  }
  svg.append(s("text", { x: left + 2, y: top - 12 }, "limit: new connections dropped"));
  for (const label of data.labels) {
    if (label.day < total) svg.append(s("text", { x: x(label.day), y: height - 6, "text-anchor": "middle" }, label.text));
  }
  for (const [day, text] of [[data.change_day, "update"], [data.days - 1, "today"]]) {
    svg.append(s("line", { x1: x(day), x2: x(day), y1: top, y2: height - bottom, stroke: "#8a95a3", "stroke-dasharray": "2 3" }));
    svg.append(s("text", { x: x(day) + 4, y: height - bottom - 6 }, text));
  }
  for (const line of data.lines) {
    if (!line.low) continue;
    const last = [data.days - 1, line.values[data.days - 1]];
    const high = [last, ...line.high.map((v, i) => [data.days + i, v])];
    const low = [last, ...line.low.map((v, i) => [data.days + i, v])];
    svg.append(s("path", { d: `${path(high)} ${path(low.reverse()).replace("M", "L")} Z`, fill: "#2b6cb0", "fill-opacity": "0.16", stroke: "none" }));
  }
  let mark = 0;
  for (const line of data.lines) {
    const points = line.values.map((v, i) => [i, v]);
    const colour = line.failed ? "#c0362c" : line.low ? "#2b6cb0" : "#9aa5b1";
    const drawn = s("path", { d: path(points), fill: "none", stroke: colour, "stroke-width": line.failed ? 2 : 1.5 });
    drawn.append(s("title", {}, line.name));
    svg.append(drawn);
    if (line.fail_day !== null) {
      mark += 1;
      const cx = x(line.fail_day), cy = y(line.fail_at);
      svg.append(s("path", { d: `M${cx - 5},${cy - 5} l10,10 M${cx + 5},${cy - 5} l-10,10`, stroke: "#c0362c", "stroke-width": 2.5 }));
      svg.append(s("text", { x: cx, y: cy + 20 + (mark % 2) * 2, "text-anchor": "middle", style: "fill:#c0362c;font-weight:700" }, String(mark)));
    }
  }
  box.replaceChildren(svg);
  const failed = data.lines.filter((l) => l.failed).map((l, i) => `${i + 1} ${l.name}`).join(", ");
  $("legend").textContent = `Red: failed (✕): ${failed}. Support then moved each to a spare server, so its line drops. Blue: got the update, not failed yet. Shaded: where the forecast says each blue line will go.`;
}

function runChart(run) {
  const width = Math.max(260, Math.min(520, $("runs").clientWidth || 320));
  const height = 110, left = 42, top = 8, bottom = 18;
  const x = (i) => left + (i / (run.values.length - 1)) * (width - left - 6);
  const y = (v) => top + (1 - v / 100) * (height - top - bottom);
  const svg = s("svg", { viewBox: `0 0 ${width} ${height}`, width, height, role: "img", "aria-label": `List of ${run.name} before and after the repair` });
  for (const v of [0, 100]) {
    svg.append(s("line", { x1: left, x2: width - 6, y1: y(v), y2: y(v), stroke: v ? "#c0362c" : "#e3e7ed" }));
    svg.append(s("text", { x: left - 5, y: y(v) + 4, "text-anchor": "end" }, `${v}%`));
  }
  svg.append(s("line", { x1: x(run.repair_at), x2: x(run.repair_at), y1: top, y2: height - bottom, stroke: "#16202b", "stroke-dasharray": "3 3" }));
  svg.append(s("text", { x: x(run.repair_at), y: height - 4, "text-anchor": "end" }, "repair"));
  svg.append(s("path", { d: run.values.map((v, i) => `${i ? "L" : "M"}${x(i).toFixed(1)},${y(v).toFixed(1)}`).join(" "), fill: "none", stroke: "#1d5fd1", "stroke-width": 2 }));
  return svg;
}

function showRepairs(repairs) {
  const button = $("approve");
  $("runs").replaceChildren(...repairs.runs.map((run) => {
    const div = el("div", null, { class: "run" });
    const verdict = run.fell ? "the line fell, so the next repair opens" : "the line did NOT fall, so the rest stays shut";
    div.append(el("p", `${run.name}, ${run.at}: highest ${run.before}% in the day before, ${run.after}% after. In the simulation, ${verdict}.`));
    div.append(runChart(run));
    return div;
  }));
  const done = repairs.runs.length;
  if (repairs.next) {
    button.textContent = done ? `Approve the next repair: ${repairs.next.name}` : `Approve the first repair: ${repairs.next.name}`;
    button.disabled = false;
    button.dataset.customer = repairs.next.customer;
    $("approve-note").textContent = `${done} of ${repairs.total} approved. Runs on the simulated server of this one customer.`;
  } else {
    button.textContent = repairs.stopped ? "No further repair: the line did not fall" : "All proposed repairs are approved";
    button.disabled = true;
    $("approve-note").textContent = repairs.stopped ? "Someone has to look at that server first." : "Press Reset sample data to start again.";
  }
}

const NAMES = ["Customer", "List full (earliest to latest)", "Repair runs", "What it touches"];

function weekText(line) {
  const list = (rows) => rows.length
    ? `${rows.length} customers fail: ${rows.map((r) => `${r.name} (${r.when}, seen after ${r.seen}, over after ${r.over})`).join("; ")}`
    : "no customer fails";
  const rows = line.with.length === 1 ? list(line.with).replace("customers fail", "customer fails") : list(line.with);
  return `Simulated week, ${line.from} to ${line.to}. Without the tool, ${list(line.without)}. With these repairs approved, ${rows}.`;
}

function show(data) {
  shown = data;
  $("result").hidden = false;
  $("sentence").textContent = data.sentence;
  const against = data.against || [];
  $("against").hidden = !against.length;
  $("against").replaceChildren(...against.map((a) => {
    const card = el("article");
    card.append(el("b", `${a.name}: ${a.what}`), el("p", a.text));
    return card;
  }));
  $("one").hidden = !data.rows;
  if (data.rows) {
    $("drawing-title").textContent = `How full the ${data.drawing.what} is, each customer that got the change (highest of each day)`;
    draw(data.drawing);
    $("choice").value = data.choice;
    $("choice-line").textContent = data.choice_line;
    $("rows").replaceChildren(...data.rows.map((r) => {
      const tr = row([r.name, r.span, r.runs, r.touches], NAMES);
      if (r.refused) tr.lastChild.className = "refused";
      if (r.fails_before) tr.className = "late";
      return tr;
    }));
    showRepairs(data.repairs);
    $("week-line").textContent = weekText(data.week_line);
    $("note").textContent = data.note;
    $("copied").textContent = "";
  }
  $("last").replaceChildren(...data.proof.last.map((l) => el("li", `${l.name}: ${l.by} ${l.by === "the customer itself" ? "" : "made "}"${l.title}" on ${l.date}`)));
  $("checks").replaceChildren(...data.proof.changes.map((c) => row([`${c.title}, ${c.date}${c.named ? " (named)" : ""}`, String(c.reached), c.before, c.bend, c.limit])));
  $("looked").textContent = `${data.proof.measures} measurements were looked at for each of ${data.proof.compared} changes with a comparison group: ${data.proof.looked} looks. The chance figures are corrected for that many looks (Holm). "Left their course" compares the same weekdays before and after, and against customers without the change (Mann-Whitney test).`;
}

async function showCount() {
  const data = await call("/api/count");
  if (!data) return;
  const box = $("count");
  const scroll = el("div", null, { class: "scroll" });
  const table = el("table");
  const head = el("tr");
  for (const h of ["Kind of week (75 each)", "Way", "Wrong cause named", "Right cause named", "Cannot tell", "No shared cause said"]) head.append(el("th", h));
  table.append(head);
  const ways = [["finder", "This page"], ["last_change", "Last change before each failure"], ["common_change", "Change most failed customers share (Fisher)"]];
  for (const kind of data.kinds) {
    ways.forEach(([key, label], i) => {
      const o = kind[key];
      table.append(row([i ? "" : kind.label, label, String(o.wrong), String(o.right), String(o.cannot_tell), String(o.none)]));
    });
  }
  scroll.append(table);
  const f = data.forecast;
  const inside = Math.round((100 * f.inside) / Math.max(1, f.spans));
  const would = Math.round((100 * f.would_fail) / Math.max(1, f.listed));
  const sudden = data.kinds.find((k) => k.kind === "sudden");
  box.replaceChildren(
    el("p", "A wrong name costs most: a team takes back an innocent update while the fault goes on. Three separate causes have no right name; the right answer is that there is no shared cause. Two changes in the same waves have the right answer \"cannot tell\"."),
    scroll,
    el("p", `Where a cause hits at once, the usual "last change" is not far behind: ${sudden.last_change.right} of ${sudden.weeks} against ${sudden.finder.right}.`),
    el("p", `Forecast: in ${inside} of 100 cases the failure fell inside the given span (${f.inside} of ${f.spans}). Of 100 customers listed, ${would} would really have failed within two weeks without repair.`),
    el("p", `Made ${data.made}, seed ${data.seed}. These are made-up weeks, so this shows the method works on this kind of fault, not on a real cloud.`, { class: "small" }));
}

async function look(choice) {
  const data = await call(`/api/result?week=${week}&choice=${choice || "quiet"}`);
  if (data) show(data);
  return data;
}

$("look").addEventListener("click", async () => {
  $("look").disabled = true;
  const data = await look($("choice").value);
  $("look").disabled = false;
  if (data) { $("sentence").focus({ preventScroll: true }); $("sentence").scrollIntoView({ block: "start" }); }
});
$("choice").addEventListener("change", () => look($("choice").value));
$("approve").addEventListener("click", async () => {
  $("approve").disabled = true;
  const data = await call("/api/approve", { week, choice: $("choice").value, customer: $("approve").dataset.customer, yes: true });
  if (data) show(data); else $("approve").disabled = false;
});
$("copy").addEventListener("click", async () => {
  try {
    await navigator.clipboard.writeText($("note").textContent);
    $("copied").textContent = "Copied.";
  } catch {
    const range = document.createRange();
    range.selectNodeContents($("note"));
    getSelection().removeAllRanges();
    getSelection().addRange(range);
    $("copied").textContent = "The note is selected. Copy it with your keyboard or menu.";
  }
});
$("other-week").addEventListener("click", async () => {
  week = week === 1 ? 2 : 1;
  $("other-week").textContent = week === 1 ? "Try a second week with the same page" : "Back to the first week";
  $("choice").value = "quiet";
  $("result").hidden = true;
  await loadInputs();
  scrollTo(0, 0);
});
$("reset").addEventListener("click", async () => {
  if (await call("/api/reset", {})) location.reload();
});
$("count-fold").addEventListener("toggle", () => { if ($("count-fold").open) showCount(); });
addEventListener("resize", () => { if (shown && shown.drawing && !$("result").hidden) draw(shown.drawing); });

const TOUR = [
  ["look", "1 of 4: press \"Look for a shared cause\"."],
  ["choice", "2 of 4: set \"When may the repair run?\" to \"Right now\". One repair is refused."],
  ["approve", "3 of 4: press the Approve button. The line must fall before the next repair opens."],
  ["note-box", "4 of 4: copy the note for the team that owns the update."],
];
let step = -1;
function tour(n) {
  document.querySelectorAll(".here").forEach((e) => e.classList.remove("here"));
  step = n;
  $("tour").hidden = n < 0;
  if (n < 0) return;
  const [id, text] = TOUR[n];
  const ready = n === 0 || (shown && shown.rows);
  $("tour-text").textContent = ready ? text : `${n + 1} of 4: first press "Look for a shared cause" for the first week.`;
  const target = $(ready ? id : "look");
  target.classList.add("here");
  target.scrollIntoView({ block: "center" });
  $("tour-next").textContent = n === TOUR.length - 1 ? "Done" : "Next";
}
$("tour-start").addEventListener("click", () => tour(0));
$("tour-next").addEventListener("click", () => tour(step === TOUR.length - 1 ? -1 : step + 1));
$("tour-close").addEventListener("click", () => tour(-1));

loadInputs();
