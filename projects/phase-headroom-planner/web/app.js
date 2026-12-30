const $ = id => document.getElementById(id);
const NAMES = {transformer: "Transformers (MVA)", generator: "Generators (MW)", ups: "UPS modules (MW)", cdu: "Coolant distribution units, CDUs (MW)", plant: "Heat rejection (MW)", air: "Room air units (MW)"};
let last = null;

function el(tag, text, cls) {
  const e = document.createElement(tag);
  if (text !== undefined) e.textContent = text;
  if (cls) e.className = cls;
  return e;
}

function field(parent, label, key, value) {
  const wrap = el("label", label);
  const input = el("input");
  input.type = "number";
  input.step = "any";
  input.inputMode = "decimal";
  input.dataset.key = key;
  input.value = value;
  input.oninput = stale;
  wrap.append(input);
  parent.append(wrap);
}

function form(plan) {
  $("phase-inputs").replaceChildren();
  plan.phases.forEach((p, i) => field($("phase-inputs"), `Phase ${i + 1} IT MW`, `phases.${i}.it`, p.it));
  plan.phases.forEach((p, i) => field($("phase-inputs"), `Phase ${i + 1} target week`, `phases.${i}.week`, p.week));
  plan.utility.mw.forEach((v, i) => field($("phase-inputs"), `Utility MW, phase ${i + 1}`, `utility.mw.${i}`, v));
  $("systems").replaceChildren();
  for (const [key, name] of Object.entries(NAMES)) {
    const s = plan.systems[key];
    const set = el("fieldset");
    set.append(el("legend", name));
    const top = el("div", undefined, "grid");
    field(top, "Unit size", `systems.${key}.size`, s.size);
    const wrap = el("label", "Redundancy");
    const select = el("select");
    select.dataset.key = `systems.${key}.redundancy`;
    select.append(new Option("N+1"), new Option("2N"));
    select.value = s.redundancy;
    select.onchange = stale;
    wrap.append(select);
    top.append(wrap);
    field(top, "Lead weeks", `systems.${key}.lead`, s.lead);
    const counts = el("div", undefined, "grid");
    s.count.forEach((v, i) => field(counts, `Units, phase ${i + 1}`, `systems.${key}.count.${i}`, v));
    set.append(top, counts);
    $("systems").append(set);
  }
  $("site").replaceChildren();
  for (const [key, label] of [["liquid", "Liquid-cooled share %"], ["rack_kw", "kW per rack"], ["volts", "Rack supply volts"], ["breaker", "Breaker amps"], ["commission", "Install and commission weeks"]])
    field($("site"), label, key, plan[key]);
  field($("site"), "Utility upgrade weeks", "utility.lead", plan.utility.lead);
}

function read() {
  const plan = {phases: [{}, {}, {}], utility: {mw: []}, systems: {}};
  for (const key of Object.keys(NAMES)) plan.systems[key] = {count: []};
  document.querySelectorAll("[data-key]").forEach(input => {
    const path = input.dataset.key.split(".");
    const end = path.pop();
    const target = path.reduce((o, k) => o[k], plan);
    target[end] = input.tagName === "SELECT" ? input.value : input.value.trim() === "" ? null : Number(input.value);
  });
  return plan;
}

async function call(path, body) {
  const response = await fetch(path, body ? {method: "POST", body: JSON.stringify(body)} : undefined);
  const data = await response.json();
  if (!response.ok) throw new Error(data.error);
  return data;
}

function stale() { last = null; $("result").hidden = true; $("error").textContent = ""; $("test-rows").replaceChildren(); $("test-summary").textContent = ""; }

function card(p) {
  const box = el("div", undefined, "card");
  box.append(el("h3", `Phase ${p.phase}: ${p.it} MW, about ${p.racks} racks, week ${p.week}`));
  box.append(el("span", p.short.length ? `Holds ${p.supported} of ${p.it} MW` : "Capacity holds", "tag " + (p.short.length ? "short" : "good")));
  box.append(el("span", p.late ? `${p.late} weeks late` : "Date holds", "tag " + (p.late ? "short" : "good")));
  if (p.short.length) box.append(el("p", `Limit: ${p.limit}.`));
  if (p.late) box.append(el("p", `Earliest week ${p.ready}: ${p.slowest} takes longest.`));
  const detail = el("details");
  detail.append(el("summary", "Every system, with order-by weeks"));
  for (const r of p.rows) {
    const row = el("div", undefined, "sys");
    let text = `${r.name}: ${r.load} ${r.unit} needed, ${r.usable} ${r.unit} ${r.key === "utility" ? "firm" : "left after a failure"}.`;
    if (r.short) text += r.key === "utility" ? ` Add ${r.add} MW of service.` : ` Add ${r.add} unit${r.add > 1 ? "s" : ""}.`;
    if (r.order_by !== null) text += r.order_by < 0 ? ` Should have been ordered ${-r.order_by} weeks ago.` : ` Order by week ${r.order_by}.`;
    const bar = el("div", undefined, "bar");
    const fill = el("i", undefined, r.short ? "over" : "");
    fill.style.width = `${Math.min(100, r.usable ? 100 * r.load / r.usable : r.load ? 100 : 0)}%`;
    bar.append(fill);
    row.append(el("span", text), bar);
    detail.append(row);
  }
  box.append(detail);
  $("cards").append(box);
}

async function run() {
  stale();
  $("run").disabled = true;
  try {
    const plan = read();
    const data = await call("/api/analyse", {plan});
    last = {plan, data};
  } catch (e) {
    $("error").textContent = e.message;
    return;
  } finally {
    $("run").disabled = false;
  }
  $("cards").replaceChildren();
  last.data.phases.forEach(card);
  const r = last.data.rack;
  $("rack-out").textContent = `Each rack draws ${r.amps} A. Each side needs ${r.per_side} circuit${r.per_side > 1 ? "s" : ""} of that breaker (${r.total} per rack), loaded to ${r.load_pct}% when the other side is lost.`;
  $("memo").textContent = last.data.memo;
  $("copy").textContent = "Copy the note";
  $("result").hidden = false;
}

async function test() {
  if (!last) return;
  const sheet = await call("/api/test", {plan: last.plan, phase: Number($("phase").value)});
  $("test-summary").textContent = `Phase ${sheet.phase}: ${sheet.passed} of ${sheet.steps.length} steps keep the load up.`;
  $("test-rows").replaceChildren(...sheet.steps.map((s, i) => {
    const box = el("div", undefined, "card");
    box.append(el("h3", `${i + 1}. ${s.system}`));
    box.append(el("span", s.passed ? "Pass expected" : "Fail expected", "tag " + (s.passed ? "good" : "short")));
    box.append(el("div", `${s.action}. ${s.left} carry the load${s.load_pct === null ? "" : ` at ${s.load_pct}%`}. ${s.expected}.`));
    return box;
  }));
}

async function restore() { stale(); form(await call("/api/sample")); }

$("run").onclick = run;
$("run-test").onclick = test;
$("phase").onchange = () => { $("test-rows").replaceChildren(); $("test-summary").textContent = ""; };
$("reset").onclick = restore;
$("copy").onclick = async () => {
  try { await navigator.clipboard.writeText($("memo").textContent); $("copy").textContent = "Copied"; }
  catch { $("copy").textContent = "Select the text to copy it"; }
};

const steps = [
  ["setup", "This is a made-up three-phase conversion. The numbers are yours to change. Press Next to check it."],
  ["phases", "Each phase shows how much IT load survives one failure, and whether the equipment can arrive in time."],
  ["test", "This is the commissioning test sheet for one phase. Press Run the failure test."],
  ["note", "The same findings in plain words, ready to send to the owner."],
];
let step = 0;
function clearFocus() { document.querySelectorAll(".focus").forEach(e => e.classList.remove("focus")); }
function guide() {
  const [target, text] = steps[step];
  $("tour").hidden = false;
  $("tour-text").textContent = `${step + 1} of ${steps.length}. ${text}`;
  $("tour-next").textContent = step === steps.length - 1 ? "Finish" : "Next";
  clearFocus();
  if ($(target).offsetParent !== null) { $(target).classList.add("focus"); $(target).scrollIntoView({behavior: "smooth", block: "start"}); }
}
function endTour() { $("tour").hidden = true; clearFocus(); }
$("tour-start").onclick = () => { step = 0; guide(); };
$("tour-next").onclick = async () => {
  if (++step >= steps.length) return endTour();
  if (step === 1 && !last) await run();
  if (step > 0 && !last) { step = 0; }
  guide();
};
$("tour-end").onclick = endTour;

restore();
