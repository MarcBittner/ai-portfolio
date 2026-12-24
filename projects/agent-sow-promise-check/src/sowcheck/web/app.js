"use strict";
const $ = (id) => document.getElementById(id);
const narrow = matchMedia("(max-width: 860px)");
let samples, deal, accepted, result, selected = 0, asked = 0;

// Rebuilding the page between press and release would swallow the click, so answers wait for the release.
let release = () => {}, released = Promise.resolve();
addEventListener("pointerdown", () => { release(); released = new Promise((done) => { release = done; }); }, true);
for (const end of ["pointerup", "pointercancel"]) addEventListener(end, () => setTimeout(() => release()), true);

function el(tag, props = {}, ...children) {
  const node = document.createElement(tag);
  Object.assign(node, props);
  node.append(...children);
  return node;
}
const usd = (n) => "$" + Math.round(n).toLocaleString("en-US");
const copy = (x) => JSON.parse(JSON.stringify(x));

function showError(text) {
  $("error").textContent = text;
  $("error").hidden = !text;
}

async function post(path, body) {
  let res;
  try {
    res = await fetch(path, { method: "POST", headers: { "content-type": "application/json" },
      body: JSON.stringify(body), signal: AbortSignal.timeout(40000) });
  } catch { throw new Error("The server did not answer. Try again."); }
  const data = await res.json().catch(() => ({}));
  if (!res.ok) throw new Error(typeof data.detail === "string" ? data.detail : "The server could not do this. Try again.");
  return data;
}

// Edits live in this browser tab only, so a reload or a phone dropping the page does not lose them.
function remember() {
  try { sessionStorage.setItem("pursuit", JSON.stringify({ sample: $("sample").value, deal })); } catch { /* private mode */ }
}

// Returns true when the pursuit was accepted. A rejected change is undone, so the form never holds bad input.
async function check() {
  const mine = ++asked;
  try {
    const data = await post("/api/check", deal);
    await released;
    if (mine !== asked) return true;
    result = data;
    accepted = copy(deal);
    showError("");
    render();
    remember();
    return true;
  } catch (e) {
    if (mine === asked) {
      if (accepted) { deal = copy(accepted); render(true); }
      showError(`Change not applied. ${e.message}`);
    }
    return false;
  }
}

function worstLine() {
  const i = result.lines.findIndex((l) => l.severity === "blocker");
  return i >= 0 ? i : Math.max(0, result.lines.findIndex((l) => l.severity === "warn"));
}

function renderVerdict() {
  const box = $("verdict"), e = result.estimate;
  const word = { stop: "Do not send", fix: "Fix before sending", ready: "Ready to send" }[result.verdict];
  const n = (count, one) => `${count} ${one}${count === 1 ? "" : "s"}`;
  box.className = `verdict ${result.verdict}`;
  box.replaceChildren(
    el("strong", { textContent: word }),
    el("span", { textContent: n(result.blockers, "blocker") +
      `${result.blockers > result.promise_blockers ? " (1 is the price)" : ""}, ${n(result.warnings, "warning")}` }),
    el("span", { textContent: deal.contract === "split"
      ? `Discovery ${usd(e.discovery_price)} fixed, build capped at ${usd(e.build_cap)}`
      : `Fee ${usd(deal.fee)} against ${usd(e.cost_buffered)} delivery cost` }),
    el("span", { className: "title", textContent: deal.title }),
  );
}

function renderLines() {
  document.querySelector(".cols").append($("detail"));
  const tags = { blocker: "Blocker", warn: "Warning", ok: "No pattern found" };
  $("lines").replaceChildren(...result.lines.map((line, i) => {
    const b = el("button", { className: line.severity, type: "button" },
      el("span", { className: "tag", textContent: tags[line.severity] }), line.text);
    b.setAttribute("aria-pressed", String(i === selected));
    b.onclick = () => { selected = i; renderLines(); renderDetail(); };
    return el("li", {}, b);
  }));
  // On a phone the reason opens under the sentence that was pressed.
  if (narrow.matches && result.lines[selected]) $("lines").children[selected].append($("detail"));
  $("document").replaceChildren(...result.document.map((f) => {
    const add = el("button", { type: "button", textContent: "Add this clause" });
    add.onclick = () => { add.disabled = true; deal.sow = `${deal.sow}\n${f.add}`; check(); };
    return el("div", {}, el("p", {}, el("span", { className: "tag warn", textContent: "Missing" }), f.why),
      el("p", { className: "quote safer", textContent: f.add }), add);
  }));
  $("fixAll").disabled = !result.lines.some((l) => l.rewrite) && !result.document.length;
}

function renderDetail() {
  const line = result.lines[selected];
  const box = $("detail");
  if (!line) {
    box.replaceChildren(el("h2", { textContent: "No sentence to show" }), el("p", { textContent: "The SOW is empty." }));
    return;
  }
  const names = { autonomy: "Autonomy", accuracy: "Accuracy", timeline: "Timeline", guarantee: "Guarantee",
    integration: "Integration", open: "Open scope", price: "Price" };
  const parts = [el("h2", { textContent: line.findings.length ? (line.severity === "blocker" ? "Why delivery cannot keep this" : "Why this is a risk") : "No risk pattern found" }),
    el("p", { className: "quote", textContent: line.text })];
  for (const f of line.findings) {
    parts.push(el("h3", {}, el("span", { className: `tag ${f.severity}`, textContent: names[f.kind] })),
      el("p", { textContent: f.why }));
  }
  if (line.rewrite) {
    const use = el("button", { type: "button", className: "primary", textContent: "Use this wording" });
    use.onclick = () => {
      deal.sow = result.lines.map((l, i) => (i === selected ? line.rewrite : l.text)).join("\n");
      check();
    };
    parts.push(el("h3", { textContent: "Write this instead" }), el("p", { className: "quote safer", textContent: line.rewrite }), use);
  } else {
    parts.push(el("p", { className: "hint", textContent: "The check knows six kinds of promise, and prices that do not match. Read the rest yourself." }));
  }
  box.replaceChildren(...parts);
}

function renderMoney() {
  const e = result.estimate;
  const stat = (value, label) => el("div", { className: "stat" }, el("b", { textContent: value }), el("span", { textContent: label }));
  const margin = result.price < e.cost_buffered ? `-${usd(e.cost_buffered - result.price)}`
    : `${Math.round((1 - e.cost_buffered / result.price) * 100)}%`;
  const split = deal.contract === "split";
  const swap = el("button", { type: "button", textContent: split ? "Back to one fixed fee" : "Split into discovery and capped build" });
  swap.onclick = () => { deal.contract = split ? "fixed" : "split"; check(); };
  $("money").replaceChildren(
    el("div", { className: "stats" },
      stat(`${e.likely_days} / ${e.buffered_days}`, "person-days, likely / with risk buffer"),
      stat(`${e.weeks_likely} / ${e.weeks_buffered}`, "weeks, likely / with risk buffer"),
      stat(usd(e.floor), "lowest fee that keeps the margin"),
      stat(margin, "margin left if the risk buffer is used up"),
      stat(usd(e.value_month), `client time value a month (${e.hours_saved} of ${e.hours_today} hours)`),
      stat(e.payback_months === null ? "none" : `${e.payback_months} months`, "client payback on this price")),
    el("p", { className: "hint", textContent: "Weeks assume the work divides evenly over the team. Client time value counts the "
      + "prototype accuracy where the agent acts alone, 60% of the hours where a person approves and 30% where the agent "
      + `only suggests, at $${deal.hourly_rate ?? 55} an hour. The 60% and 30% are assumptions.` }),
    ...result.money.map((f) => el("p", {}, el("span", { className: `tag ${f.severity}`, textContent: f.severity === "warn" ? "Warning" : "Blocker" }), f.why)),
    el("h3", { textContent: `Contract shape: ${result.shape.name}` }),
    el("p", { textContent: result.shape.why }),
    ...(split || result.shape.name !== "Fixed fee" ? [swap] : []),
  );
  const head = el("tr", {}, ...["Work item", "Days, likely", "Days, with risk buffer", "Phase"].map((t) => el("th", { textContent: t })));
  $("effort").replaceChildren(el("table", {}, head, ...e.rows.map((r) =>
    el("tr", {}, ...[r.item, r.likely, r.buffered, r.phase].map((t) => el("td", { textContent: t }))))));
}

const COLUMNS = [["name", "Step"], ["volume", "Cases a month"], ["minutes", "Minutes each"], ["consequence", "A mistake is"],
  ["access", "System access"], ["labelled", "Labelled cases"], ["spike_accuracy", "Prototype accuracy %"]];
const CHOICES = {
  consequence: { reversible: "Easy to undo", costly: "Costly to fix", irreversible: "Cannot be undone" },
  access: { api: "API", export: "Export only", screen: "Screen only", none: "No access" },
};

const shown = (step, key) => key === "spike_accuracy" ? +(step[key] * 100).toFixed(2) : step[key];

function field(step, key, label) {
  let input;
  const id = step.id;
  if (CHOICES[key]) {
    input = el("select", {}, ...Object.entries(CHOICES[key]).map(([value, textContent]) => el("option", { value, textContent })));
    input.value = step[key];
  } else if (key === "name") {
    input = el("input", { className: "name", value: step.name, maxLength: 80 });
  } else {
    const value = shown(step, key);
    input = el("input", { type: "number", min: 0, step: "any", value });
  }
  input.setAttribute("aria-label", `${label}, ${step.name}`);
  input.dataset.key = key;
  input.onchange = () => {
    const step = deal.steps.find((s) => s.id === id);
    if (key === "name" && step.name !== input.value) step.keywords = []; // the rules then match the new name
    if (CHOICES[key] || key === "name") step[key] = input.value;
    else step[key] = input.value === "" ? null : key === "spike_accuracy" ? input.value / 100 : Number(input.value);
    check();
  };
  return input;
}

function renderSteps(undo) {
  const ids = deal.steps.map((s) => s.id).join(" ");
  if ($("steps").dataset.ids !== ids) {
    $("steps").dataset.ids = ids;
    const head = el("tr", {}, ...COLUMNS.map((c) => el("th", { textContent: c[1] })),
      el("th", { textContent: "Agent may" }), el("th", { textContent: "Because" }), el("th"));
    const cell = (label, className, ...inside) => {
      const td = el("td", { className }, ...inside);
      td.dataset.label = label;
      return td;
    };
    $("steps").replaceChildren(head, ...deal.steps.map((step) => {
      const remove = el("button", { type: "button", textContent: "Remove", disabled: deal.steps.length === 1 });
      remove.setAttribute("aria-label", `Remove ${step.name}`);
      remove.onclick = () => { deal.steps = deal.steps.filter((s) => s.id !== step.id); check(); };
      return el("tr", {}, ...COLUMNS.map(([key, label]) => cell(label, "", field(step, key, label))),
        cell("Agent may", "", el("span")), cell("Because", "why", el("span")), cell("", "", remove));
    }));
  }
  // The fields stay in place, so an answer that arrives while the reader types does not take the focus away.
  deal.steps.forEach((step, i) => {
    const row = $("steps").rows[i + 1], verdict = result.steps.find((s) => s.id === step.id);
    for (const input of row.querySelectorAll("[data-key]")) {
      if (undo || input !== document.activeElement) input.value = shown(step, input.dataset.key);
    }
    const [may, why] = row.querySelectorAll("td > span");
    may.className = `level ${verdict.ceiling}`;
    may.textContent = verdict.label;
    why.textContent = verdict.why.join(" ");
  });
}

function render(undo = false) {
  if (selected >= result.lines.length) selected = 0;
  renderVerdict();
  renderLines();
  renderDetail();
  renderMoney();
  renderSteps(undo);
  const put = (id, value) => { if (undo || $(id) !== document.activeElement) $(id).value = value; };
  for (const key of ["fee", "team", "day_cost"]) put(key, deal[key]);
  put("margin", +(deal.margin * 100).toFixed(2));
  if ($("editor").hidden || !undo) put("sowText", deal.sow);
  $("fee").disabled = $("priceFloor").disabled = deal.contract === "split";
  $("draftOut").replaceChildren();
}

async function load(name, kept) {
  deal = kept || copy(samples[name]);
  $("steps").dataset.ids = "";
  $("sample").value = name;
  $("json").value = "";
  $("editor").hidden = true;
  const good = await check();
  if (good) { selected = worstLine(); render(); }
  return good;
}

async function loadJson(text) {
  let next;
  showJsonError("");
  try { next = JSON.parse(text); } catch { showJsonError("That is not valid JSON. Press Show current as JSON to see the shape it needs."); return; }
  try {
    const data = await post("/api/check", next);
    // Fill the defaults the server applies, so the form has every field.
    deal = { margin: 0.35, hourly_rate: 55, contract: "fixed", ...next, steps: next.steps.map((s) => ({ keywords: [], ...s })) };
    accepted = copy(deal);
    result = data;
    asked++;
    $("steps").dataset.ids = "";
    selected = worstLine();
    showError("");
    render();
    remember();
    scrollTo(0, 0);
  } catch (e) {
    showJsonError(`JSON not loaded. ${e.message}`);
  }
}

function showJsonError(text) {
  $("jsonError").textContent = text;
  $("jsonError").hidden = !text;
}

function readFile(input, then) {
  const file = input.files[0];
  input.value = "";
  if (!file) return;
  if (file.size > 100000) { showError("That file is over 100 KB."); return; }
  file.text().then((text) => text.includes("\0") || text.includes("\ufffd")
    ? showError("That is not a plain text file. Copy the text and paste it under Edit SOW text.") : then(text));
}

$("sample").onchange = () => load($("sample").value);
$("reset").onclick = () => load($("sample").value);
$("fixAll").onclick = async () => { deal.sow = result.fixed_sow; if (await check()) { selected = 0; render(); } };
$("editSow").onclick = () => {
  $("editor").hidden = !$("editor").hidden;
  if (!$("editor").hidden) { $("sowText").value = deal.sow; $("sowText").focus(); }
};
$("copySow").onclick = () => navigator.clipboard.writeText(deal.sow).then(
  () => { $("copySow").textContent = "Copied"; setTimeout(() => { $("copySow").textContent = "Copy SOW text"; }, 1500); },
  () => showError("The browser blocked copying. Use Edit SOW text and copy from the box."));
$("checkSow").onclick = async () => { deal.sow = $("sowText").value; if (await check()) { selected = worstLine(); render(); } };
$("sowFile").onchange = () => readFile($("sowFile"), (t) => { $("sowText").value = t; $("checkSow").click(); });
for (const key of ["fee", "team", "day_cost", "margin"]) {
  $(key).onchange = () => {
    const v = $(key).value === "" ? null : Number($(key).value);
    deal[key] = key === "margin" && v !== null ? v / 100 : v;
    check();
  };
}
$("priceFloor").onclick = () => { deal.fee = result.estimate.floor; check(); };
$("addStep").onclick = async () => {
  let n = 1;
  while (deal.steps.some((s) => s.id === `new${n}`)) n++;
  deal.steps.push({ id: `new${n}`, name: `New step ${n}`, volume: 100, minutes: 5, consequence: "costly",
    access: "api", labelled: 0, spike_accuracy: 0.9, keywords: [] });
  await check();
};
$("showJson").onclick = () => { $("json").value = JSON.stringify(deal, null, 2); };
$("loadJson").onclick = () => loadJson($("json").value);
$("jsonFile").onchange = () => readFile($("jsonFile"), (t) => { $("json").value = t; loadJson(t); });
$("draft").onclick = async () => {
  $("draft").disabled = true;
  $("draftOut").replaceChildren(el("p", { textContent: "Drafting..." }));
  const facts = asked;
  try {
    const d = await post("/api/draft", deal);
    if (facts !== asked) throw new Error("The facts changed while the draft was written. Press Draft scope section again.");
    const use = el("button", { type: "button", textContent: "Use as SOW text" });
    use.onclick = async () => { deal.sow = d.text; if (await check()) { selected = 0; render(); scrollTo(0, 0); } };
    $("draftOut").replaceChildren(
      el("p", {}, el("b", { textContent: d.by_model ? `Written by a model: ${d.source}` : d.source })),
      el("p", { className: "hint", textContent: d.checked }),
      el("p", { className: "quote safer", textContent: d.text }), use);
  } catch (e) {
    $("draftOut").replaceChildren(el("p", { className: "error", textContent: e.message }));
  }
  $("draft").disabled = false;
};

narrow.onchange = () => { if (result) { renderLines(); renderDetail(); } };

async function start() {
  try {
    const res = await fetch("/api/samples", { signal: AbortSignal.timeout(40000) });
    if (!res.ok) throw new Error();
    samples = await res.json();
  } catch { showError("The server did not answer. Reload the page."); return; }
  let kept;
  try { kept = JSON.parse(sessionStorage.getItem("pursuit")); } catch { /* start from the sample */ }
  if (kept && samples[kept.sample] && await load(kept.sample, kept.deal)) return;
  load("utility");
}
start();
