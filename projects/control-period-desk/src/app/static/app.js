"use strict";
let S, open = new Set(), openExc = new Set();
const $ = (id) => document.getElementById(id);
const el = (tag, props = {}, ...kids) => {
  const n = document.createElement(tag);
  for (const [k, v] of Object.entries(props)) k in n && k !== "list" ? (n[k] = v) : n.setAttribute(k, v);
  n.append(...kids.filter((k) => k !== null && k !== false && k !== undefined));
  return n;
};
const nice = (s) => new Date(s + "T00:00:00Z").toLocaleDateString("en-US", { month: "short", day: "numeric", timeZone: "UTC" });
const say = (t) => { $("msg").textContent = t; $("msg").hidden = !t; };

async function api(path, body) {
  try {
    const r = await fetch(path, body === undefined ? {} : { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify(body) });
    const j = await r.json();
    if (!r.ok) { say(j.error || "That did not work."); return false; }
    S = j; render(); return true;
  } catch { say("No answer from the server. Check the connection and try again."); return false; }
}

function strip(days) {
  const svg = document.createElementNS("http://www.w3.org/2000/svg", "svg");
  svg.setAttribute("class", "strip"); svg.setAttribute("viewBox", `0 0 ${days.length} 10`); svg.setAttribute("preserveAspectRatio", "none");
  svg.setAttribute("role", "img"); svg.setAttribute("aria-label", `${[...days].filter((d) => d === "1").length} failing days of ${days.length}`);
  for (const m of days.matchAll(/1+/g)) {
    const r = document.createElementNS(svg.namespaceURI, "rect");
    r.setAttribute("x", m.index); r.setAttribute("width", m[0].length); r.setAttribute("height", 10); r.setAttribute("fill", "#c62828");
    svg.append(r);
  }
  return svg;
}

const rowView = (r) => el("dl", { className: "row" }, ...Object.entries(r).flatMap(([k, v]) => [el("dt", {}, k), el("dd", {}, v === null ? "(empty)" : String(v))]));

function decisionText(d) {
  if (!d) return "No owner yet";
  return d.kind === "accept" ? `Risk accepted until ${d.until}: ${d.note}` : `Owner: ${d.owner}, due ${d.until}${d.note ? ". " + d.note : ""}`;
}

function exception(c, e) {
  const id = c.id + "|" + e.key;
  const box = el("div", { className: "exc" });
  const when = e.end_day ? `${nice(e.start)} to ${nice(e.end_day)}` : `${nice(e.start)} to today`;
  box.append(
    el("div", {}, el("b", {}, e.subject)),
    el("div", {}, e.detail),
    el("div", {}, el("span", { className: "tag " + (e.end_day ? "warn" : "bad") }, e.end_day ? "Ended, stays on record" : "Failing today"),
      el("span", { className: "tag" }, `${when} · ${e.days} failing days`), e.fix_recorded && !e.end_day && el("span", { className: "tag warn" }, "Fix recorded. Run the test again.")),
    el("div", { className: "muted" }, decisionText(e.decision)),
  );
  const toggle = el("button", { type: "button" }, openExc.has(id) ? "Hide rows" : "Open: rows and decision");
  toggle.setAttribute("aria-expanded", openExc.has(id));
  toggle.onclick = () => { openExc.has(id) ? openExc.delete(id) : openExc.add(id); render(); };
  const actions = el("div", { className: "actions" }, toggle);
  if (!e.end_day && !e.fix_recorded) actions.append(el("button", { type: "button", className: "fix", onclick: async () => {
    if (await api("/api/fix", { control: c.id, key: e.key })) say("Fix recorded in your copy. The result changes when you run the test again.");
  } }, c.fix_label));
  box.append(actions);
  if (!openExc.has(id)) return box;
  box.append(el("h3", {}, "Rows that caused it"), ...e.rows.map(rowView));
  if (!e.rows.length) box.append(el("p", {}, "No row exists, and that is the fault."));
  const kind = el("select", {}, el("option", { value: "own" }, "Give it an owner"), el("option", { value: "accept" }, "Accept the risk"));
  const owner = el("input", { maxLength: 60, placeholder: "Platform lead" });
  const note = el("input", { maxLength: 300, placeholder: "What stops it happening again" });
  const until = el("input", { type: "date", value: "2026-12-14", min: S.period.today });
  const ownerLabel = el("label", {}, "Owner", owner), noteText = el("span", {}, "Remedy (optional)"), untilText = el("span", {}, "Due date");
  kind.onchange = () => {
    const a = kind.value === "accept";
    ownerLabel.hidden = a; noteText.textContent = a ? "Reason" : "Remedy (optional)"; untilText.textContent = a ? "Accepted until" : "Due date";
    note.placeholder = a ? "Why this is acceptable for now" : "What stops it happening again";
  };
  const form = el("form", {}, el("label", {}, "Decision", kind), ownerLabel, el("label", {}, noteText, note), el("label", {}, untilText, until),
    el("button", { className: "primary" }, "Save decision"));
  form.onsubmit = async (ev) => {
    ev.preventDefault();
    if (!until.value) return say("Choose a date.");
    if (await api("/api/decide", { control: c.id, key: e.key, kind: kind.value, owner: owner.value, note: note.value, until: until.value })) say("Decision saved.");
  };
  box.append(el("h3", {}, "Decision"), form);
  return box;
}

function control(c) {
  const state = c.open_now ? ["bad", `Failing today: ${c.open_now}`] : c.exceptions.length ? ["warn", "Passes today, period has exceptions"] : ["ok", "Held the whole period"];
  const head = el("button", { className: "head", type: "button" },
    el("div", {}, el("b", {}, `${c.id} · ${c.name}`)),
    el("div", {}, el("span", { className: "tag " + state[0] }, state[1]), c.exceptions.length ? el("span", { className: "tag" }, `${c.exceptions.length} exception(s) · ${c.failed_days} days`) : null,
      el("span", { className: "tag" }, "SOC 2 " + c.soc2), el("span", { className: "tag" }, "ISO " + c.iso)),
    strip(c.days),
    el("div", { className: "months" }, ...["Jun", "Jul", "Aug", "Sep", "Oct", "Nov"].map((m) => el("span", {}, m))));
  head.setAttribute("aria-expanded", open.has(c.id));
  head.onclick = () => { open.has(c.id) ? open.delete(c.id) : open.add(c.id); render(); };
  const card = el("article", { className: "card", id: "c-" + c.id }, head);
  if (!open.has(c.id)) return card;
  const pending = c.exceptions.some((e) => e.fix_recorded && !e.end_day);
  card.append(el("p", {}, "Test: " + c.rule), el("p", { className: "muted" }, `Why it matters: ${c.risk} Population: ${c.population} rows, all tested. Test runs: ${c.runs}.`),
    el("div", { className: "actions" }, el("button", { type: "button", className: "run" + (pending ? " primary" : ""), onclick: async () => {
      if (await api("/api/run", { control: c.id })) {
        const now = S.controls.find((x) => x.id === c.id);
        say(`${c.id} run again: ${now.open_now ? now.open_now + " failing today" : "passes today"}; ${now.exceptions.length} exception(s) on the period's record.`);
      }
    } }, "Run the test again")),
    ...c.exceptions.map((e) => exception(c, e)));
  return card;
}

function friction(f) {
  const max = Math.max(1, ...f.months.map((m) => m.median || 0));
  return el("article", { className: "card" },
    el("h2", {}, f.kind[0].toUpperCase() + f.kind.slice(1) + "s"),
    el("p", {}, `${f.asked} asked, ${f.answered} answered. Median ${f.median} days, 90th percentile ${f.p90} days, ${f.over_target} over the ${f.target} day target, ${f.open.length} waiting now.`),
    el("h3", {}, "Median days to answer, by month asked"),
    el("div", { className: "bars" }, ...f.months.map((m) => el("div", {}, String(m.median ?? "-"), el("i", { style: `height:${((m.median || 0) / max) * 55}px` }), nice(m.month + "-01").split(" ")[0]))),
    el("h3", {}, "Slowest answered"), ...f.slowest.map((r) => el("div", {}, `${r.id} · ${r.team} · ${r.subject}: ${r.days} days (asked ${nice(r.opened)})`)),
    el("h3", {}, "Waiting now"), ...(f.open.length ? f.open.map((r) => el("div", {}, `${r.id} · ${r.team} · ${r.subject}: ${r.days} days so far`)) : [el("div", {}, "None.")]));
}

function render() {
  const s = S.summary;
  $("period").textContent = `Period tested: ${nice(S.period.start)} to ${nice(S.period.end)}, 2026. In this sample, today is ${nice(S.period.today)}.`;
  $("tiles").replaceChildren(...[[s.clean + " of " + s.controls, "held every day"], [s.failing_today, "controls failing today"], [s.exceptions, "exceptions on record"], [s.undecided, "without owner or acceptance"]]
    .map(([n, t]) => el("div", { className: "tile" }, el("b", {}, String(n)), t)));
  const y = window.scrollY;
  $("controls").replaceChildren(...S.controls.map(control));
  $("friction").replaceChildren(...S.friction.map(friction));
  window.scrollTo(0, y);
}

function tab(name) {
  for (const b of document.querySelectorAll("[role=tab]")) b.setAttribute("aria-selected", b.dataset.tab === name);
  for (const id of ["controls", "friction", "downloads"]) $(id).hidden = id !== name;
}
for (const b of document.querySelectorAll("[role=tab]")) b.onclick = () => tab(b.dataset.tab);

const KEY = "CHG-01";
const show = (sel) => document.querySelector(sel)?.scrollIntoView({ block: "start" });
const TOUR = [
  ["Each bar is six months. Red days are days a control did not work. Some of these failures are over, but the auditor still sees them.", () => { tab("controls"); show("#tiles"); }],
  ["Leavers: one person kept a cloud key for 19 days. These are the rows that show it.", () => { tab("controls"); open = new Set(["IAM-01"]); openExc = new Set(["IAM-01|E103"]); render(); show("#c-IAM-01"); }],
  ["Change management: merges without another person's approval. Open one, then give it an owner or accept the risk with a reason and an end date.", () => { tab("controls"); open = new Set([KEY]); openExc = new Set([KEY + "|PR-1041"]); render(); show("#c-" + KEY); }],
  ["Incident exercise: press Close the follow-up today on the open item, then Run the test again. It passes today and both exceptions stay on the record.", () => { tab("controls"); open = new Set(["IR-01"]); openExc = new Set(); render(); show("#c-IR-01"); }],
  ["Friction for engineers, counted from the same data: how long security reviews and exception requests took.", () => { tab("friction"); show("nav"); }],
  ["Take it away: the evidence pack for the auditor and one page for the board, both built from your copy.", () => { tab("downloads"); show("nav"); }],
];
let step = 0;
function tour(i) {
  step = i;
  if (i < 0 || i >= TOUR.length) { $("tour").hidden = true; document.body.classList.remove("touring"); return; }
  document.body.classList.add("touring"); $("tour").hidden = false;
  $("tourText").textContent = `${i + 1} of ${TOUR.length}. ${TOUR[i][0]}`;
  $("tourNext").textContent = i === TOUR.length - 1 ? "Done" : "Next";
  say(""); TOUR[i][1]();
}
$("tourStart").onclick = () => S && tour(0);
$("tourNext").onclick = () => tour(step + 1);
$("tourEnd").onclick = () => tour(-1);
$("reset").onclick = async () => { open = new Set(); openExc = new Set(); if (await api("/api/reset", {})) say("Your copy is back to the start."); };
api("/api/state");
