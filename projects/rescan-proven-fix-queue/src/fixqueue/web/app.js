let data, selected, message, busy = false;

const $ = (id) => document.getElementById(id);
const esc = (v) => String(v ?? "").replace(/[&<>"']/g, (c) => `&#${c.charCodeAt(0)};`);
const sla = (f) => f.status === "closed" ? (f.within_sla ? "SLA met" : "SLA missed")
  : f.days_left < 0 ? `${-f.days_left} d overdue` : f.days_left === 0 ? "Due today" : `${f.days_left} d left`;
const slaClass = (f) => f.status === "closed" ? (f.within_sla ? "good" : "bad")
  : f.days_left < 0 ? "bad" : f.days_left <= 7 ? "warn" : "";

function stateLabel(f) {
  if (f.status === "closed") return ["Closed: rescan passed", "good"];
  if (f.status === "accepted") return [`Risk accepted until ${f.accepted_until}`, ""];
  if (f.ticket_done) return ["Ticket done, not proven", "warn"];
  if (f.status === "reopened") return ["Reopened: rescan failed", "bad"];
  if (f.lapsed) return ["Acceptance expired", "bad"];
  return ["Open", ""];
}

const NO_ANSWER = "The app did not answer. Check your connection, then try again.";

async function call(path, body) {
  let r;
  try {
    r = await fetch(path, {method: body === null ? "GET" : "POST",
                           headers: body ? {"content-type": "application/json"} : {},
                           body: body ? JSON.stringify(body) : undefined, signal: AbortSignal.timeout(30000)});
  } catch {
    throw new Error(NO_ANSWER);
  }
  const json = await r.json().catch(() => null);
  if (r.status === 409 || r.status === 422) {
    throw new Error(`Refused: ${typeof json?.detail === "string" ? json.detail : "check the three fields"}`);
  }
  if (!r.ok || !json) throw new Error(NO_ANSWER);
  return json;
}

async function load() {
  try {
    data = await call("api/queue", null);
  } catch (e) {
    $("problem").textContent = `${e.message} Reload the page to try again.`;
    if (data) render();
    return;
  }
  $("problem").textContent = "";
  if (!data.findings.some((f) => f.id === selected)) selected = data.start;
  render();
}

function render() {
  const c = data.counts;
  $("counts").innerHTML = [`${c.alerts} scanner alerts`, `${c.alerts - c.noise_alerts} merged into ${c.findings} findings`,
    `${c.noise_alerts} set aside as noise`, `${c.overdue} overdue`, `${c.due_week} due within 7 days`,
    `${c.unproven} ticket${c.unproven === 1 ? "" : "s"} done, not proven`]
    .map((t) => `<span>${esc(t)}</span>`).join("");
  $("rows").innerHTML = data.findings.map((f) => {
    const [label, cls] = stateLabel(f);
    return `<tr data-id="${f.id}" class="${f.id === selected ? "selected" : ""}">
      <td><span class="badge ${slaClass(f)}">${sla(f)}</span></td>
      <td><button type="button">${esc(f.title)}</button><br><small>${esc(f.resource)} · ${esc(f.owner)} · ${f.alerts} alert${f.alerts > 1 ? "s" : ""}</small></td>
      <td><span class="badge ${f.severity}">${f.severity}</span></td>
      <td><span class="badge ${cls}">${esc(label)}</span></td></tr>`;
  }).join("");
  const d = data.sla_days;
  $("rule").textContent = `SLA from first seen: critical ${d.critical} days, high ${d.high}, medium ${d.medium}, low ${d.low}.`;
  $("noise").innerHTML = `<summary>${c.noise_alerts} alerts set aside as noise, with the reason</summary><ul>` +
    data.noise.map((n) => `<li><b>${esc(n.resource)}</b> (${esc(n.tools.join(", "))}, ${n.alerts}): ${esc(n.why)}</li>`).join("") + "</ul>";
  renderDetail();
}

function guide(f) {
  if (f.id !== data.start) return "";
  if (f.status === "closed") {
    return `<p class="guide">This finding is closed (by you or another visitor). Press <b>Reset sample data</b> to run it again.</p>`;
  }
  if (f.ticket_done) {
    return `<p class="guide">${esc(f.owner)} marked the ticket done: ${esc(f.claim)}. Is the bucket really closed?
      Press <b>Check the fix: rescan</b>.</p>`;
  }
  return "";
}

function renderDetail() {
  const f = data.findings.find((x) => x.id === selected);
  const closed = f.status === "closed";
  const off = closed ? "disabled" : "";
  const [label, cls] = stateLabel(f);
  $("detail").innerHTML = `
    <h2>${esc(f.title)}</h2>
    <p><span class="badge ${f.severity}">${f.severity}</span> <span class="badge ${cls}">${esc(label)}</span>
       <span class="badge ${slaClass(f)}">${sla(f)}</span></p>
    <p><b>${esc(f.resource)}</b> · ${esc(f.owner)} · account ${esc(f.account)}</p>
    ${guide(f)}
    <div class="actions">
      <button type="button" class="main" data-act="rescan" ${off}>Check the fix: rescan</button>
      <button type="button" data-act="note" ${off}>Draft note to engineering</button>
      <button type="button" data-act="followup" ${off}>Simulate the full fix, then rescan</button>
    </div>
    <div id="result" aria-live="polite">${message ? `<div class="result ${message.cls}">${esc(message.text)}</div>` : ""}</div>
    <p>${esc(f.why)} (scanners said ${esc(f.reported)}).</p>
    <p>First seen ${f.first_seen}, <b>due ${f.due}</b>. Reported by ${esc(f.tools.join(", "))}.</p>
    <p>Last scan saw: ${esc(f.evidence)}.</p>
    <form id="accept">
      <p>Cannot fix it yet? Accept the risk for a limited time.</p>
      <label>Approver<input name="approver" value="Head of Security" required maxlength="60"></label>
      <label>Compensating control<input name="control" value="Access logs are reviewed every day" maxlength="200"></label>
      <label>Days (90 at most)<input name="days" type="number" value="30" min="1"></label>
      <button ${off}>Accept the risk</button>
    </form>
    <p class="muted">History</p>
    <ul>${f.history.map((h) => `<li>${h.on}: ${esc(h.event)}</li>`).join("")}</ul>`;
}

async function act(work) {
  if (busy) return;
  busy = true;
  try {
    message = await work();
  } catch (e) {
    message = {cls: "bad", text: e.message};
  }
  await load();
  busy = false;
  $("result")?.scrollIntoView({block: "nearest"});
}

document.addEventListener("click", (event) => {
  const row = event.target.closest("tr[data-id]");
  if (row) {
    selected = row.dataset.id;
    message = null;
    render();
    if (window.innerWidth <= 860) $("detail").scrollIntoView();
    return;
  }
  const button = event.target.closest("button[data-act]");
  if (!button) return;
  const kind = button.dataset.act;
  if (busy) return;
  button.disabled = true;
  if (kind === "note") $("result").innerHTML = `<div class="result">Writing the note…</div>`;
  act(async () => {
    const r = await call(`api/findings/${selected}/${kind}`);
    if (kind === "note") {
      const by = r.source === "Rule-based template" ? "rule-based template, not a model" : `language model (${r.source})`;
      return {cls: "note", text: `Written by: ${by}.\n${r.checked}.\n\n${r.text}`};
    }
    if (r.passed) return {cls: "good", text: `Rescan passed. ${r.evidence}. Closed ${r.finding.within_sla ? "within" : "after"} SLA.`};
    return {cls: "bad", text: `Rescan failed. ${r.evidence}. Not closed, still due ${r.finding.due}.`};
  });
});

document.addEventListener("submit", (event) => {
  event.preventDefault();
  const form = new FormData(event.target);
  act(async () => {
    const f = await call(`api/findings/${selected}/accept`,
      {approver: form.get("approver"), control: form.get("control"), days: Number(form.get("days"))});
    return {cls: "warn", text: `Risk accepted until ${f.accepted_until}. The due date stays ${f.due}.`};
  });
});

$("reset").addEventListener("click", () => act(async () => {
  await call("api/reset");
  selected = null;
  return {cls: "", text: "Sample data reset."};
}));

load();
