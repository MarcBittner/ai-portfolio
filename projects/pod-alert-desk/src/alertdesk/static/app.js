"use strict";
const $ = (id) => document.getElementById(id);
let data, current, tried;

function el(tag, text, cls) {
  const node = document.createElement(tag);
  if (text !== undefined) node.textContent = text;
  if (cls) node.className = cls;
  return node;
}

async function api(path, body) {
  const res = await fetch(path, body ? { method: "POST", headers: { "content-type": "application/json" }, body: JSON.stringify(body) } : undefined);
  if (!res.ok) throw new Error(res.status === 422 ? "That input is out of range or too long." : "The server did not answer. Try again.");
  return res.json();
}

const fail = (box, err) => box.replaceChildren(el("p", err.message, "problem"));

function table(head, rows) {
  const t = el("table"), top = el("tr");
  head.forEach((h) => top.append(el("th", h)));
  t.append(top);
  rows.forEach((r) => { const tr = el("tr"); r.forEach((c) => tr.append(el("td", String(c)))); t.append(tr); });
  const wrap = el("div", undefined, "scroll");
  wrap.append(t);
  return wrap;
}

function open(alert) {
  current = alert;
  tried = [];
  [...$("alerts").children].forEach((b) => b.setAttribute("aria-pressed", String(b.dataset.id === alert.id)));
  const m = alert.monitor, top = Math.max(...m.readings, m.threshold) || 1;
  const bars = el("div", undefined, "bars");
  bars.setAttribute("role", "img");
  bars.setAttribute("aria-label", "Last readings: " + m.readings.join(", "));
  m.readings.forEach((v) => { const i = el("i", undefined, v > m.threshold ? "over" : ""); i.style.height = (100 * v / top) + "%"; bars.append(i); });
  const card = el("div", undefined, "card");
  card.append(el("h3", alert.id + " · " + alert.title), el("span", alert.service, "tag"), el("span", "since " + alert.started, "tag"),
    el("p", m.name + ": threshold " + m.threshold + m.unit + ", now " + m.readings[m.readings.length - 1] + m.unit), bars,
    el("h3", "Pods"), table(["Pod", "Status", "Restarts", "Last exit"], alert.pods.map((p) => [p.name, p.status, p.restarts, p.last_reason || "-"])),
    el("h3", "Events"), el("pre", alert.events.join("\n") || "none"),
    el("h3", "Log (member ids and card numbers are masked)"), el("pre", alert.logs.join("\n")),
    el("p", "Running " + alert.release.version + ", released " + (alert.release.minutes_ago < 120 ? alert.release.minutes_ago + " minutes" : Math.round(alert.release.minutes_ago / 60) + " hours") + " ago. Before it: " + alert.release.previous + "."));
  $("evidence").replaceChildren(card);
  ["result", "outcome", "note"].forEach((id) => $(id).replaceChildren());
  ["impact", "done", "next"].forEach((id) => { $(id).value = ""; });
}

async function diagnose() {
  const box = $("result");
  let d;
  try { d = await api("/api/alerts/" + current.id + "/diagnosis"); } catch (e) { return fail(box, e); }
  const card = el("div", undefined, "card");
  card.append(el("h3", d.title), el("span", d.severity, "tag hot"), el("span", "acknowledge in " + d.acknowledge_in + " min", "tag"), el("span", "escalate after " + d.escalate_after + " min", "tag"),
    el("p", d.means));
  if (d.evidence.length) card.append(el("h3", "What this rests on"), el("pre", d.evidence.join("\n")));
  card.append(el("p", "Suggested: " + data.actions[d.suggested]));
  box.replaceChildren(card);
}

async function act(action) {
  const box = $("outcome");
  let out;
  try { out = await api("/api/alerts/" + current.id + "/act", { action }); } catch (e) { return fail(box, e); }
  tried.push(action);
  const card = el("div", undefined, "card");
  card.append(el("p", out.action + ": " + out.label, out.result === "fixed" ? "ok" : "problem"), el("p", out.text));
  box.prepend(card);
}

async function write() {
  const box = $("note");
  let out;
  try { out = await api("/api/alerts/" + current.id + "/update", { impact: $("impact").value, done: $("done").value, next_update: $("next").value, actions: tried }); } catch (e) { return fail(box, e); }
  if (!out.ready) {
    const why = [];
    if (out.missing.length) why.push("Missing: " + out.missing.join(", ") + ".");
    if (out.remove.length) why.push("Take out: " + out.remove.join(", ") + ".");
    return box.replaceChildren(el("p", "Not written. " + why.join(" "), "problem"));
  }
  box.replaceChildren(el("h3", "Status update"), el("pre", out.update), el("h3", "Review draft"), el("pre", out.review));
}

async function replay() {
  const box = $("week");
  let out;
  try { out = await api("/api/replay", { threshold: Number($("threshold").value), readings: Number($("readings").value) }); } catch (e) { return fail(box, e); }
  box.replaceChildren(
    el("p", out.pages + " pages: " + out.false + " for nothing, " + out.missed + " real incidents missed.", out.false || out.missed ? "problem" : "ok"),
    table(["Rise", "Real fault", "Paged"], out.rows.map((r) => [r.name, r.real ? "yes" : "no", r.paged ? "yes" : "no"])));
}

const STEPS = [
  ["queue", "Card authorisation errors are up. The graph, pods, events and log are what you would open first.", () => open(data.alerts[0])],
  ["cause", "The desk reads them: a release nine minutes old cannot start. Money is failing, so it is SEV1.", diagnose],
  ["fix", "The quick reflex is a restart. It does not help.", () => act("restart")],
  ["fix", "Rolling back the release fixes it.", () => act("rollback")],
  ["tell", "An update with a card number in it is refused.", () => { $("impact").value = "Card 4111 1111 1111 1111 declined"; $("done").value = ""; $("next").value = ""; return write(); }],
  ["tell", "A complete one is written, with a review draft of what you tried.", () => { $("impact").value = "Some card payments failed from 02:10"; $("done").value = "Rolled back to v213; error rate falling"; $("next").value = "02:45"; return write(); }],
  ["tune", "This monitor pages at every nightly report. Six readings in a row still catches both real faults and nothing else.", () => { $("readings").value = 6; return replay(); }],
  ["queue", "Now try the other four alerts: each has a different cause.", () => {}],
];
let step = 0;

async function show(i) {
  step = i;
  const [id, text, run] = STEPS[i];
  document.querySelectorAll(".spot").forEach((n) => n.classList.remove("spot"));
  $("tour-next").disabled = true;
  await run();
  $(id).classList.add("spot");
  $("tour-text").textContent = (i + 1) + " of " + STEPS.length + ". " + text;
  $("tour-next").textContent = i === STEPS.length - 1 ? "Finish" : "Next";
  $("tour-next").disabled = false;
  const target = { cause: "result", fix: "outcome", tell: "note", tune: "week" }[id];
  ($(target || id)).scrollIntoView({ block: "nearest" });
}

function endTour() {
  $("tour").hidden = true;
  document.body.classList.remove("touring");
  document.querySelectorAll(".spot").forEach((n) => n.classList.remove("spot"));
}

async function start() {
  data = await api("/api/start");
  $("alerts").replaceChildren(...data.alerts.map((a) => {
    const b = el("button", a.id + " " + a.service);
    b.type = "button";
    b.dataset.id = a.id;
    b.onclick = () => open(a);
    return b;
  }));
  $("actions").replaceChildren(...Object.entries(data.actions).map(([key, label]) => {
    const b = el("button", label);
    b.type = "button";
    b.onclick = () => act(key);
    return b;
  }));
  open(data.alerts[0]);
}

$("diagnose").onclick = diagnose;
$("write").onclick = write;
$("replay").onclick = replay;
$("reset").onclick = () => { endTour(); $("threshold").value = 80; $("readings").value = 1; $("week").replaceChildren(); open(data.alerts[0]); };
$("tour-start").onclick = () => { $("reset").onclick(); $("tour").hidden = false; document.body.classList.add("touring"); show(0); };
$("tour-next").onclick = () => (step === STEPS.length - 1 ? endTour() : show(step + 1));
$("tour-close").onclick = endTour;
start().catch((e) => fail($("evidence"), e));
