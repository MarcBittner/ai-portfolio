const $ = (s) => document.querySelector(s);
const esc = (v) => String(v).replace(/[&<>"]/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;" })[c]);
const rows = (el, list, empty, cols) => {
  $(el).innerHTML = list.length ? list.join("") : `<tr><td colspan="${cols}"><small>${empty}</small></td></tr>`;
};
async function api(path, body) {
  const res = await fetch(path, body === undefined ? {} : {
    method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify(body),
  });
  const json = await res.json();
  if (!res.ok) throw new Error(typeof json.detail === "string" ? json.detail : "Check the values you entered.");
  return json;
}
const current = () => ({
  change: $("#change").value,
  ring: $("#ring").value,
  exclude: [...document.querySelectorAll("fieldset input:checked")].map((i) => i.value),
});
const say = (el, text, bad) => {
  $(el).textContent = text;
  $(el).classList.toggle("bad", !!bad);
};

async function gate() {
  const r = await api("/api/what-if", current());
  const v = $("#verdict");
  v.classList.toggle("bad", r.stops.length > 0);
  v.innerHTML = `<strong>${r.verdict}</strong>${r.blocked} of ${r.in_scope} accounts in scope would be refused. ` +
    `${r.excluded} excluded.<ul>${r.stops.map((s) => `<li>${esc(s)}</li>`).join("")}</ul>`;
  rows("#hits", r.hits.map((h) => `<tr><td>${esc(h.id)}</td><td>${esc(h.who)}</td><td>${esc(h.site)}<br><small>${esc(h.location)}</small></td><td>${esc(h.reason)}</td></tr>`),
    "No account in scope would be refused.", 4);
  $("#code").hidden = true;
  say("#rollmsg", "The report-only step is run by eng01.");
}

async function rollout(mode) {
  try {
    const r = await api("/api/rollout", { ...current(), mode, author: "eng01", approver: $("#approver").value });
    const done = { report: "Recorded in report-only. Nothing is refused yet.", enforce: "Enforced.", rollback: "Back in report-only." };
    say("#rollmsg", `${done[mode]} Policy version ${r.digest}.`);
    $("#tf").textContent = r.terraform;
    $("#graph").textContent = `${r.graph.method} ${r.graph.url}\n${JSON.stringify(r.graph.body, null, 2)}`;
    $("#code").hidden = false;
  } catch (e) {
    say("#rollmsg", `Refused. ${e.message}`, true);
  }
}

async function access(data) {
  const r = data || (await api("/api/access"));
  rows("#active", r.active.map((g) => `<tr><td>${esc(g.user)}</td><td>${esc(g.role)}<br><small>${esc(g.reason)}</small></td><td>${esc(g.approved_by)}</td><td>${esc(g.expires.slice(0, 16).replace("T", " "))}</td></tr>`),
    "Nobody holds a temporary role.", 4);
  rows("#standing", r.standing.map((s) => `<tr><td>${esc(s.user)}</td><td>${esc(s.role)}</td><td>${s.expected ? "Expected: emergency access" : "<strong>Remove: should be temporary</strong>"}</td></tr>`), "None.", 3);
}

function people(list) {
  rows("#hr", list.map((e) => `<tr><td>${esc(e.type)}<br><small>${esc(e.detail)}</small></td><td>${esc(e.user)}</td><td>${esc(e.status)}</td>` +
    `<td>${e.account.enabled ? "Enabled" : "Disabled"}</td><td>${esc(e.account.groups.join(", ") || "none")}</td>` +
    `<td>${e.calls.map((c) => `<small>${esc(c.method)} ${esc(c.url.replace("https://graph.microsoft.com/v1.0", ""))} ${esc(c.result)}</small>`).join("<br>") || "<small>not run</small>"}</td></tr>`), "None.", 6);
  $("#alerts").innerHTML = list.filter((e) => e.alert).map((e) => `<div class="alert">Alert. ${esc(e.alert)} Press Run automation again to finish.</div>`).join("");
}

async function evidence() {
  const r = await api("/api/evidence");
  say("#chain", r.verify.ok ? `Chain intact: ${r.verify.entries} entries.` : `Chain broken at entry ${r.verify.broken_at}.`, !r.verify.ok);
  rows("#log", r.entries.slice().reverse().map((e) => `<tr><td>${e.seq}</td><td>${esc(e.at.slice(0, 19).replace("T", " "))}</td><td>${esc(e.actor)}</td><td>${esc(e.action)}${e.detail.why || e.detail.message ? `<br><small>${esc(e.detail.why || e.detail.message)}</small>` : ""}</td><td><small>${e.hash.slice(0, 12)}</small></td></tr>`),
    "Nothing recorded yet. Run a change in report-only.", 5);
}

const load = { gate, access: () => access(), people: async () => people(await api("/api/lifecycle")), evidence };

function fill(el, entries) {
  $(el).innerHTML = entries.map(([v, t]) => `<option value="${esc(v)}">${esc(t)}</option>`).join("");
}

async function start() {
  const o = await api("/api/options");
  fill("#change", Object.entries(o.changes));
  fill("#ring", Object.entries(o.rings).reverse());
  const users = Object.keys(o.eligible);
  fill("#user", users.map((u) => [u, u]));
  fill("#approve2", users.map((u) => [u, u]));
  $("#approve2").value = "eng02";
  const roles = () => fill("#role", o.eligible[$("#user").value].map((r) => [r, `${r} (up to ${o.roles[r]} h)`]));
  $("#user").onchange = roles;
  roles();

  document.querySelectorAll("#gate select:not(#approver), #gate input").forEach((e) => (e.onchange = gate));
  document.querySelectorAll("[data-mode]").forEach((b) => (b.onclick = () => rollout(b.dataset.mode)));
  document.querySelectorAll("[data-tab]").forEach((b) => (b.onclick = () => {
    document.querySelectorAll("[data-tab]").forEach((x) => x.classList.toggle("on", x === b));
    document.querySelectorAll("main section").forEach((s) => (s.hidden = s.id !== b.dataset.tab));
    load[b.dataset.tab]();
  }));
  $("#elevate").onclick = async () => {
    try {
      const g = await api("/api/access/elevate", { user: $("#user").value, role: $("#role").value, hours: Number($("#hours").value), reason: $("#reason").value, approver: $("#approve2").value });
      say("#accmsg", `Granted ${g.role} to ${g.user}.`);
    } catch (e) {
      say("#accmsg", `Refused. ${e.message}`, true);
    }
    access();
  };
  $("#advance").onclick = async () => {
    access(await api("/api/access/advance", {}));
    say("#accmsg", "Clock moved forward 4 hours. Expired roles are removed.");
  };
  $("#runhr").onclick = async () => people(await api("/api/lifecycle/run", {}));
  $("#reset").onclick = async () => {
    await api("/api/reset", {});
    location.reload();
  };
  gate();
}
start();
