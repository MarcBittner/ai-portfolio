const $ = (id) => document.getElementById(id);
const REASONS = ["Reefer is plugged in", "No crane free tonight", "Trucker called, will be late", "Yard record is wrong"];
let state;
let shown = null;

const el = (tag, props = {}, ...children) => {
  const node = Object.assign(document.createElement(tag), props);
  node.append(...children.filter((c) => c !== null));
  return node;
};

async function call(path, body) {
  const res = await fetch(path, body === undefined ? undefined
    : { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify(body) });
  const data = await res.json();
  if (!res.ok) throw new Error(typeof data.detail === "string" ? data.detail : "That request was not accepted.");
  return data;
}

async function act(path, body, done) {
  try {
    state = await call(path, body);
    $("message").textContent = done;
  } catch (err) {
    $("message").textContent = err.message;
    state = await call("/api/state");
  }
  render();
}

function stat(label, value) {
  return el("div", {}, el("strong", { textContent: value }), el("span", { textContent: label }));
}

function jobCard(job) {
  const reason = el("select", { ariaLabel: "Reason for skipping" }, ...REASONS.map((r) => el("option", { textContent: r })));
  const moves = job.moves
    ? el("ol", {}, ...job.moves.map((m) => el("li", {}, el("code", { textContent: m.container }), ` ${m.from} → ${m.to}`)))
    : el("p", { className: "warn", textContent: "No safe slot for the boxes on top. Plan this one by hand." });
  return el("article", {},
    el("h3", {}, el("span", { className: "time", textContent: job.pickup }), " ", el("code", { textContent: job.container })),
    el("p", { textContent: `${job.trucker} · at ${job.slot} · ${job.on_top} on top` }),
    moves,
    el("div", { className: "actions" },
      job.moves ? el("button", { className: "primary", textContent: "Accept moves",
        onclick: () => act(`/api/jobs/${job.container}/accept`, {}, `Moves for ${job.container} sent to the night crew.`) }) : null,
      el("button", { textContent: "Show in yard", onclick: () => { shown = job.container; drawYard(); } }),
      reason,
      el("button", { textContent: "Skip", onclick: () => act(`/api/jobs/${job.container}/skip`, { reason: reason.value },
        `Skipped ${job.container}: ${reason.value}.`) })));
}

function drawYard() {
  const job = state.jobs.find((j) => j.container === shown) || state.jobs[0];
  const key = (s) => `${s[0]}-${s[1]}`;
  const from = job ? key(job.stack) : "";
  const to = new Set((job?.moves || []).map((m) => key(m.to_stack)));
  const cells = [];
  for (let row = 1; row <= 4; row++) {
    for (let bay = 1; bay <= 8; bay++) {
      const stack = state.yard.find((s) => s.bay === bay && s.row === row);
      const k = `${bay}-${row}`;
      cells.push(el("div", { className: `cell h${stack.boxes.length}${k === from ? " from" : ""}${to.has(k) ? " to" : ""}`,
        title: `B${String(bay).padStart(2, "0")}-${row}` },
      `${stack.boxes.length}${stack.boxes.some((b) => b.due) ? "•" : ""}`));
    }
  }
  $("map").replaceChildren(...cells);
  if (!job) return $("stacks").replaceChildren();
  const keys = [from, ...to];
  $("stacks").replaceChildren(...keys.map((k) => {
    const [bay, row] = k.split("-").map(Number);
    const stack = state.yard.find((s) => s.bay === bay && s.row === row);
    return el("figure", {},
      stack.boxes.length ? null : el("div", { className: "box" }, "empty slot"),
      ...[...stack.boxes].reverse().map((b) => el("div", { className: b.no === job.container ? "box target" : "box" },
        el("code", { textContent: b.no }), el("span", { textContent: b.due || "no pickup" }))),
      el("figcaption", { textContent: `${k === from ? "Dig out" : "Receives"}: B${String(bay).padStart(2, "0")}-${row}` }));
  }));
}

function renderValue() {
  const o = state.outlook;
  const avoided = o.no_action - o.with_plan;
  const accepted = state.decisions.filter((d) => d.action === "accept").length;
  const minutes = Math.min(30, Math.max(1, Number($("minutes").value) || 4));
  $("verdict").textContent = state.decisions.length
    ? `${accepted} of ${state.decisions.length} recommendations accepted. ${o.night_moves} crane moves tonight avoid ` +
      `${avoided} rehandles with a truck waiting: about ${avoided * minutes} truck-minutes.`
    : "No decisions yet. Accept or skip a job to see what it changes.";
  $("decisions").replaceChildren(...state.decisions.map((d) => el("tr", {},
    el("td", { textContent: d.container_no }), el("td", { textContent: d.pickup_at }),
    el("td", { textContent: d.action === "accept" ? "Accepted" : `Skipped: ${d.reason}` }),
    el("td", { textContent: d.moves }))));
}

function render() {
  const o = state.outlook;
  $("shift").textContent = state.shift;
  $("stats").replaceChildren(
    stat("truck pickups tomorrow", o.appointments),
    stat("rehandles at the gate if nothing moves", o.no_action),
    stat("rehandles left with accepted moves", o.with_plan),
    stat("night moves accepted", o.night_moves));
  $("jobs").replaceChildren(el("h2", { textContent: `${state.jobs.length} jobs, earliest truck first` }),
    ...state.jobs.map(jobCard));
  const r = state.rows;
  $("counts").textContent = `Yard inventory: ${r.containers} of ${r.raw_yard} rows usable. ` +
    `Truck appointments: ${r.appointments} of ${r.raw_appointments} rows usable.`;
  $("quarantine").replaceChildren(...state.quarantine.map((q) => el("tr", {},
    el("td", { textContent: q.source }), el("td", { textContent: q.line }),
    el("td", {}, el("code", { textContent: q.raw })), el("td", { textContent: q.reason }))));
  drawYard();
  renderValue();
  const last = state.jobs.at(-1);
  if (last && !$("rows").value) $("rows").value = `${last.container}, 2026-12-22 06:10, Night Run\nKLPU 12, 7ish, Night Run`;
}

document.querySelectorAll("nav button").forEach((button) => {
  button.onclick = () => {
    document.querySelectorAll("nav button").forEach((b) => b.classList.toggle("on", b === button));
    document.querySelectorAll("main").forEach((m) => { m.hidden = m.id !== button.dataset.tab; });
  };
});
$("reset").onclick = () => { shown = null; $("rows").value = ""; act("/api/reset", {}, "Shift reset."); };
$("load").onclick = () => act("/api/feed", { rows: $("rows").value }, "Rows loaded and the plan recalculated.");
$("minutes").oninput = renderValue;

(async () => {
  state = await call("/api/state");
  render();
  const sql = await call("/api/sql");
  $("sql").textContent = `${sql.yard}\n${sql.appointments}`;
})();
