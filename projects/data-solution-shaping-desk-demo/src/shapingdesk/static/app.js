const $ = (s) => document.querySelector(s);
const form = $("#brief");
const esc = (v) => String(v).replace(/[&<>"]/g, (c) => ({"&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;"}[c]));
const fig = (label, value, cls = "") => `<div class="fig">${label}<b class="${cls}">${esc(value)}</b></div>`;
const list = (items) => `<ul>${items.map((i) => `<li>${esc(i)}</li>`).join("")}</ul>`;
const checked = (name) => [...form.querySelectorAll(`[name=${name}]:checked`)].map((e) => e.value);
const num = (name) => form.elements[name].value === "" ? null : Number(form.elements[name].value);

function payload(full) {
  const body = {rules: checked("rules"), target: num("target")};
  if (!full) return body;
  Object.assign(body, {sources: checked("sources"), destinations: checked("destinations")});
  for (const n of ["records_m", "similar", "engineers", "deadline_weeks", "credit_price"]) body[n] = num(n);
  for (const n of ["freshness", "sensitivity"]) body[n] = form.elements[n].value;
  return body;
}

async function post(url, body, out) {
  $("#error").textContent = "";
  try {
    const res = await fetch(url, {method: "POST", headers: {"Content-Type": "application/json"}, body: JSON.stringify(body)});
    const data = await res.json();
    if (res.ok) return data;
    out.innerHTML = `<p class="bad">${esc(data.error)}: ${esc(Object.entries(data.fields || {}).map(([k, v]) => `${k} (${v})`).join("; "))}</p>`;
  } catch {
    out.innerHTML = '<p class="bad">No answer from the server. Try again.</p>';
  }
  return null;
}

async function runProof() {
  const out = $("#proof");
  out.textContent = "Running…";
  const p = await post("/api/proof", payload(false), out);
  if (!p) return;
  const wrong = p.examples.length
    ? `<h3>Links that are wrong</h3><p class="note">Each row links two different people. The made-up data knows who is who; relatives share phones, names and addresses.</p><table><tr><th>Client record</th><th>Partner record</th></tr>${p.examples.map((e) => `<tr><td>${esc(e.client)}</td><td>${esc(e.partner)}</td></tr>`).join("")}</table>`
    : "<p>No wrong links with these rules.</p>";
  out.innerHTML = `<div class="figs">${fig("Match coverage", p.coverage + " %")}${fig("Precision", p.precision + " %", p.passes ? "ok" : "bad")}${fig("Wrong links", p.wrong_pairs, p.wrong_pairs ? "bad" : "ok")}</div>
    <p class="${p.passes ? "ok" : "bad"}">${p.passes ? "Passes" : "Fails"} the ${esc(p.target)} % precision target.</p>${wrong}
    <details><summary>The SQL that produced these numbers</summary><pre>${esc(p.sql)}</pre><p class="note">Run here on SQLite, with functions Snowflake also has. It has not been run on Snowflake.</p></details>`;
}

async function runPlan(event) {
  event.preventDefault();
  const out = $("#plan");
  out.textContent = "Working…";
  await runProof();
  const r = await post("/api/plan", payload(true), out);
  if (!r) return;
  const c = r.cost;
  out.innerHTML = `<p><span class="badge ${r.verdict === "Ready to propose" ? "ok" : "bad"}">${esc(r.verdict)}</span></p>
    <div class="figs">${fig("Build it as", r.shape)}${fig("Engineer weeks", r.effort_weeks)}${fig("Calendar weeks", r.weeks)}${fig("Snowflake a month", "$" + r.monthly_usd.toLocaleString("en-US"))}</div>
    ${list(r.why)}
    <h3>Architecture</h3><table>${r.architecture.map(([a, b]) => `<tr><td><strong>${esc(a)}</strong></td><td>${esc(b)}</td></tr>`).join("")}</table>
    <h3>Cost assumptions</h3><p>Warehouse ${esc(c.warehouse)}, ${esc(c.runs)} runs a month, ${esc(c.hours)} compute hours, ${esc(c.credits)} credits = $${esc(c.compute_usd)}. Dashboard queries are counted as 60 credits a month when chosen. Storage ${esc(c.storage_tb)} TB kept a year = $${esc(c.storage_usd)}.</p>
    <p class="note">Rules of thumb for a first estimate (4 minutes a source each run, 0.15 million rows per credit-minute, $23 a TB), not a quote.</p>
    <h3>Risks</h3>${r.risks.length ? list(r.risks) : "<p>None found by these rules.</p>"}
    <h3>What to tell the client</h3><p id="summary">${esc(r.summary)}</p>
    <h3>Ask them next</h3>${list(r.questions)}`;
}

const STEPS = [
  ["#s-brief", "Start with the client's ask. Change the data, the refresh or the date and the answer changes."],
  ["#s-proof", "Before promising a match rate, test it. Tick “Same phone number” and see which wrong people get linked."],
  ["#s-plan", "Shape the solution: custom or reusable, weeks against the date, the monthly bill, and plain words for the client."],
];
let step = 0;
function show() {
  document.querySelectorAll(".lit").forEach((e) => e.classList.remove("lit"));
  const [sel, text] = STEPS[step];
  $(sel).classList.add("lit");
  $(sel).scrollIntoView({block: "start"});
  $("#tourtext").textContent = `${step + 1} of ${STEPS.length}. ${text}`;
  $("#tournext").hidden = step === STEPS.length - 1;
}
function endTour() {
  $("#tourbox").hidden = true;
  document.body.classList.remove("touring");
  document.querySelectorAll(".lit").forEach((e) => e.classList.remove("lit"));
}
$("#tour").onclick = () => { step = 0; $("#tourbox").hidden = false; document.body.classList.add("touring"); show(); };
$("#tournext").onclick = () => { step += 1; show(); };
$("#tourend").onclick = endTour;
$("#run-proof").onclick = runProof;
form.onsubmit = runPlan;

fetch("/api/rules").then((r) => r.json()).then((d) => {
  for (const [key, label] of Object.entries(d.rules)) {
    $("#rules").insertAdjacentHTML("beforeend", `<label><input type="checkbox" name="rules" value="${key}" ${d.default.includes(key) ? "checked" : ""}> ${esc(label)}</label>`);
  }
});
