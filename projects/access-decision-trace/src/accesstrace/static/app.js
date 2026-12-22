const $ = (s) => document.querySelector(s);
const esc = (v) => String(v).replace(/[&<>"]/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;" }[c]));
const tag = (text, cls) => `<span class="tag ${cls}">${esc(text)}</span>`;
const DECISION = { ALLOW: "good", "STEP UP": "warn", DENY: "bad" };
const STATUS = { pass: ["Passed", "good"], fixed: ["Fixed (simulated)", "good"], deny: ["Failed: deny", "bad"], step_up: ["Failed: step up", "warn"], not_required: ["Not required", "off"] };
const VERDICT = { allowed: ["Runs", "good"], blocked_as_intended: ["Blocked, as intended", "off"], would_break_work: ["Would break work", "bad"] };
const state = { id: null, fixed: new Set(), allow: new Set() };

const get = async (url, options) => {
  const response = await fetch(url, options);
  const body = await response.json();
  if (!response.ok) throw new Error(body.detail);
  return body;
};
const query = (name, values) => [...values].map((v) => `${name}=${encodeURIComponent(v)}`).join("&");

async function loadSignins() {
  const rows = await get("/api/signins");
  $("#signins").innerHTML = rows.map((r) => `<tr data-id="${r.id}"><td>${r.time}</td><td>${esc(r.user)}<br><small>${esc(r.role)}</small></td><td>${esc(r.app)}</td><td>${esc(r.host)}</td><td>${tag(r.decision, DECISION[r.decision])}</td><td><button data-trace="${r.id}">Trace</button></td></tr>`).join("");
}

async function showTrace(id, keep) {
  if (!keep) state.fixed.clear();
  state.id = id;
  const t = await get(`/api/signins/${id}?${query("fixed", state.fixed)}`);
  document.querySelectorAll("#signins tr").forEach((tr) => tr.classList.toggle("sel", tr.dataset.id === id));
  const rows = t.steps.map((s) => {
    const [text, cls] = STATUS[s.status];
    const action = s.status === "deny" || s.status === "step_up" ? `${esc(s.fix)} <small>(${esc(s.owner)})</small><br><button data-fix="${s.key}">Simulate fix</button>` : "";
    return `<tr><td>${esc(s.source)}</td><td>${esc(s.label)}</td><td>${tag(text, cls)}</td><td>${action}</td></tr>`;
  }).join("");
  $("#detail").innerHTML = `<div class="card"><h2>${esc(t.signin.user)} to ${esc(t.app.name)}: <span id="decision">${tag(t.decision, DECISION[t.decision])}</span></h2>
    <p>${esc(t.reason)}. App tier: <b>${esc(t.app.tier)}</b>. Device: ${esc(t.device.host)}, ${esc(t.device.os)} ${esc(t.device.version)}${t.device.open_detection ? ". Open detection: " + esc(t.device.open_detection) : ""}.</p>
    <div class="scroll"><table><thead><tr><th>Signal</th><th>Check</th><th>Result</th><th>Fix and owner</th></tr></thead><tbody>${rows}</tbody></table></div>
    <details><summary>Audit record</summary><pre>${esc(JSON.stringify(t.audit, null, 2))}</pre></details></div>`;
}

async function loadControl() {
  const s = await get(`/api/appcontrol/${$("#ring").value}?${query("allow", state.allow)}`);
  $("#policy").hidden = true;
  $("#control-state").innerHTML = s.ready ? tag("Ready to block", "good") + " No business program would stop." : tag("Not ready", "bad") + " Review: " + esc([...s.breaking, ...s.unwanted_allowed].join(", "));
  $("#programs").innerHTML = s.rows.map((r) => {
    const [text, cls] = VERDICT[r.verdict];
    const button = r.verdict === "would_break_work" ? `<button data-allow="${esc(r.rule)}">Allow ${r.rule.startsWith("publisher:") ? "publisher" : "file hash"}</button>` : "";
    return `<tr><td>${esc(r.process)}<br><small>${esc(r.path)}</small></td><td>${esc(r.publisher)}</td><td>${esc(r.host)}</td><td>${r.runs}</td><td>${esc(r.note)}</td><td>${tag(text, cls)}</td><td>${button}</td></tr>`;
  }).join("");
}

async function block() {
  const out = $("#policy");
  try {
    const doc = await get(`/api/appcontrol/${$("#ring").value}/block?${query("allow", state.allow)}`, { method: "POST" });
    out.textContent = JSON.stringify(doc, null, 2);
  } catch (error) {
    out.textContent = error.message;
  }
  out.hidden = false;
}

async function loadDetections() {
  const d = await get("/api/detections");
  $("#detect-state").textContent = `${d.events_read} events read, ${d.hits.length} detections.`;
  $("#hits").innerHTML = d.hits.map((h) => `<div class="card"><h3>${tag("HIGH", "bad")} ${esc(h.name)}</h3><p>${esc(h.user)} on ${esc(h.host)}. Response: ${esc(h.action)}.</p>
    ${h.trace ? `<button data-jump="${h.trace}">Open the sign-in trace</button>` : "<p><small>No device identity on this sign-in, so there is no device trace.</small></p>"}
    <details><summary>${h.events.length} UDM events</summary><pre>${esc(JSON.stringify(h.events, null, 2))}</pre></details></div>`).join("");
  $("#rules").innerHTML = d.rules.map((r) => `<details class="card"><summary>${esc(r.name)}</summary><pre>${esc(r.yaral)}</pre></details>`).join("");
}

function tab(name) {
  document.querySelectorAll("nav button").forEach((b) => b.classList.toggle("on", b.dataset.tab === name));
  document.querySelectorAll("main > section").forEach((s) => (s.hidden = s.id !== name));
}

document.addEventListener("click", (event) => {
  const b = event.target.closest("button");
  if (!b) return;
  if (b.dataset.tab) tab(b.dataset.tab);
  else if (b.dataset.trace) showTrace(b.dataset.trace);
  else if (b.dataset.fix) { state.fixed.add(b.dataset.fix); showTrace(state.id, true); }
  else if (b.dataset.allow) { state.allow.add(b.dataset.allow); loadControl(); }
  else if (b.dataset.jump) { tab("trace"); showTrace(b.dataset.jump); }
  else if (b.id === "block") block();
});
$("#ring").addEventListener("change", loadControl);

loadSignins().then(() => showTrace("s2"));
loadControl();
loadDetections();
