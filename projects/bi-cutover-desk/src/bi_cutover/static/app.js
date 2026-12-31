const $ = (s) => document.querySelector(s);
const esc = (v) => String(v).replace(/[&<>"']/g, (c) => `&#${c.charCodeAt(0)};`);
const num = (v, money) => (money ? "$" : "") + Number(v).toLocaleString("en-US", { maximumFractionDigits: money ? 2 : 0, minimumFractionDigits: money ? 2 : 0 });
let data, current = "R01";

async function api(path, body) {
  const r = await fetch(path, body ? { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify(body) } : undefined);
  const j = await r.json().catch(() => ({}));
  if (!r.ok) throw new Error(typeof j.detail === "string" ? j.detail : "The request was not accepted.");
  return j;
}

function reportRow(r) {
  return `<li><span class="tag ${r.decision}">${r.decision}</span><b>${esc(r.id)} ${esc(r.name)}</b>
  <small>${esc(r.owner)} · ${r.complexity} · ${esc(r.why)}${r.signed_by ? " · signed off by " + esc(r.signed_by) : ""}</small>
  <details data-id="${r.id}"><summary>Change this decision</summary><form>
  <select aria-label="Decision">${["Rebuild", "Merge", "Retire"].map((d) => `<option${d === r.decision ? " selected" : ""}>${d}</option>`).join("")}</select>
  <input aria-label="Reason" placeholder="Why" maxlength="200"><button>Save</button></form><small class="msg" role="alert"></small></details></li>`;
}

async function load() {
  data = await api("/api/state");
  const c = data.counts;
  $("#totals").innerHTML = [["Rebuild", c.Rebuild], ["Merge", c.Merge], ["Retire", c.Retire], ["Build days", `${data.days} of ${data.days_if_all}`]]
    .map(([k, v]) => `<div><b>${v}</b>${k}</div>`).join("");
  const f = $("#filter").value;
  $("#reports").innerHTML = data.reports.filter((r) => !f || r.decision === f).map(reportRow).join("");
  $("#tabs").innerHTML = data.checked.map((r) => `<button data-id="${r.id}" aria-pressed="${r.id === current}">${r.id} ${r.signed_by ? "✓ signed" : r.differences ? r.differences + " differ" : "matches"}</button>`).join("");
}

function panel(v, note = "") {
  const money = v.metric.money, n = v.differences.length;
  const name = data.checked.find((r) => r.id === v.id).name;
  const selects = Object.entries(v.definition).map(([k, val]) => `<label>${data.options[k].label} <select name="${k}">${Object.entries(data.options[k].values)
    .map(([o, l]) => `<option value="${o}"${o === val ? " selected" : ""}>${l}</option>`).join("")}</select></label>`).join("");
  $("#panel").innerHTML = `<h3>${esc(name)}</h3>
  <form id="definition" class="row">${selects}</form>
  <div class="verdict ${n ? "bad" : "good"}">${n ? `${n} of ${v.cells} figures differ from the old report` : `All ${v.cells} figures match the old report`}
  <small>Totals: old ${num(v.old_total, money)}, rebuilt ${num(v.new_total, money)}</small></div>
  ${v.hint ? `<p>Likely cause. Try <b>${v.hint.text}</b>: ${v.hint.cells_left ? v.hint.cells_left + " would still differ." : "every figure would match."}
  <button id="apply" data-o="${v.hint.option}" data-v="${v.hint.value}">Apply it</button></p>` : ""}
  ${n ? `<div class="scroll"><table><tr><th>Month</th><th>${esc(v.by)}</th><th>Old</th><th>Rebuilt</th><th>Gap</th></tr>
  ${v.differences.map((d) => `<tr><td>${d.month.slice(5)}</td><td>${esc(d.group)}</td><td>${num(d.old, money)}</td><td>${num(d.new, money)}</td><td>${num(d.gap, money)}</td></tr>`).join("")}</table></div>` : ""}
  <form id="signoff" class="row"><input id="signer" aria-label="Signed off by" placeholder="Your name" maxlength="60"><button class="primary">Sign off</button></form>
  <p id="signmsg" role="alert">${v.signed_by ? "Signed off by " + esc(v.signed_by) : esc(note)}</p>
  <details><summary>Rebuilt query (SQL)</summary><pre>${esc(v.sql)}</pre></details>`;
}

const show = async (note) => panel(await api(`/api/validate/${current}`), note);
async function save(change) {
  const body = {};
  document.querySelectorAll("#definition select").forEach((s) => (body[s.name] = s.value));
  const v = await api(`/api/validate/${current}`, { ...body, ...change });
  await load();
  panel(v);
}

$("#filter").onchange = load;
$("#tabs").onclick = (e) => { const b = e.target.closest("button"); if (b) { current = b.dataset.id; load().then(() => show()); } };
$("#panel").addEventListener("change", (e) => { if (e.target.closest("#definition")) save(); });
$("#panel").addEventListener("click", (e) => { if (e.target.id === "apply") save({ [e.target.dataset.o]: e.target.dataset.v }); });
$("#panel").addEventListener("submit", async (e) => {
  e.preventDefault();
  if (e.target.id !== "signoff") return;
  try {
    await api(`/api/signoff/${current}`, { name: $("#signer").value });
    await load();
    await show();
  } catch (err) { $("#signmsg").textContent = err.message; }
});
$("#reports").addEventListener("submit", async (e) => {
  e.preventDefault();
  const d = e.target.closest("details");
  try {
    await api(`/api/reports/${d.dataset.id}/decision`, { decision: e.target.querySelector("select").value, reason: e.target.querySelector("input").value });
    await load();
  } catch (err) { d.querySelector(".msg").textContent = err.message; }
});
$("#ask").onsubmit = async (e) => {
  e.preventDefault();
  try {
    const a = await api("/api/ask", { question: $("#question").value });
    $("#answer").innerHTML = a.answered
      ? `<h3>${esc(a.title)}</h3><ul>${a.rows.map(([g, v]) => `<li><b>${esc(g)}</b>: ${num(v, a.money)}</li>`).join("")}</ul><details><summary>SQL used</summary><pre>${esc(a.sql)}</pre></details>`
      : `<p class="verdict bad">${esc(a.text)}</p>`;
  } catch (err) { $("#answer").textContent = err.message; }
};

const STEPS = [
  ["#assess", "16 old reports are sorted by use and overlap: rebuild, merge into a busier one, or retire. Each shows its reason, and you can change it."],
  ["#check", "Report R01 is rebuilt on the standard definition, then run beside the old query. Figures differ: the old one took the month from the ship date."],
  ["#check", "The likely cause has now been applied. All figures match, so the report can be signed off."],
  ["#check", "Sign-off is recorded. A report with any difference is refused."],
  ["#askbox", "Ask a question in plain words. The answer comes from the same definitions, with its SQL."],
];
let step = -1;
async function go(i) {
  step = i;
  document.querySelectorAll(".lit").forEach((x) => x.classList.remove("lit"));
  if (i < 0 || i >= STEPS.length) { $("#tour").hidden = true; document.body.classList.remove("touring"); return; }
  if (i === 1) { current = "R01"; await api("/api/validate/R01", {}); await load(); await show(); }
  if (i === 2) { await api("/api/validate/R01", { date: "ship" }); await load(); await show(); }
  if (i === 3) { await api("/api/signoff/R01", { name: "Tour visitor" }); await load(); await show(); }
  if (i === 4) $("#ask").requestSubmit();
  const [sel, text] = STEPS[i];
  $("#tour-text").textContent = `${i + 1} of ${STEPS.length}. ${text}`;
  $("#tour-next").textContent = i === STEPS.length - 1 ? "Finish" : "Next";
  $("#tour").hidden = false;
  document.body.classList.add("touring");
  $(sel).classList.add("lit");
  $(sel).scrollIntoView();
}
$("#tour-start").onclick = () => go(0);
$("#tour-next").onclick = () => go(step + 1);
$("#tour-end").onclick = () => go(-1);

load().then(() => show());
