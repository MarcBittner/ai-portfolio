"use strict";
const $ = (id) => document.getElementById(id);
let state = null;
let chosen = null;      // the waiting change picked from the list
let open = null;        // the undo preview on screen
let tourClosed = false;
let busy = false;
const TOLD = { yes: "its change was approved", no: "its change was refused", undone: "its change was undone" };

function el(tag, attrs, ...children) {
  const node = document.createElement(tag);
  for (const [key, value] of Object.entries(attrs || {})) {
    if (key.startsWith("on")) node.addEventListener(key.slice(2), value);
    else if (value !== false) node.setAttribute(key, value === true ? "" : value);
  }
  node.append(...children.filter((child) => child !== null && child !== false));
  return node;
}

async function call(path, body) {
  if (busy) return null;
  busy = true;
  try {
    const response = await fetch("/api/" + path, body === undefined ? {} : {
      method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify(body),
    });
    const data = await response.json();
    if (data.state) state = data.state;
    showError(data.error);
    return data;
  } catch {
    showError("The server did not answer. Nothing may have changed; reload the page to see.");
    return null;
  } finally {
    busy = false;
    if (state) render();
  }
}

function showError(text) {
  $("error").textContent = text || "";
  $("error").hidden = !text;
}

async function act(path, body) {
  open = null;
  const data = await call(path, body);
  if (data && !data.error) {
    chosen = null;
    render();
    const target = path === "approve" || path === "refuse" || path === "undo" ? $("result") : null;
    if (target && !target.hidden) target.scrollIntoView({ block: "nearest" });
  }
}

const quillfen = (key) => state.waiting.find((c) => c.company === "Quillfen Freight" && c.key === key);
const inLog = (kind, key) => state.log.some((l) => l.kind === kind && (l.title || "").startsWith("Quillfen Freight, " + key));

function tourStep() {
  if (inLog("undo", "industry")) return 4;
  if (inLog("yes", "on the spring mailing")) return inLog("yes", "industry") ? 3 : 0;
  if (inLog("yes", "industry")) return quillfen("mailing") ? 2 : 0;
  return quillfen("industry") ? 1 : 0;
}

function renderTour() {
  const box = $("tour");
  const step = tourStep();
  box.hidden = tourClosed;
  const text = {
    0: "You left the tour’s path. Press “Reset sample data” at the bottom to start it again.",
    1: "Tour 1 of 4: press “Yes, change the record”.",
    2: state.payments.imported
      ? "Tour 2 of 4: now say yes to putting Quillfen Freight on the mailing."
      : "Tour 2 of 4: this change needs payments. Press “Fetch the missing payments”, then say yes.",
    3: "Tour 3 of 4: in the Log, press “Undo” on the industry change and see what was built on it.",
    4: "Tour 4 of 4: that is the whole idea. Approval, a log, and an undo that shows what it touches.",
  }[step];
  box.replaceChildren(text, step === 4 ? el("button", { class: "quiet", onclick: () => { tourClosed = true; render(); } }, "Close tour") : "");
}

function shown() {
  const step = tourStep();
  const guided = step === 1 ? quillfen("industry") : step === 2 ? quillfen("mailing") : null;
  return state.waiting.find((c) => c.id === chosen) || guided
    || state.waiting.find((c) => c.state === "ready") || state.waiting[0];
}

function renderCard() {
  const change = shown();
  const card = $("card");
  if (!change) {
    card.replaceChildren(el("p", {}, "Every change has been decided. The log below shows each one."));
    return;
  }
  const blocked = change.blockers.length > 0;
  const reason = el("select", { "aria-label": "Reason for no" },
    ...Object.entries(state.reasons).map(([key, text]) => el("option", { value: key }, text)));
  card.replaceChildren(
    el("h3", {}, `${change.agent} (an AI helper) asks: ${change.company}`),
    el("div", { class: "diff" }, `${change.field}:`, el("span", { class: "was" }, change.before), "→",
      el("span", { class: "new" }, change.after)),
    el("p", {}, change.why),
    el("p", { class: "source" }, `From: ${change.source_text}`),
    el("div", { class: "actions" },
      el("button", { disabled: blocked, onclick: () => act("approve", { id: change.id }) }, "Yes, change the record")),
    ...change.blockers.map((text) => el("p", { class: "flag" }, text)),
    el("div", { class: "actions" },
      el("button", { class: "quiet", onclick: () => act("refuse", { id: change.id, reason: reason.value }) }, "No, because"),
      reason),
  );
}

function renderResult() {
  const box = $("result");
  const r = state.result;
  box.hidden = !r;
  if (!r) return;
  const head = { yes: "Done. The record changed.", no: "Nothing changed.", undone: "Undone." }[r.status];
  box.replaceChildren(
    el("h3", {}, head),
    el("p", {}, `${r.company}, ${r.field.toLowerCase()} now reads “${r.now}”. Both agents read it at once: `
      + r.agents.map((a) => `${a.name.toLowerCase()} “${a.reads}”`).join(", ") + "."),
    ...r.agents.filter((a) => a.name === r.asker && a.told).map((a) => el("p", {},
      `The ${a.name.toLowerCase()} is told ${TOLD[a.told.decision]}. ${a.told.reason}`)),
  );
}

function renderPayments() {
  const p = state.payments;
  $("payments").replaceChildren(p.imported
    ? el("p", { class: "small" }, `Payments last came in ${p.last_ran}.`)
    : el("div", { class: "warn" },
      el("p", {}, `A “customer” is a company that paid in the last ${state.definition.months} months. The import of payments stopped on ${p.last_ran.split(",")[0]} (a pretend date), so edits that depend on that wait${shown() && !shown().blockers.some((b) => b.includes("needs payments")) ? " (not the one above)" : ""}.`),
      el("button", { class: "quiet", onclick: () => act("import", {}) }, "Fetch the missing payments")));
}

function renderQueue() {
  $("queue-title").textContent = `All waiting changes (${state.waiting.length})`;
  const words = { ready: "ready for your yes", waits: "has to wait", gone: "no longer holds" };
  const current = shown();
  $("queue").replaceChildren(...state.waiting.map((c) => el("li", {},
    el("span", {}, c.title),
    el("b", { class: "chip " + c.state }, words[c.state]),
    el("button", {
      class: "quiet", disabled: c === current,
      onclick: () => { chosen = c.id; render(); $("card").scrollIntoView({ block: "nearest" }); },
    }, c === current ? "Shown above" : "Show"))));
}

async function preview(id) {
  const data = await call("undo/preview", { id });
  open = data && !data.error ? data.preview : null;
  render();
}

function undoBox(p) {
  const list = (items) => el("ul", {}, ...items.map((item) => el("li", {}, item.text)));
  const send = (also) => act("undo", { id: p.id, also, version: p.version });
  const parts = [el("p", {}, p.stays === null
    ? `${p.company}, ${p.field.toLowerCase()} goes back from “${p.now}” to “${p.then}”. Nothing else in the record moves.`
    : `${p.company}, ${p.field.toLowerCase()} was changed again later. It keeps today’s value “${p.stays}” unless you take that back too.`)];
  if (p.later.length) parts.push(el("b", {}, "Changed again later:"), list(p.later));
  if (p.built_on.length) {
    parts.push(el("b", {}, "Built on this change:"), list(p.built_on));
  }
  const alone = p.stays !== null ? `Undo this one, keep “${p.stays}”` : p.also.length ? "Undo only this one" : "Undo it";
  parts.push(el("div", { class: "actions" },
    p.also.length ? el("button", { onclick: () => send(p.also) }, `Undo all ${p.also.length + 1}`) : null,
    el("button", { class: p.also.length ? "quiet" : "", onclick: () => send([]) }, alone),
    el("button", { class: "quiet", onclick: () => { open = null; render(); } }, "Cancel")));
  return el("div", { class: "box" }, ...parts);
}

function renderLog() {
  if (!state.log.length) {
    $("log").replaceChildren(el("li", {}, "Nothing yet. Each yes, no and undo gets one line here."));
    return;
  }
  $("log").replaceChildren(...state.log.map((line) => el("li", {},
    el("span", {}, `${line.step}. ${line.text}`),
    line.undo ? el("button", { class: "quiet", onclick: () => preview(line.proposal) }, "Undo") : null,
    ...line.broken.map((text) => el("div", { class: "flag" }, `Its reason no longer holds: ${text}.`)),
    open && line.undo && open.id === line.proposal && open.version === state.version ? undoBox(open) : null)));
}

function renderMeaning() {
  const d = state.definition;
  $("months").replaceChildren(...d.options.map((n) => el("option", { value: n, selected: n === d.months }, `${n} months`)));
  $("file").textContent = "customer.json\n" + d.file;
  $("answers").replaceChildren(...d.answers.map((a) => el("div", { class: "box" },
    el("h3", {}, a.name), el("p", {}, `${a.customers} of ${a.companies}`))));
}

function renderCompanies() {
  $("today").textContent = `Sample day: ${state.today}.`;
  $("companies").replaceChildren(...state.companies.map((c) => el("tr", {},
    ...[c.name, c.industry, c.owner, c.status, c.mailing, c.last_paid, c.customer ? "yes" : "no"].map((v) => el("td", {}, v)))));
}

function render() {
  renderTour();
  renderResult();
  renderCard();
  renderPayments();
  renderQueue();
  renderLog();
  renderMeaning();
  renderCompanies();
}

$("months").addEventListener("change", (event) => act("definition", { months: Number(event.target.value) }));
$("reset").addEventListener("click", async () => {
  tourClosed = false;
  await act("reset", {});
  window.scrollTo(0, 0);
});
call("state");
