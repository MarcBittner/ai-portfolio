"use strict";
const $ = (id) => document.getElementById(id);
let samples, deal, accepted, result, selected = 0, asked = 0;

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
  const res = await fetch(path, { method: "POST", headers: { "content-type": "application/json" }, body: JSON.stringify(body) });
  const data = await res.json().catch(() => ({}));
  if (!res.ok) throw new Error(data.detail || `The server answered ${res.status}`);
  return data;
}

// Returns true when the pursuit was accepted. A rejected change is undone, so the form never holds bad input.
async function check() {
  const mine = ++asked;
  try {
    const data = await post("/api/check", deal);
    if (mine !== asked) return true;
    result = data;
    accepted = copy(deal);
    showError("");
    render();
    return true;
  } catch (e) {
    if (mine === asked) {
      deal = copy(accepted);
      render();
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
    el("span", { textContent: `${n(result.blockers, "blocker")}, ${n(result.warnings, "warning")}` }),
    el("span", { textContent: deal.contract === "split"
      ? `Discovery ${usd(e.discovery_price)} fixed, build capped at ${usd(e.build_cap)}`
      : `Fee ${usd(deal.fee)} against ${usd(e.cost_p80)} delivery cost (80% safe)` }),
    el("span", { textContent: deal.title }),
  );
}

function renderLines() {
  const tags = { blocker: "Blocker", warn: "Warning", ok: "No pattern found" };
  $("lines").replaceChildren(...result.lines.map((line, i) => {
    const b = el("button", { className: line.severity, type: "button" },
      el("span", { className: "tag", textContent: tags[line.severity] }), line.text);
    b.setAttribute("aria-pressed", String(i === selected));
    b.onclick = () => { selected = i; renderLines(); renderDetail(); };
    return el("li", {}, b);
  }));
  $("document").replaceChildren(...result.document.map((f) => {
    const add = el("button", { type: "button", textContent: "Add this clause" });
    add.onclick = () => { deal.sow = `${deal.sow}\n${f.add}`; check(); };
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
    integration: "Integration", open: "Open scope" };
  const parts = [el("h2", { textContent: line.findings.length ? "Why delivery cannot keep this" : "No risk pattern found" }),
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
    parts.push(el("p", { className: "hint", textContent: "The check looks for six kinds of promise. Read the rest yourself." }));
  }
  box.replaceChildren(...parts);
}

function renderMoney() {
  const e = result.estimate;
  const stat = (value, label) => el("div", { className: "stat" }, el("b", { textContent: value }), el("span", { textContent: label }));
  const margin = result.price < e.cost_p80 ? `loses ${usd(e.cost_p80 - result.price)}`
    : `${Math.round((1 - e.cost_p80 / result.price) * 100)}%`;
  const split = deal.contract === "split";
  const swap = el("button", { type: "button", textContent: split ? "Back to one fixed fee" : "Split into discovery and capped build" });
  swap.onclick = () => { deal.contract = split ? "fixed" : "split"; check(); };
  $("money").replaceChildren(
    el("div", { className: "stats" },
      stat(`${e.p50_days} / ${e.p80_days}`, "person-days, even odds / 80% safe"),
      stat(`${e.weeks_p50} / ${e.weeks_p80}`, "weeks, even odds / 80% safe"),
      stat(usd(e.floor), "lowest fee that keeps the margin"),
      stat(margin, "margin at this price if work runs to 80%"),
      stat(usd(e.value_month), `client time value a month (${e.hours_saved} of ${e.hours_today} hours)`),
      stat(e.payback_months === null ? "never" : `${e.payback_months} months`, "client payback on this price")),
    ...result.money.map((f) => el("p", {}, el("span", { className: `tag ${f.severity}`, textContent: f.severity === "warn" ? "Warning" : "Blocker" }), f.why)),
    el("h3", { textContent: `Contract shape: ${result.shape.name}` }),
    el("p", { textContent: result.shape.why }),
    ...(split || result.shape.name !== "Fixed fee" ? [swap] : []),
  );
  const head = el("tr", {}, ...["Work item", "Days (even odds)", "Days (80% safe)", "Phase"].map((t) => el("th", { textContent: t })));
  $("effort").replaceChildren(el("table", {}, head, ...e.rows.map((r) =>
    el("tr", {}, ...[r.item, r.p50, r.p80, r.phase].map((t) => el("td", { textContent: t }))))));
}

const COLUMNS = [["name", "Step"], ["volume", "Cases a month"], ["minutes", "Minutes each"], ["consequence", "A mistake is"],
  ["access", "System access"], ["labelled", "Labelled cases"], ["spike_accuracy", "Prototype accuracy %"]];
const CHOICES = { consequence: ["reversible", "costly", "irreversible"], access: ["api", "export", "screen", "none"] };

function field(step, key, label) {
  let input;
  if (CHOICES[key]) {
    input = el("select", {}, ...CHOICES[key].map((c) => el("option", { value: c, textContent: c })));
    input.value = step[key];
  } else if (key === "name") {
    input = el("input", { className: "name", value: step.name, maxLength: 80 });
  } else {
    const value = key === "spike_accuracy" ? +(step[key] * 100).toFixed(2) : step[key];
    input = el("input", { type: "number", min: 0, step: "any", value });
  }
  input.setAttribute("aria-label", `${label}, ${step.name}`);
  input.onchange = () => {
    if (CHOICES[key] || key === "name") step[key] = input.value;
    else step[key] = input.value === "" ? null : key === "spike_accuracy" ? input.value / 100 : Number(input.value);
    check();
  };
  return input;
}

function renderSteps() {
  const head = el("tr", {}, ...COLUMNS.map((c) => el("th", { textContent: c[1] })),
    el("th", { textContent: "Agent may" }), el("th", { textContent: "Because" }), el("th"));
  const rows = deal.steps.map((step, i) => {
    const verdict = result.steps.find((s) => s.id === step.id);
    const remove = el("button", { type: "button", textContent: "Remove", disabled: deal.steps.length === 1 });
    remove.onclick = () => { deal.steps.splice(i, 1); check(); };
    return el("tr", {}, ...COLUMNS.map(([key, label]) => el("td", {}, field(step, key, label))),
      el("td", {}, el("span", { className: `level ${verdict ? verdict.ceiling : ""}`, textContent: verdict ? verdict.label : "" })),
      el("td", { className: "why", textContent: verdict ? verdict.why.join(" ") : "" }),
      el("td", {}, remove));
  });
  $("steps").replaceChildren(head, ...rows);
}

function render() {
  if (selected >= result.lines.length) selected = 0;
  renderVerdict();
  renderLines();
  renderDetail();
  renderMoney();
  renderSteps();
  for (const key of ["fee", "team", "day_cost"]) $(key).value = deal[key];
  $("fee").disabled = $("priceFloor").disabled = deal.contract === "split";
  $("margin").value = +(deal.margin * 100).toFixed(2);
  $("sowText").value = deal.sow;
  $("draftOut").replaceChildren();
}

async function load(name) {
  deal = copy(samples[name]);
  $("sample").value = name;
  $("json").value = "";
  $("editor").hidden = true;
  if (await check()) { selected = worstLine(); render(); }
}

async function loadJson(text) {
  let next;
  try { next = JSON.parse(text); } catch (e) { showError(`That is not valid JSON: ${e.message}`); return; }
  const before = deal;
  deal = next;
  try {
    const data = await post("/api/check", next);
    // Fill the defaults the server applies, so the form has every field.
    deal = { margin: 0.35, hourly_rate: 55, contract: "fixed", ...next, steps: next.steps.map((s) => ({ keywords: [], ...s })) };
    accepted = copy(deal);
    result = data;
    asked++;
    selected = worstLine();
    showError("");
    render();
  } catch (e) {
    deal = before;
    showError(`JSON not loaded. ${e.message}`);
  }
}

function readFile(input, then) {
  const file = input.files[0];
  input.value = "";
  if (!file) return;
  if (file.size > 100000) { showError("That file is over 100 KB."); return; }
  file.text().then(then);
}

$("sample").onchange = () => load($("sample").value);
$("reset").onclick = () => load($("sample").value);
$("fixAll").onclick = async () => { deal.sow = result.fixed_sow; if (await check()) { selected = 0; render(); } };
$("editSow").onclick = () => { $("editor").hidden = !$("editor").hidden; };
$("copySow").onclick = () => navigator.clipboard.writeText(deal.sow).then(
  () => { $("copySow").textContent = "Copied"; setTimeout(() => { $("copySow").textContent = "Copy SOW text"; }, 1500); },
  () => showError("The browser blocked copying. Use Edit SOW text and copy from the box."));
$("checkSow").onclick = async () => { deal.sow = $("sowText").value; if (await check()) { selected = worstLine(); render(); } };
$("sowFile").onchange = () => readFile($("sowFile"), (t) => { $("sowText").value = t.slice(0, 6000); $("checkSow").click(); });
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
  try {
    const d = await post("/api/draft", deal);
    const use = el("button", { type: "button", textContent: "Use as SOW text" });
    use.onclick = async () => { deal.sow = d.text; if (await check()) { selected = 0; render(); } };
    $("draftOut").replaceChildren(
      el("p", {}, el("b", { textContent: d.by_model ? `Written by a model: ${d.source}` : d.source })),
      el("p", { className: "hint", textContent: d.checked }),
      el("p", { className: "quote safer", textContent: d.text }), use);
  } catch (e) {
    $("draftOut").replaceChildren(el("p", { className: "error", textContent: e.message }));
  }
  $("draft").disabled = false;
};

fetch("/api/samples").then((r) => r.json()).then((s) => { samples = s; load("utility"); })
  .catch(() => showError("The server did not answer. Reload the page."));
