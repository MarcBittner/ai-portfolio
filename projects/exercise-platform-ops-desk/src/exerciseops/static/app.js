const $ = (id) => document.getElementById(id);
const esc = (v) => String(v ?? "").replace(/[&<>"']/g, (c) => `&#${c.charCodeAt(0)};`);
const day = (v) => new Date(v).toLocaleDateString("en-GB", { day: "numeric", month: "short" });
const usd = (v) => `USD ${v.toLocaleString("en-US")}`;
const mark = (ok, yes, no) => `<span class="${ok ? "ok" : "no"}">${esc(ok ? yes : no)}</span>`;
const btn = (label, act, id, extra = "") => `<button type="button" data-act="${act}" data-id="${esc(id)}" ${extra}>${label}</button>`;
const table = (head, rows) =>
  `<div class="scroll"><table><thead><tr>${head.map((h) => `<th>${h}</th>`).join("")}</tr></thead><tbody>${rows
    .map((r) => `<tr>${r.map((c) => `<td>${c}</td>`).join("")}</tr>`).join("")}</tbody></table></div>`;

const TABS = ["Exercises", "SOC 2 controls", "Releases", "Incidents", "Recovery", "Access", "Cloud cost"];
let state;
let tab = "Exercises";
let control = "CC8.1";

const views = {
  Exercises: () => "<h2>Upcoming exercises</h2>" + table(["Exercise", "Starts", "Status", "What is in the way"],
    state.exercises.map((e) => [`${esc(e.id)} ${esc(e.name)}<br><small>${esc(e.customer)}</small>`, day(e.start),
      mark(e.ready, "Ready", "At risk"), e.blockers.map(esc).join("<br>") || "Nothing"])),

  "SOC 2 controls": () => {
    const chosen = state.controls.find((c) => c.id === control);
    return "<h2>Controls over the audit window, 1 July to 31 December</h2>" + table(["Control", "Tested", "Exceptions", "Status", ""],
      state.controls.map((c) => [`<b>${esc(c.id)}</b> ${esc(c.title)}`, c.tested, c.exceptions,
        mark(!c.exceptions, c.status, c.status), btn("Show tests", "control", c.id, `aria-label="Show tests for ${esc(c.id)}"`)])) +
      `<h2>Tests for ${esc(chosen.id)}</h2>` + table(["Record", "Evidence", "Result", "Management response"],
        chosen.samples.map((s) => [esc(s.ref), esc(s.evidence), mark(s.ok, "Pass", "Exception"),
          s.ok ? "" : s.response ? esc(s.response) : btn("Write response", "respond", s.ref)])) + '<div id="respond"></div>';
  },

  Releases: () => "<h2>Releases and their Terraform plans</h2>" + table(["Release", "Author", "Plan check", "State"],
    state.releases.map((r) => [`${esc(r.id)} ${esc(r.title)}`, esc(r.author),
      r.findings.length ? r.findings.map((f) => `<span class="no">${esc(f.finding)}</span><br><small>${esc(f.resource)}</small>`).join("<br>") : mark(true, "No findings", ""),
      r.shipped ? `Shipped ${day(r.shipped)}, approved by ${esc(r.approver)}` : "Waiting for approval"])) +
    state.releases.filter((r) => !r.shipped).map((r) => `<form data-form="approve" data-id="${esc(r.id)}">
      <label>Approver for ${esc(r.id)}<input name="approver" value="Lee" required maxlength="40"></label>
      <button>Approve and ship</button> ${btn("Use the corrected plan", "fixplan", r.id)}</form>
      <form data-form="plan" data-id="${esc(r.id)}"><label>Terraform plan JSON (terraform show -json)<textarea name="plan">${esc(JSON.stringify(r.plan, null, 1))}</textarea></label>
      <button>Check this plan</button></form>`).join(""),

  Incidents: () => "<h2>Incidents</h2>" + table(["Incident", "Severity", "Opened", "State"],
    state.incidents.map((i) => [`${esc(i.id)} ${esc(i.title)}`, `Sev ${i.severity}`, day(i.opened),
      i.resolved ? `Closed ${day(i.resolved)}<br><small>Cause: ${esc(i.review?.cause)}. Fix: ${esc(i.review?.fix)}</small>` : mark(false, "", "Open")])) +
    state.incidents.filter((i) => !i.resolved).map((i) => `<form data-form="close" data-id="${esc(i.id)}"><h2>Post-incident review for ${esc(i.id)}</h2>
      <label>Root cause<input name="cause" required minlength="5" value="Cloud quota for build machines was exhausted"></label>
      <label>Corrective action<input name="fix" required minlength="5" value="Quota alert at 70 percent and a capacity check the day before"></label>
      <label>Owner<input name="owner" required minlength="2" value="Platform engineer"></label>
      <label>Due date<input name="due" type="date" required value="2027-01-08"></label>
      <button>File review and close</button></form>`).join(""),

  Recovery: () => "<h2>Backup and restore tests (simulated)</h2>" + table(["System", "Recovery targets", "Last test", "Result", ""],
    state.systems.map((s) => [esc(s.name), `Back in ${s.rto_min} min, lose at most ${s.rpo_min} min`,
      s.last_drill ? `${day(s.last_drill.at)}: ${s.last_drill.restore_min} min, ${s.last_drill.data_loss_min} min lost` : "Never",
      mark(s.passes, "Met", "Missed"), btn("Run restore test", "drill", s.id, `aria-label="Run restore test for ${esc(s.name)}"`)])),

  Access: () => "<h2>Staff and contractor access</h2>" + table(["Person", "Role", "MFA", "Access"],
    state.accounts.map((a) => [esc(a.person), esc(a.role),
      a.mfa ? mark(true, "On", "") : `${mark(false, "", "Off")} ${btn("Require MFA", "mfa", a.id)}`,
      a.disabled ? `Disabled ${day(a.disabled)}` : a.left ? `${mark(false, "", `Left ${day(a.left)}, still active`)} ${btn("Disable account", "disable", a.id)}` : "Active"])),

  "Cloud cost": () => `<h2>Running environments, ${usd(state.spend.monthly_usd)} a month against a ${usd(state.spend.budget_usd)} budget</h2>` +
    table(["Environment", "Cloud", "A month", "State"], state.environments.map((e) => [esc(e.name), esc(e.cloud), usd(e.monthly_usd),
      e.teardown ? "Teardown scheduled" : e.idle ? `${mark(false, "", `Exercise ended ${day(e.ended)}`)} ${btn("Schedule teardown", "teardown", e.id)}` : "In use"])),
};

function card(label, value, detail, bad) {
  return `<div class="card ${bad ? "bad" : ""}">${label}<strong>${value}</strong><small>${detail}</small></div>`;
}

function render() {
  const risk = state.exercises.filter((e) => !e.ready).length;
  const open = state.controls.reduce((n, c) => n + c.samples.filter((s) => !s.ok && !s.response).length, 0);
  $("summary").innerHTML =
    card("Exercises at risk", `${risk} of ${state.exercises.length}`, "open incidents and restore tests", risk) +
    card("Audit exceptions without a response", open, "SOC 2 Type II window", open) +
    card("Spend on finished exercises", usd(state.spend.idle_usd), "a month, still running", state.spend.idle_usd);
  $("tabs").innerHTML = TABS.map((t) => btn(t, "tab", t, `aria-current="${t === tab}"`)).join("");
  $("view").innerHTML = views[tab]();
}

async function call(path, body) {
  $("message").textContent = "";
  const res = await fetch(path, body === undefined ? {} : { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify(body) });
  const out = await res.json();
  if (!res.ok) {
    $("message").textContent = typeof out.detail === "string" ? out.detail : "Check the form: a field is too short or missing.";
    $("message").scrollIntoView({ block: "nearest" });
    return;
  }
  state = out;
  $("report").hidden = true;
  render();
}

const posts = {
  reset: () => call("/api/reset", {}),
  fixplan: (id) => call(`/api/releases/${id}/use-fixed-plan`, {}),
  drill: (id) => call(`/api/systems/${id}/drill`, {}),
  mfa: (id) => call(`/api/accounts/${id}/mfa`, {}),
  disable: (id) => call(`/api/accounts/${id}/disable`, {}),
  teardown: (id) => call(`/api/environments/${id}/teardown`, {}),
};

document.addEventListener("click", async (ev) => {
  const el = ev.target.closest("[data-act]");
  if (!el) return;
  const { act, id } = el.dataset;
  if (act === "tab") { tab = id; $("message").textContent = ""; render(); }
  else if (act === "control") { control = id; render(); }
  else if (act === "respond") {
    $("respond").innerHTML = `<form data-form="respond" data-id="${esc(id)}"><label>Response for ${esc(id)}: cause and what changes
      <input name="text" required minlength="10" maxlength="300"></label><button>Save response</button></form>`;
  } else if (act === "report") {
    $("report").textContent = await (await fetch("/api/report")).text();
    $("report").hidden = false;
  } else posts[act](id);
});

document.addEventListener("submit", (ev) => {
  ev.preventDefault();
  const { form, id } = ev.target.dataset;
  const fields = Object.fromEntries(new FormData(ev.target));
  if (form === "approve") call(`/api/releases/${id}/approve`, fields);
  else if (form === "close") call(`/api/incidents/${id}/close`, fields);
  else if (form === "respond") call("/api/responses", { control, ref: id, text: fields.text });
  else if (form === "plan") {
    let parsed;
    try { parsed = JSON.parse(fields.plan); } catch { $("message").textContent = "That is not valid JSON."; return; }
    call(`/api/releases/${id}/plan`, { plan: parsed });
  }
});

call("/api/state");
