const $ = (id) => document.getElementById(id);
const esc = (s) => String(s).replace(/[&<>"]/g, (c) => ({"&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;"}[c]));
const n = (x) => Math.round(x).toLocaleString("en-US");
const money = (x) => "$" + n(x);
const pct = (x) => Math.round(x * 100) + "%";
const stat = (value, label) => `<div class="stat"><b>${value}</b><span>${label}</span></div>`;
const table = (head, rows) => `<thead><tr>${head.map((h) => `<th>${h}</th>`).join("")}</tr></thead><tbody>${rows.join("")}</tbody>`;

async function api(path, body) {
  const r = await fetch(path, body ? {method: "POST", headers: {"content-type": "application/json"}, body: JSON.stringify(body)} : undefined);
  if (!r.ok) throw new Error(`Request failed (${r.status})`);
  return r.json();
}

function show(tab) {
  document.querySelectorAll("section").forEach((s) => s.classList.toggle("on", s.id === tab));
  document.querySelectorAll("nav button").forEach((b) => b.classList.toggle("on", b.dataset.tab === tab));
}

async function drawMap() {
  const m = await api(`/api/map/${$("casetype").value}`);
  const slow = [...m.steps].filter((s) => s.key !== "treatment").sort((a, b) => b.days - a.days)[0];
  const wrong = m.steps.filter((s) => s.mismatch).length;
  $("mapsummary").innerHTML = `${m.matters} matters, median ${n(m.cycle_days)} days open. The longest step the firm controls or chases is <b>${esc(slow.name)}</b> (${n(slow.days)} days). <b>${wrong}</b> of ${m.steps.length} steps are usually done by someone other than the office manual says.`;
  $("maptable").innerHTML = table(["Step", "Manual says", "Log shows", "Median days", "Staff hours", "Sent back"], m.steps.map((s) =>
    `<tr><td>${esc(s.name)}</td><td>${esc(s.manual)}</td><td class="${s.mismatch ? "warn" : ""}">${esc(s.actual)} (${pct(s.actual_share)})</td>
     <td class="num">${n(s.days)}<div class="bar" style="width:${Math.max(2, s.day_share * 200)}px"></div></td>
     <td class="num">${s.hours.toFixed(1)}</td><td class="num ${s.sent_back > .3 ? "bad" : ""}">${pct(s.sent_back)}</td></tr>`));
}

let wave = ["records"];
let shares = {};

async function drawPlan() {
  const p = await api("/api/plan", {first_wave: wave, shares});
  const move = (label, a, b, f) => stat(`${f(a)} → ${f(b)}`, label);
  $("effect").innerHTML = move("cases per attorney a year", p.before.cases_per_attorney, p.after.cases_per_attorney, n)
    + move("median days open", p.before.cycle_days, p.after.cycle_days, n)
    + move("revenue per matter", p.before.revenue_per_matter, p.after.revenue_per_matter, money)
    + stat(n(p.hours_saved), `staff hours a year, for ${p.build_weeks} weeks of building`);
  $("plantable").innerHTML = table(["First wave", "Agent", "Share of hours taken over", "Hours a year", "Days cut per matter", "Build weeks", "Hours per build week"], p.agents.map((a, i) =>
    `<tr><td><input type="checkbox" data-wave="${a.key}" aria-label="${esc(a.name)} in first wave" ${a.chosen ? "checked" : ""}></td><td>${i + 1}. ${esc(a.name)}</td>
     <td class="num"><input type="number" min="0" max="90" step="5" data-share="${a.key}" aria-label="${esc(a.name)} share" value="${Math.round(a.share * 100)}">%</td>
     <td class="num">${n(a.hours_saved)}</td><td class="num">${n(a.days_removed)}</td><td class="num">${a.weeks}</td><td class="num">${n(a.hours_per_week_built)}</td></tr>`));
  $("specs").innerHTML = p.agents.filter((a) => a.chosen).map((a) =>
    `<details><summary>Agent spec: ${esc(a.name)}</summary><p><b>Starts when:</b> ${esc(a.trigger)}<br><b>Reads:</b> ${esc(a.reads)}<br><b>Does:</b> ${esc(a.does)}<br><b>A person decides:</b> ${esc(a.approval)}<br><b>Success measure:</b> ${esc(a.measure)}</p></details>`).join("");
}

let samples = {};

function drawFile() {
  const m = samples[$("matter").value];
  $("note").value = m.note;
  $("result").innerHTML = "";
  $("filetable").innerHTML = table(["On file", "Type", "Amount or date"], [
    ...m.documents.map((d) => `<tr><td>${esc(d.provider)}</td><td>${d.kind}</td><td>${d.amount ? money(d.amount) : ""}</td></tr>`),
    ...m.requests.map((r) => `<tr><td>${esc(r.provider)}</td><td>${r.kind} requested</td><td>sent ${r.sent}</td></tr>`)]);
}

async function runAgent() {
  $("run").disabled = true;
  $("result").innerHTML = "<p>Reading the file…</p>";
  try {
    const r = await api("/api/run", {matter: $("matter").value, note: $("note").value});
    const cls = {complete: "good", "not requested": "bad", overdue: "bad", waiting: "warn"};
    $("result").innerHTML = `<p class="lead ${r.ready ? "good" : "bad"}">${r.ready ? "Ready for demand: nothing is missing." : "Not ready for demand."} Bills on file: ${money(r.billed)}.</p>
      <p class="hint">Provider names read by: ${esc(r.source)}.${r.added_by_model.length ? " Only the model found: " + esc(r.added_by_model.join(", ")) + "." : ""}${r.rejected_from_model.length ? " Model suggestions rejected (not a provider named in the note): " + esc(r.rejected_from_model.join(", ")) + "." : ""}</p>
      <div class="scroll"><table>${table(["Provider", "Status", "Still needed", "Days waiting"], r.providers.map((p) =>
        `<tr><td>${esc(p.provider)}</td><td class="${cls[p.status] || ""}">${p.status}</td><td>${p.needed.join(", ")}</td><td>${p.waiting_days ?? ""}</td></tr>`))}</table></div>
      ${r.drafts.length ? `<h3>Drafts for a case manager to send (${r.drafts.length})</h3>` + r.drafts.map((d) => `<pre>${esc(d)}</pre>`).join("") : ""}`;
  } catch (e) {
    $("result").innerHTML = `<p class="bad">${esc(e.message)}. Press Run agent again.</p>`;
  }
  $("run").disabled = false;
}

async function checkFiles() {
  const p = await api("/api/proof");
  $("score").innerHTML = stat(`${p.caught} of ${p.gaps}`, "missing providers caught") + stat(p.missed, "missed") + stat(p.false_alarms, "false alarms")
    + stat(money(p.dollars_caught), `of ${money(p.dollars_left_out)} in bills left out of demands`);
  $("prooftable").innerHTML = table(["File", "Caught", "Missed", "False alarm", "Note"], p.rows.map((r) =>
    `<tr><td class="num">${r.file}</td><td class="good">${esc(r.caught.join(", "))}</td><td class="bad">${esc(r.missed.join(", "))}</td><td class="warn">${esc(r.false_alarm.join(", "))}</td><td>${esc(r.note)}</td></tr>`));
}

async function drawUse() {
  const u = await api("/api/adoption");
  $("usesummary").innerHTML = `Eight weeks after the first wave, <b>${u.using} of ${u.people.length}</b> people use their agent. Weekly runs: ${u.weekly_runs.join(", ")}. A rising total can hide an attorney who has stopped.`;
  $("usetable").innerHTML = table(["Person", "Agent", "Runs, weeks 1 to 8", "Status", "Next action"], u.people.map((p) =>
    `<tr><td>${esc(p.name)}<br><span class="hint">${esc(p.role)}</span></td><td>${esc(p.agent)}</td><td class="num">${p.weeks.join(" ")}</td>
     <td class="${p.status === "Using" ? "good" : "bad"}">${p.status}</td><td>${esc(p.next)}</td></tr>`));
}

async function start() {
  $("tabs").addEventListener("click", (e) => e.target.dataset.tab && show(e.target.dataset.tab));
  $("casetype").addEventListener("change", drawMap);
  $("plantable").addEventListener("change", (e) => {
    const {wave: w, share} = e.target.dataset;
    if (w) wave = e.target.checked ? [...wave, w] : wave.filter((x) => x !== w);
    if (share) shares = {...shares, [share]: Math.min(90, Math.max(0, Number(e.target.value) || 0)) / 100};
    drawPlan();
  });
  $("matter").addEventListener("change", drawFile);
  $("run").addEventListener("click", runAgent);
  $("check").addEventListener("click", checkFiles);
  show("map");
  samples = await api("/api/samples");
  $("matter").innerHTML = Object.entries(samples).map(([k, m]) => `<option value="${k}">${esc(m.title)}</option>`).join("");
  drawFile();
  const b = (await api("/api/plan", {first_wave: []})).before;
  $("stats").innerHTML = stat(n(b.cases_per_attorney), "cases per attorney a year") + stat(n(b.cycle_days), "median days a case is open") + stat(money(b.revenue_per_matter), "fee revenue per matter");
  await Promise.all([drawMap(), drawPlan(), drawUse()]);
}

start();
