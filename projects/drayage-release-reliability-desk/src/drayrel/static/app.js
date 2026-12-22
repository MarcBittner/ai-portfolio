let state, picked = "R-481";
const $ = (id) => document.getElementById(id);
const esc = (s) => String(s).replace(/[&<>"]/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;" })[c]);
const tag = (text, tone = "") => `<span class="tag ${tone}">${esc(text)}</span>`;
const pct = (x, d = 0) => (x * 100).toFixed(d) + "%";
const tones = { ok: "good", ticket: "warn", page: "bad", ready: "good", shipped: "good", blocked: "bad", "rolled back": "bad" };

async function call(path, body) {
  const res = await fetch(path, body === undefined ? {} : {
    method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify(body),
  });
  const data = await res.json();
  $("message").hidden = res.ok;
  if (!res.ok) { $("message").textContent = typeof data.detail === "string" ? data.detail : "The request was refused."; return; }
  state = data;
  render();
}

function render() {
  $("services").innerHTML = state.services.map((s) => `<tr>
    <td><b>${esc(s.label)}</b><small>${esc(s.sli)}</small></td><td>${pct(s.slo, 1)}</td><td>${pct(s.current, 2)}</td>
    <td>${tag(pct(s.budget_left), s.budget_left > 0 ? "good" : "bad")}</td>
    <td>${s.burn_1h.toFixed(1)} / ${s.burn_6h.toFixed(1)}</td><td>${tag(s.alert, tones[s.alert])}</td></tr>`).join("");
  $("releases").innerHTML = state.releases.map((r) => `<tr class="${r.id === picked ? "selected" : ""}">
    <td><button class="link" data-pick="${r.id}">${r.id}</button></td><td>${esc(r.service)}<small>${esc(r.version)} · ${esc(r.kind)}</small></td>
    <td>${esc(r.change)}</td><td>${tag(r.status, tones[r.status])}</td></tr>`).join("");
  const r = state.releases.find((x) => x.id === picked);
  const done = r.status === "shipped" || r.status === "rolled back";
  $("detail").innerHTML = `<h2>${r.id}: ${esc(r.change)}</h2>
    <div class="row"><button data-act="check" ${done ? "disabled" : ""}>Run release checks</button>
    <button data-act="deploy" ${r.status === "ready" ? "" : "disabled"}>Deploy canary</button></div>
    <ul>${r.gates.map((g) => `<li>${tag(g.ok ? "pass" : "blocked", g.ok ? "good" : "bad")} <b>${esc(g.name)}.</b> ${esc(g.detail)}</li>`).join("")}</ul>
    ${r.log.length ? `<ol>${r.log.map((l) => `<li>${esc(l)}</li>`).join("")}</ol>` : ""}
    ${r.analysis.length ? `<div class="scroll"><table><thead><tr><th>Canary metric</th><th>Measured</th><th>Limit</th><th>Result</th></tr></thead><tbody>
      ${r.analysis.map((a) => `<tr><td>${a.metric}</td><td>${a.canary}</td><td>${a.limit}</td><td>${tag(a.ok ? "pass" : "fail", a.ok ? "good" : "bad")}</td></tr>`).join("")}
      </tbody></table></div>` : ""}`;
  $("incidents").innerHTML = state.incidents.map((i) => `<p>${tag(i.open ? "open" : "closed", i.open ? "bad" : "good")} <b>${i.id}</b> ${esc(i.summary)}</p>
    ${i.open ? `<div class="row"><label>Cause and fix <input id="note-${i.id}" size="40" maxlength="300"></label><button data-close="${i.id}">Close incident</button></div>` : `<p class="hint">${esc(i.note)}</p>`}`).join("")
    || `<p class="hint">No incidents. A failed canary opens one here.</p>`;
  const d = state.drills.at(-1);
  $("result").innerHTML = d ? `<ol>${d.steps.map((s) => `<li>${esc(s.step)}: ${s.minutes} min</li>`).join("")}</ol>
    <p>${tag(`Recovery ${d.rto_min} min, target ${d.rto_target_min}`, d.rto_ok ? "good" : "bad")}
    ${tag(`Data at risk ${d.rpo_min} min, target ${d.rpo_target_min}`, d.rpo_ok ? "good" : "bad")}</p>` : "";
  $("evidence").innerHTML = state.evidence.slice().reverse().map((e) => `<tr><td>${e.n}</td><td>${tag(e.control)}</td><td>${esc(e.what)}</td></tr>`).join("")
    || `<tr><td colspan="3" class="hint">Nothing recorded yet.</td></tr>`;
}

document.addEventListener("click", (e) => {
  const b = e.target.closest("button");
  if (!b) return;
  if (b.dataset.pick) { picked = b.dataset.pick; $("message").hidden = true; render(); }
  else if (b.dataset.act) call(`/api/releases/${picked}/${b.dataset.act}`, {});
  else if (b.dataset.close) call(`/api/incidents/${b.dataset.close}/close`, { note: $(`note-${b.dataset.close}`).value });
  else if (b.id === "drill") call("/api/drill", { replica_lag_s: Number($("lag").value), standby_warm: $("warm").value === "true" });
  else if (b.id === "reset") { picked = "R-481"; call("/api/reset", {}); }
});

call("/api/state");
