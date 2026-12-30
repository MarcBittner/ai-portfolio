"use strict";
const $ = (id) => document.getElementById(id);
let data, incidents, last;

function el(tag, text, cls) {
  const node = document.createElement(tag);
  if (text !== undefined) node.textContent = text;
  if (cls) node.className = cls;
  return node;
}

async function api(path, body) {
  const res = await fetch(path, body ? { method: "POST", headers: { "content-type": "application/json" }, body: JSON.stringify(body) } : undefined);
  if (!res.ok) throw new Error(res.status === 422 ? "That input is empty or too long." : "The server did not answer. Try again.");
  return res.json();
}

const fail = (box, err) => box.replaceChildren(el("p", err.message, "problem"));

async function diagnose() {
  const box = $("result");
  if (!$("log").value.trim()) return fail(box, new Error("Paste a log or pick a sample first."));
  try { last = await api("/api/diagnose", { log: $("log").value }); } catch (e) { return fail(box, e); }
  const card = el("div", undefined, "card");
  card.append(el("h3", last.title), el("span", "Side: " + last.side, "tag"));
  Object.entries(last.facts).forEach(([k, v]) => card.append(el("span", k + " " + v, "tag")));
  card.append(el("p", last.means));
  if (last.evidence.length) {
    card.append(el("h3", "Lines it rests on"), el("pre", last.evidence.map((e) => e.line + ": " + e.text).join("\n")));
  }
  card.append(el("h3", "Do next"));
  const list = el("ol");
  last.next.forEach((s) => list.append(el("li", s)));
  card.append(list);
  if (last.also.length) card.append(el("p", "Also in the log: " + last.also.map((a) => a.title).join(", ")));
  const add = el("button", "Add to the handover");
  add.type = "button";
  add.onclick = () => {
    const n = 43 + incidents.filter((i) => i.added).length;
    incidents.push({ added: true, id: "INC-" + n, title: last.title, customer: "from the pasted log", severity: "high", status: "open",
      known: last.evidence.length ? last.evidence[0].text.slice(0, 900) : "", unknown: "", next_step: last.next[0], owner: "", update_by: "" });
    add.disabled = true;
    add.textContent = "Added as INC-" + n;
    renderIncidents();
  };
  card.append(add);
  box.replaceChildren(card);
}

function field(incident, key, label, type, options) {
  const id = incident.id + "-" + key;
  const lab = el("label", label);
  lab.htmlFor = id;
  const input = el(type === "select" ? "select" : type === "area" ? "textarea" : "input");
  input.id = id;
  if (type === "select") options.forEach(([value, text]) => { const o = el("option", text); o.value = value; input.append(o); });
  if (type === "area") { input.rows = 2; input.maxLength = 1000; }
  if (type === "text") input.maxLength = 20;
  input.value = incident[key];
  input.addEventListener("input", () => { incident[key] = input.value; $("note").replaceChildren(); });
  return [lab, input];
}

function renderIncidents() {
  $("note").replaceChildren();
  $("incidents").replaceChildren(...incidents.map((i) => {
    const card = el("div", undefined, "card");
    card.append(el("h3", i.id + " · " + i.title), el("span", i.severity, "tag hot"), el("span", i.customer, "tag"),
      ...field(i, "status", "Status", "select", [["open", "open"], ["mitigated", "mitigated"], ["resolved", "resolved"]]),
      ...field(i, "known", "Known", "area"),
      ...field(i, "unknown", "Not known yet", "area"),
      ...field(i, "next_step", "Next step", "area"),
      ...field(i, "owner", "Owner", "select", [["", "nobody yet"], ["AU", "Australia"], ["EMEA", "EMEA"], ["US", "US"]]),
      ...field(i, "update_by", "Next customer update by (for example 09:00)", "text"));
    return card;
  }));
}

async function writeNote() {
  const box = $("note");
  let out;
  try { out = await api("/api/handover", { day: $("day").value || "2026-03-10", incidents }); } catch (e) { return fail(box, e); }
  $("clocks").textContent = "Shift ends: " + out.clocks.map((c) => c.place + " " + c.time).join(" · ");
  if (!out.ready) {
    box.replaceChildren(el("p", "Not ready to hand over:", "problem"));
    out.problems.forEach((p) => box.append(el("p", p.id + ": " + p.missing.join(", "), "problem")));
    return;
  }
  const copy = el("button", "Copy the note", "quiet");
  copy.type = "button";
  copy.onclick = async () => {
    try { await navigator.clipboard.writeText(out.note); copy.textContent = "Copied"; } catch { copy.textContent = "Select the text and copy it"; }
  };
  box.replaceChildren(el("p", "Ready. " + out.open + " open.", "ok"), el("pre", out.note), copy);
}

function renderPatterns() {
  $("patterns").replaceChildren(...data.patterns.map((p) => {
    const card = el("div", undefined, "card");
    card.append(el("h3", p.title), el("span", p.count + (p.count === 1 ? " ticket" : " tickets"), "tag"), el("span", p.hours + " engineer hours", "tag"),
      el("span", p.side, "tag"));
    if (p.recurring) card.append(el("span", "keeps coming back", "tag hot"), el("p", "Product change to ask for: " + p.fix));
    card.append(el("p", p.tickets.join(", ") + " · " + p.customers.join(", "), "made"));
    return card;
  }));
}

const STEPS = [
  ["triage", "A customer pastes a failed build. Pick a sample or paste your own, then press Find the cause.", () => { pick(Object.keys(data.samples)[0]); diagnose(); }],
  ["result", "You get the likely cause, whose side it is on, the exact lines it rests on and what to run next. When no rule fits, it says so.", null],
  ["handover", "At the end of the day this note goes to the people starting work. INC-42 has no owner yet, so the note is refused.", writeNote],
  ["incidents", "Give INC-42 an owner, a next step and an update time, then write the note again.", null],
  ["repeat", "Tickets with the same cause are counted together. The repeats are what the product team should fix.", null],
];
let step = -1;

function showStep(n) {
  document.querySelectorAll(".spot").forEach((x) => x.classList.remove("spot"));
  step = n;
  const open = n >= 0 && n < STEPS.length;
  $("tour").hidden = !open;
  document.body.classList.toggle("touring", open);
  if (!open) return;
  const [id, text, act] = STEPS[n];
  if (act) act();
  $("tour-text").textContent = n + 1 + " of " + STEPS.length + ". " + text;
  $("tour-next").textContent = n === STEPS.length - 1 ? "Done" : "Next";
  $(id).classList.add("spot");
  $(id).scrollIntoView({ block: "start" });
}

function pick(name) { $("log").value = data.samples[name]; $("result").replaceChildren(); }

function reset() {
  incidents = structuredClone(data.incidents);
  $("log").value = "";
  $("result").replaceChildren();
  $("day").value = "2026-03-10";
  $("clocks").textContent = "";
  showStep(-1);
  renderIncidents();
}

async function init() {
  try { data = await api("/api/start"); } catch (e) { return fail($("result"), e); }
  $("samples").append(...Object.keys(data.samples).map((name) => {
    const b = el("button", name);
    b.type = "button";
    b.onclick = () => { pick(name); diagnose(); };
    return b;
  }));
  renderPatterns();
  reset();
  $("run").onclick = diagnose;
  $("write").onclick = writeNote;
  $("reset").onclick = reset;
  $("tour-start").onclick = () => showStep(0);
  $("tour-next").onclick = () => showStep(step + 1);
  $("tour-close").onclick = () => showStep(-1);
}
init();
