const $ = (s) => document.querySelector(s);
const added = [];

const esc = (v) => String(v).replace(/[&<>"']/g, (c) => `&#${c.charCodeAt(0)};`);
const pre = (title, text, cls = "") => `<h3>${title}</h3><pre class="${cls}">${esc(text)}</pre>`;
const stat = (label, value, cls = "") => `<div class="stat ${cls}"><b>${esc(value)}</b>${esc(label)}</div>`;

async function api(path, body) {
  const res = await fetch(path, body && {
    method: "POST", headers: { "content-type": "application/json" }, body: JSON.stringify(body),
  });
  const data = await res.json();
  if (!res.ok) {
    const d = data.detail;
    throw new Error(Array.isArray(d) ? d.map((e) => `${e.loc.at(-1)}: ${e.msg}`).join("; ") : d);
  }
  return data;
}

function guard(fn) {
  return async (event) => {
    event?.preventDefault();
    $("#error").textContent = "";
    try { await fn(event); } catch (e) { $("#error").textContent = e.message; }
  };
}

const windowDays = () => Number($("#window").value);

const loadCerts = guard(async () => {
  const data = await api("/api/certificates", { window: windowDays(), added });
  $("#certStats").innerHTML = Object.entries(data.summary)
    .map(([k, v]) => stat(k, v, k !== "certificates" && v ? "bad" : "")).join("");
  $("#certRows").innerHTML = data.rows.map((r) => `<tr>
    <td>${esc(r.host)}</td><td>${esc(r.account)}<br>${esc(r.attached || "not attached")}</td>
    <td>${esc(r.source_label)}</td><td class="nowrap">${esc(r.expires)}<br>${r.live_days} days</td>
    <td>${r.findings.map((f) => `<span class="tag ${f.level}">${esc(f.text)}</span>`).join("") || '<span class="ok">Healthy</span>'}</td>
    <td>${r.findings.length ? `<button data-fix="${esc(r.host)}">Plan fix</button>` : ""}</td></tr>`).join("");
});

$("#certRows").addEventListener("click", guard(async (event) => {
  const host = event.target.dataset.fix;
  if (!host) return;
  const data = await api("/api/certificates/fix", { window: windowDays(), added, host });
  const box = $("#certFix");
  box.hidden = false;
  box.innerHTML = `<h2>Fix for ${esc(host)}</h2>` + data.steps.map((s) => `<p class="fix">${esc(s)}</p>`).join("")
    + pre("Change notice", data.notice, "notice") + pre("Terraform", data.terraform);
  box.scrollIntoView({ behavior: "smooth" });
}));

$("#window").addEventListener("change", loadCerts);

$("#addCert").addEventListener("submit", guard(async (event) => {
  const f = new FormData(event.target);
  const cert = {
    host: f.get("host").trim(), sans: f.get("sans").split(",").map((s) => s.trim()).filter(Boolean),
    source: f.get("source"), days_left: Number(f.get("days")), attached: "Load balancer", account: "prod",
  };
  await api("/api/certificates", { window: windowDays(), added: [...added, cert] });
  added.push(cert);
  event.target.reset();
  await loadCerts();
}));

const replay = guard(async () => {
  const f = new FormData($("#rules"));
  const d = await api("/api/edge/replay", {
    login_limit: Number(f.get("login_limit")), api_limit: Number(f.get("api_limit")),
    block_scripts: f.has("block_scripts"), block_sqli: f.has("block_sqli"), mode: f.get("mode"),
    allow: f.get("allow").split(",").map((s) => s.trim()).filter(Boolean),
  });
  const verb = d.mode === "block" ? "blocked" : "would be blocked";
  $("#edgeOut").innerHTML = `<div class="stats">
    ${stat(`attack requests ${verb}`, `${d.attack_matched} / ${d.attack_requests}`, d.attack_matched ? "good" : "bad")}
    ${stat(`legitimate requests ${verb}`, `${d.good_matched} / ${d.good_requests}`, d.good_matched ? "bad" : "good")}</div>
    <div class="scroll"><table><thead><tr><th>Traffic</th><th>Kind</th><th>Requests</th><th>${verb[0].toUpperCase() + verb.slice(1)}</th></tr></thead><tbody>
    ${d.rows.map((r) => `<tr><td>${esc(r.label)}</td><td class="${r.attack ? "block" : "ok"}">${r.attack ? "attack" : "legitimate"}</td><td>${r.requests}</td><td>${r.matched}</td></tr>`).join("")}
    </tbody></table></div>
    <h3>Contain first: addresses matched most</h3>
    <ul class="checks">${d.top.map((t) => `<li>${esc(t.ip)}: ${esc(t.label)}, ${t.matched} requests</li>`).join("") || "<li>No rule matched anything.</li>"}</ul>
    ${pre("Change notice", d.notice, "notice")}${pre("AWS WAF, Terraform", d.terraform)}${pre("Cloudflare rules", d.cloudflare)}`;
});
$("#rules").addEventListener("submit", replay);

let estate;
const form = $("#move");
function pick() {
  const w = estate.workloads.find((x) => x.id === form.workload.value);
  form.target.value = w.target;
  form.cidr.value = w.cidr;
  document.querySelectorAll("#moved input").forEach((i) => {
    i.parentElement.hidden = i.value === w.id;
    if (i.value === w.id) i.checked = false;
  });
  $("#moveOut").innerHTML = "";
}

const loadEstate = guard(async () => {
  estate = await api("/api/accounts");
  form.workload.innerHTML = estate.workloads.map((w) => `<option value="${w.id}">${esc(w.name)}</option>`).join("");
  form.target.innerHTML = Object.entries(estate.accounts).map(([k, v]) => `<option value="${k}">${k} (${v})</option>`).join("");
  $("#moved").innerHTML = estate.workloads.map((w) => `<label class="check"><input type="checkbox" value="${w.id}"> ${esc(w.name)}</label>`).join("");
  form.workload.value = "portal";
  pick();
});
form.workload.addEventListener("change", pick);

form.addEventListener("submit", guard(async () => {
  $("#moveOut").innerHTML = "";
  const d = await api("/api/accounts/assess", {
    workload: form.workload.value, target: form.target.value, cidr: form.cidr.value.trim(),
    moved: [...document.querySelectorAll("#moved input:checked")].map((i) => i.value),
  });
  const mark = { block: "Blocker", fix: "To do", ok: "OK" };
  $("#moveOut").innerHTML = `<h2 class="${d.blocked ? "block" : "ok"}">${d.blocked ? "Not ready to move" : "Ready to schedule"}</h2>
    <ul class="checks">${d.checks.map((c) => `<li><b class="${c.level}">${mark[c.level]}: ${esc(c.title)}</b><br>${esc(c.detail)}</li>`).join("")}</ul>
    ${pre("Change notice", d.notice, "notice")}
    ${d.blocked ? "<p>Terraform appears once no blocker is left.</p>" : pre("Terraform: VPC and Transit Gateway spoke", d.terraform)}`;
}));

document.querySelector("nav").addEventListener("click", (event) => {
  const tab = event.target.dataset.tab;
  if (!tab) return;
  document.querySelectorAll("nav button").forEach((b) => b.classList.toggle("on", b === event.target));
  document.querySelectorAll("section").forEach((s) => { s.hidden = s.id !== tab; });
  $("#error").textContent = "";
});

loadCerts();
loadEstate();
replay();
