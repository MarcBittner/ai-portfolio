const $ = (id) => document.getElementById(id);
const esc = (v) => String(v ?? "").replace(/[&<>"]/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;" })[c]);
const STATUS = { waiting: "Waiting on earlier step", approval: "Waiting for approval", done: "Done",
  blocked: "Blocked", rejected: "Rejected" };
let filled = false;

async function call(url, body) {
  const res = await fetch(url, body === undefined ? {} : {
    method: "POST", headers: { "content-type": "application/json" }, body: JSON.stringify(body) });
  const data = await res.json();
  if (!res.ok) throw new Error(typeof data.detail === "string" ? data.detail : "Request failed");
  return data;
}

function render(s) {
  if (!filled) {
    $("playbook").innerHTML = s.playbooks.map((p) => `<option value="${p.id}">${esc(p.label)}</option>`).join("");
    const people = s.people.map((p) => `<option value="${p.id}">${esc(p.name)}, ${p.dept} ${p.role}</option>`).join("");
    $("requester").innerHTML = people;
    $("acting").innerHTML = people;
    $("requester").value = "omar";
    $("acting").value = "raj";
    filled = true;
  }
  const count = (k) => s.tasks.filter((t) => t.status === k).length;
  $("summary").textContent = s.tasks.length
    ? `${count("done")} of ${s.tasks.length} done, ${count("approval")} waiting for a person, ${count("blocked")} blocked` : "";
  $("tasks").innerHTML = s.tasks.map((t) => `<tr data-task="${t.key}">
    <td>${esc(t.title)}<small>${esc(t.dept)} · ${esc(t.system)} · ${esc(t.action_label)}</small></td>
    <td>${esc(t.owner_name)}</td>
    <td>${t.level}<small>${t.region === "CN" ? "China" : "US"}</small></td>
    <td>${esc(t.model || "none")}</td>
    <td><span class="tag ${t.status}">${STATUS[t.status]}</span><small>${esc(t.reason || t.note)}</small></td>
    <td>${t.status === "approval"
      ? `<button class="primary" data-ok="${t.key}">Approve</button> <button data-no="${t.key}">Reject</button>`
      : t.approved_by ? `Approved by ${esc(s.people.find((p) => p.id === t.approved_by).name)}` : ""}</td>
  </tr>`).join("") || `<tr><td colspan="6">No goal yet. Press Break down goal.</td></tr>`;
  $("models").innerHTML = s.models.map((m) => `<div class="model">
    <button data-model="${m.id}" data-on="${m.on}">${m.on ? "Switch off" : "Switch on"}</button>
    <span class="tag ${m.on ? "done" : "blocked"}">${m.on ? "On" : "Off"}</span>
    <span><b>${m.id}</b>: ${esc(m.label)}, up to ${m.max_level} data</span></div>`).join("");
  $("audit").innerHTML = s.audit.slice().reverse().map((r) => `<tr><td>${r.seq}</td><td>${r.at.slice(11, 19)}</td>
    <td>${esc(r.actor)}</td><td>${esc(r.event)}</td><td>${esc(r.task)}</td><td>${esc(r.detail)}</td>
    <td><code>${r.hash.slice(0, 10)}</code></td></tr>`).join("");
}

async function run(action) {
  $("message").textContent = "";
  try {
    await action();
  } catch (e) {
    $("message").textContent = e.message;
    render(await call("/api/state"));
  }
}

document.addEventListener("click", (event) => {
  const b = event.target.closest("button");
  if (!b) return;
  const person = $("acting").value;
  run(async () => {
    if (b.id === "break") {
      $("mcp").hidden = true;
      $("chain").textContent = "";
      render(await call("/api/goals", { playbook: $("playbook").value, customer_region: $("region").value,
        requester: $("requester").value }));
    } else if (b.id === "reset") {
      $("mcp").hidden = true;
      $("chain").textContent = "";
      render(await call("/api/reset", {}));
    } else if (b.dataset.ok || b.dataset.no) {
      render(await call(`/api/tasks/${b.dataset.ok || b.dataset.no}/decision`, { person, approve: !!b.dataset.ok }));
    } else if (b.dataset.model) {
      render(await call(`/api/models/${b.dataset.model}`, { on: b.dataset.on !== "true", person }));
    } else if (b.id === "dispatch") {
      const reply = await call("/mcp", { jsonrpc: "2.0", id: 1, method: "tools/call",
        params: { name: "list_my_tasks", arguments: { person } } });
      $("mcp").textContent = JSON.stringify(reply.result.structuredContent, null, 2);
      $("mcp").hidden = false;
      render(await call("/api/state"));
    } else if (b.id === "verify") {
      const v = await call("/api/audit/verify");
      $("chain").textContent = v.ok ? `Chain intact: ${v.rows} rows check out.` : `Chain broken at row ${v.broken_at}.`;
    } else if (b.id === "tamper") {
      const t = await call("/api/audit/tamper-test");
      $("chain").textContent = `Changed row ${t.edited_row} in a copy. The check reports a break at row ` +
        `${t.result.broken_at}. The real log is unchanged.`;
    }
  });
});

run(async () => render(await call("/api/state")));
