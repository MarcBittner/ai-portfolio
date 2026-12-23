const $ = (s) => document.querySelector(s);
const esc = (v) => String(v).replace(/[&<>"]/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;" })[c]);
let state;
let selected = "M1003";

function tab(name) {
  document.querySelectorAll("nav button").forEach((b) => b.classList.toggle("on", b.dataset.tab === name));
  document.querySelectorAll("main>section").forEach((s) => s.classList.toggle("on", s.id === name));
}

async function call(url, body, method = "POST") {
  const res = await fetch(url, { method, headers: { "Content-Type": "application/json" }, body: body && JSON.stringify(body) });
  const out = await res.json();
  if (!res.ok) throw new Error(out.detail);
  return out;
}

async function send(url, body) {
  try {
    const out = await call(url, body);
    state = out.state;
    $("#note").textContent = out.note || "";
    $("#report").textContent = "";
  } catch (e) {
    $("#note").textContent = e.message;
  }
  render();
}

function highlight(lines, where) {
  if (!where) return lines.map(esc).join("\n");
  const [segment, number] = where.split("-");
  return lines.map((line) => {
    const f = line.split("|");
    if (f[0] !== segment) return esc(line);
    return f.map((v, i) => (i === Number(number) ? `<mark>${esc(v) || "(empty)"}</mark>` : esc(v))).join("|");
  }).join("\n");
}

function detail() {
  const m = state.messages.find((x) => x.id === selected);
  const p = m.problem;
  let actions = "";
  if (p && p.action === "map") {
    actions = `<select id="labcode" aria-label="Lab test"><option value="">Which lab test is it?</option>
      <option value="MRD-BM">MRD-BM (bone marrow)</option><option value="MRD-BLOOD">MRD-BLOOD (blood)</option></select>
      <button data-act="map">Add mapping and replay</button>`;
  } else if (p && p.action === "relink") {
    actions = `<button data-act="relink">Relink to order and replay</button>`;
  } else if (p && p.action === "discard") {
    actions = `<button data-act="discard">Discard duplicate</button>`;
  } else if (p) {
    actions = m.asked ? `<button data-act="corrected">Receive corrected message</button>`
      : `<button data-act="ask_site">Send back to the site</button>`;
  }
  $("#detail").innerHTML = `<h2>${m.id}, ${esc(m.site_name)}: <span class="${m.status}">${m.status === "held" ? "on hold" : m.status}</span></h2>
    ${p ? `<p>${esc(p.why)} <br>Field <b>${p.where}</b>. Owner: <b>${esc(p.owner)}</b>.</p><div class="actions">${actions}</div>` : ""}
    <pre>${highlight(m.raw, p && p.where)}</pre>`;
}

function render() {
  const held = state.messages.filter((m) => m.status === "held").length;
  const next = state.sites.filter((s) => s.go_live_in !== null).sort((a, b) => a.go_live_in - b.go_live_in)[0];
  const late = state.items.filter((i) => i.open && i.due_in < 0).length;
  $("#tiles").innerHTML = `<div class="tile"><b class="${held ? "held" : "yes"}">${held}</b>messages on hold</div>
    <div class="tile"><b class="${next.ready ? "yes" : "no"}">${next.ready ? "GO" : "NOT READY"}</b>${esc(next.name)}, live in ${next.go_live_in} days</div>
    <div class="tile"><b class="${late ? "no" : "yes"}">${late}</b>overdue items</div>`;
  $("#messages").innerHTML = state.messages.map((m) => `<tr class="pick ${m.id === selected ? "sel" : ""}" data-id="${m.id}">
    <td><button class="link" data-id="${m.id}">${m.id}</button></td><td>${esc(m.site_name)}</td><td>${m.kind}</td>
    <td class="${m.status}">${m.status === "held" ? "on hold" : m.status}</td>
    <td>${m.problem ? `${esc(m.problem.why)}<br><small>${esc(m.problem.owner)}</small>` : ""}</td></tr>`).join("");
  detail();
  $("#golive").innerHTML = state.sites.map((s) => `<div class="card"><h2>${esc(s.name)}:
    <span class="${s.ready ? "yes" : "no"}">${s.ready ? (s.go_live_in === null ? "Healthy" : "GO") : (s.go_live_in === null ? "Needs attention" : "NOT READY")}</span></h2>
    <p>${s.go_live_in === null ? "Live in production" : `Go-live in ${s.go_live_in} days`}</p>
    <div class="scroll"><table><tbody>${s.checks.map((c) => `<tr><td class="${c.ok ? "yes" : "no"}">${c.ok ? "Pass" : "Fail"}</td>
    <td>${c.name}</td><td>${esc(c.detail)}</td><td>${c.key ? `<button class="plain" data-sign="${s.id}/signoffs/${c.key}">${c.ok ? "Withdraw" : "Sign off"}</button>` : ""}</td></tr>`).join("")}</tbody></table></div></div>`).join("");
  $("#items").innerHTML = state.items.filter((i) => i.open).map((i) => `<tr><td>${i.id}</td>
    <td>${i.type}: ${esc(i.title)}<br><small>${esc(i.site_name)}</small></td><td>${esc(i.owner)}</td>
    <td class="${i.due_in < 0 ? "no" : ""}">${i.due_in < 0 ? `${-i.due_in} days late` : `in ${i.due_in} days`}</td>
    <td><button class="plain" data-close="${i.id}">Close</button></td></tr>`).join("");
  $("#log").innerHTML = state.log.map((l) => `<li>${esc(l)}</li>`).join("");
}

document.addEventListener("click", async (event) => {
  const t = event.target.closest("button, tr.pick");
  if (!t) return;
  if (t.dataset.tab) return tab(t.dataset.tab);
  if (t.dataset.id) { selected = t.dataset.id; $("#note").textContent = ""; render(); return $("#detail").scrollIntoView({ block: "nearest" }); }
  if (t.dataset.act) return send(`/api/messages/${selected}`, { action: t.dataset.act, lab_code: $("#labcode")?.value || "" });
  if (t.dataset.sign) return send(`/api/sites/${t.dataset.sign}`);
  if (t.dataset.close) return send(`/api/items/${t.dataset.close}/close`);
  if (t.id === "reset") { selected = "M1003"; return send("/api/reset"); }
  if (t.id === "write") $("#report").textContent = (await call("/api/report", null, "GET")).text;
});

tab("traffic");
call("/api/state", null, "GET").then((s) => { state = s; render(); });
