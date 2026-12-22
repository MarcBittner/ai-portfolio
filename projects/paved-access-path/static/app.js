const $ = id => document.getElementById(id);
let snippet = "";

function el(tag, text, attrs) {
  const node = document.createElement(tag);
  if (text !== undefined) node.textContent = text;
  Object.assign(node, attrs || {});
  return node;
}
function row(...cells) {
  const tr = el("tr");
  for (const cell of cells) {
    const td = el("td");
    td.append(...[].concat(cell));
    tr.append(td);
  }
  return tr;
}
function button(label, onclick) {
  return el("button", label, { className: "plain", onclick });
}
function options(select, pairs) {
  if (select.options.length) return;
  for (const [value, label] of pairs) select.append(el("option", label, { value }));
}

async function post(path, body) {
  const res = await fetch(path, { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify(body || {}) });
  const data = await res.json();
  $("message").textContent = data.message;
  $("message").className = res.ok ? "" : "bad";
  render(data.state);
}

function render(state) {
  options($("engineer"), state.engineers.map(e => [e.name, `${e.name} (${e.team})`]));
  options($("approver"), state.engineers.map(e => [e.name, `${e.name} (${e.team})`]));
  options($("resource"), state.resources.map(r => [r.id, `${r.label}${r.needsApproval ? " (needs approval)" : ""}`]));

  $("leases").replaceChildren(...state.leases.slice().reverse().map(l => {
    const actions = [];
    if (l.state === "waiting for approval") {
      actions.push(button("Approve", () => post("/api/approve", { lease: l.id, approver: $("approver").value })));
    } else {
      actions.push(button("Connect", () => post("/api/use", { lease: l.id })));
      if (l.state === "active") actions.push(" ", button("Revoke", () => post("/api/revoke", { lease: l.id })));
    }
    return row(l.id, `${l.engineer} → ${l.resource}, ${l.minutes} min`, el("code", l.credential || "none yet"), l.state, actions);
  }));

  $("classes").replaceChildren(...state.classes.map(c =>
    el("span", c.eliminated ? `${c.name}: closed` : `${c.name}: ${c.open} open`, { className: c.eliminated ? "chip done" : "chip" })));

  $("services").replaceChildren(...state.services.map(s => {
    const step = (label, action) => button(label, () => { snippet = s.name; post("/api/migrate", { service: s.name, action }); });
    const next = s.stage === "long-lived" ? [step("Add new path", "add"), " ", step("Revoke old secret", "revoke")]
      : s.stage === "both work" ? [step("Move next caller", "move"), " ", step("Revoke old secret", "revoke")]
      : [el("strong", "Old secret revoked")];
    return row([el("strong", s.name), el("div", `${s.team} team`)], [s.holds, el("div", `Target: ${s.target}`)],
      s.callers.map(c => el("div", `${c.name}: ${c.moved ? "moved" : "old secret"}`)), next);
  }));

  const chosen = state.services.find(s => s.name === snippet && s.terraform);
  $("terraform").replaceChildren(...(chosen ? [el("p", `Terraform generated for ${chosen.name}:`), el("pre", chosen.terraform)] : []));

  $("chain").textContent = state.logBrokenAt ? `(broken at entry ${state.logBrokenAt})` : "(hash chain verified)";
  $("log").replaceChildren(...state.log.slice(-12).reverse().map(e =>
    row(e.n, e.at, e.actor, el("span", e.action, { className: e.ok ? "" : "no" }), e.detail, el("code", e.hash))));
}

$("get").onclick = () => post("/api/request", { engineer: $("engineer").value, resource: $("resource").value, reason: $("reason").value, minutes: Number($("minutes").value) });
$("skip").onclick = () => post("/api/skip");
$("reset").onclick = () => { snippet = ""; post("/api/reset"); };
fetch("/api/state").then(r => r.json()).then(render);
