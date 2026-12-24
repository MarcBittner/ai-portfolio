const $ = (selector) => document.querySelector(selector);
let state = null;
let checkedVersion = null;
// Raised by each new action, so a slow answer to an older one is dropped.
let turn = 0;

function el(tag, attributes = {}, ...children) {
  const node = document.createElement(tag);
  Object.assign(node, attributes);
  node.append(...children.filter((child) => child !== null));
  return node;
}

async function call(path, body) {
  let response;
  try {
    response = await fetch(path, {
      signal: AbortSignal.timeout(15000),
      ...(body === undefined ? {} : {
        method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify(body),
      }),
    });
  } catch {
    throw new Error("The demo server did not answer. Wait a moment and press the button again.");
  }
  const data = await response.json().catch(() => ({}));
  if (!response.ok) {
    const detail = typeof data.detail === "string" ? data.detail : "The demo server could not do this. Press the button again.";
    throw new Error(detail[0].toUpperCase() + detail.slice(1));
  }
  return data;
}

function setVerdict(kind, title, text) {
  const box = $("#verdict");
  box.className = `verdict ${kind}`;
  box.replaceChildren(el("strong", { textContent: title }), el("span", { textContent: text }));
}

function headline(report) {
  if (report.verdict === "BLOCKED") {
    return ["bad", "BLOCKED: opens a path outside the approved conduits", "Do not push this to the firewall."];
  }
  if (report.verdict === "PASS") {
    return ["good", "PASS: the job can be done inside the conduits", "Nothing opens outside a conduit, and the required flows still work."];
  }
  if (report.verdict === "NO CHANGE") {
    return ["idle", "NO CHANGE: this text changes nothing", "Paste a change, or press Back to the request."];
  }
  const why = report.flows.some((f) => !f.ok) ? "a flow the plant needs would stop"
    : !report.need.met ? "the job on the ticket still cannot be done"
      : report.unplaced.length ? "an address is in no known zone"
        : "a new rule never matches";
  return ["warn", `NOT READY: ${why}`, report.unplaced.length ? "Do not push it yet. The reason is below." : "Nothing opens outside a conduit, but do not push it yet."];
}

const policyName = (p) => `policy ${p.id}${p.name ? ` ${p.name}` : ""}`;

function finding(v) {
  const e = v.example;
  const port = e.proto === "icmp" ? "ping" : `${e.proto}/${e.port}`;
  const why = v.bypasses_dmz
    ? `${v.from_zone} reaches ${v.to_zone} directly and skips the industrial DMZ.`
    : v.conduit
      ? `Wider than conduit ${v.conduit}.`
      : `There is no approved conduit from ${v.from_zone} to ${v.to_zone}.`;
  const count = `${v.addresses.toLocaleString("en-US")} ${v.addresses === 1 ? "address" : "addresses"}`;
  return el("div", { className: "finding" },
    el("div", { className: "packet", textContent: `${e.src} → ${e.dst} ${port}` }),
    el("div", { className: "packet", textContent: `accepted by ${policyName({ id: v.policy_id, name: v.policy_name })}` }),
    el("div", { textContent: why }),
    el("div", { textContent: `Opens: ${v.services}.` }),
    el("div", { textContent: `Reaches ${count}${v.reaches.length ? `, with ${v.reaches.join(", ")}` : ""}.` }));
}

function idleText(p) {
  const name = `Policy ${p.id}${p.name ? ` ${p.name}` : ""}`;
  return p.hidden_by.length
    ? `${name} never matches a packet. Policy ${p.hidden_by.join(", ")} above it takes the traffic first.`
    : `${name} never matches a packet. Its interfaces and addresses do not fit the zones at the top of the page.`;
}

function tick(ok, text) {
  return el("li", { className: ok ? "ok" : "no", textContent: `${ok ? "✓" : "✗"} ${text}` });
}

function showReport(report) {
  setVerdict(...headline(report));
  const need = report.need.met
    ? `Ticket: the integrator reaches the fill PLC ${report.need.via}`
    : "Ticket: NOT met. The integrator cannot reach the fill PLC";
  $("#details").replaceChildren(
    ...report.violations.map(finding),
    ...report.never_matches.map((p) => el("div", { className: "finding", textContent: idleText(p) })),
    ...report.unplaced.map((u) => el("div", { className: "finding",
      textContent: `Policy ${u.id}${u.name ? ` ${u.name}` : ""} uses ${u.address}, which is not inside the subnet of ${u.interfaces.join(", ")}. This check has no routing table, so it cannot say where that leads.` })),
    el("ul", { className: "ticks" }, tick(report.need.met, need),
      ...report.flows.map((f) => tick(f.ok, `Required: ${f.name}, ${f.src} → ${f.dst} ${f.service}`))),
    el("h2", { textContent: "Policy order after this change" }),
    el("ol", { className: "order" }, ...report.order.map((p) => el("li", { className: p.changed ? "changed" : "" },
      el("b", { textContent: p.id }), el("span", { textContent: `${p.name || "(no name)"}${p.changed ? " (new or edited)" : ""}` }),
      el("span", { className: p.action === "accept" ? "" : "deny", textContent: p.action })))));
  $("#apply-box").hidden = report.verdict !== "PASS";
}

function showMatrix(cells, title) {
  $("#matrix-title").textContent = title;
  const zones = state.zones;
  const zoneHead = (z) => el("th", {}, el("b", { textContent: z.shown }), ` ${z.label}`);
  const rows = zones.map((from) => el("tr", {}, zoneHead(from),
    ...zones.map((to) => {
      if (from.key === to.key) return el("td", { className: "self" });
      const cell = cells[`${from.key}>${to.key}`];
      return el("td", { className: cell, textContent: cell === "violation" ? "VIOLATION" : cell });
    })));
  $("#matrix").replaceChildren(el("tr", {}, el("th", { textContent: "from ↓ to →" }), ...zones.map(zoneHead)), ...rows);
}

function table(selector, columns, rows) {
  $(selector).replaceChildren(el("tr", {}, ...columns.map((c) => el("th", { textContent: c }))),
    ...rows.map((row) => el("tr", {}, ...row.map((v) => el("td", { textContent: Array.isArray(v) ? v.join(", ") : v })))));
}

function showState() {
  $("#ticket-title").textContent = `${state.ticket.id}: ${state.ticket.title}`;
  $("#ticket-asks").textContent = state.ticket.asks;
  $("#zones").replaceChildren(...state.zones.map((z) => el("li", { className: z.level > 3.5 ? "it" : z.level === 3.5 ? "dmz" : "ot" },
    el("b", { textContent: `${z.shown} ${z.label}` }), el("small", { textContent: `${z.interface} ${z.subnet}` }))));
  table("#policies", ["ID", "Name", "From", "To", "Source", "Destination", "Service", "Action"],
    state.policies.map((p) => [p.id, p.name, p.srcintf, p.dstintf, p.srcaddr, p.dstaddr, p.service,
      p.status === "enable" ? p.action : `${p.action} (disabled)`]));
  const label = Object.fromEntries(state.zones.map((z) => [z.key, z.label]));
  table("#conduits", ["Conduit", "Zones", "Allows"],
    state.conduits.map((c) => [c.name, `${label[c.from]} → ${label[c.to]}`, c.text]));
  table("#objects", ["Name", "Value"], state.objects.map((o) => [o.name, o.value]));
}

function clearResult() {
  turn += 1;
  checkedVersion = null;
  $("#apply-box").hidden = true;
  $("#details").replaceChildren();
  $("#applied").replaceChildren();
  setVerdict("idle", "Not checked yet", "Press Check change.");
}

function toResult() {
  if (window.innerWidth <= 860) $("#result").scrollIntoView({ block: "start" });
}

async function check() {
  if (!state) return start();
  clearResult();
  const mine = turn;
  setVerdict("idle", "Checking", "");
  try {
    const report = await call("/api/check", { change: $("#change").value });
    if (mine !== turn) return;
    if (report.version !== state.version) {
      // Another tab applied a change, or the server restarted.
      state = await call("/api/state");
      if (mine !== turn) return;
      showState();
    }
    checkedVersion = report.version;
    showReport(report);
    showMatrix(report.matrix, "Zone to zone, after this change");
  } catch (error) {
    if (mine !== turn) return;
    setVerdict("bad", "Could not check this change", error.message);
  }
  toResult();
}

async function showRunning() {
  const mine = turn;
  const report = await call("/api/check", { change: "" });
  if (mine === turn) showMatrix(report.matrix, "Zone to zone, running config");
}

async function load(next) {
  state = next;
  showState();
  $("#change").value = state.drafts.requested;
  clearResult();
  $("#lookup-result").textContent = "";
  await showRunning();
}

async function start() {
  try {
    await load(await call("/api/state"));
  } catch (error) {
    setVerdict("bad", "Could not load the sample firewall", error.message);
  }
}

$("#check").onclick = check;
$("#change").oninput = clearResult;
for (const button of document.querySelectorAll("[data-draft]")) {
  button.onclick = async () => {
    clearResult();
    const mine = turn;
    try {
      // The drafts name the next free policy number, so they come from the config as it is now.
      const next = await call("/api/state");
      if (mine !== turn) return;
      state = next;
      showState();
      $("#change").value = state.drafts[button.dataset.draft];
    } catch (error) {
      if (mine === turn) setVerdict("bad", "Could not check this change", error.message);
      return;
    }
    check();
  };
}
$("#reset").onclick = async () => {
  try {
    await load(await call("/api/reset", {}));
    setVerdict("idle", "Sample data is back to the start", "Press Check change.");
  } catch (error) {
    setVerdict("bad", "Could not reset", error.message);
  }
};
$("#apply").onclick = async () => {
  const button = $("#apply");
  button.disabled = true;
  try {
    const result = await call("/api/apply", { change: $("#change").value, base_version: checkedVersion });
    clearResult();
    state = result;
    showState();
    $("#change").value = "";
    setVerdict("good", "APPLIED to the sample firewall", "Running policies below shows the new config. The change box is empty again.");
    $("#applied").replaceChildren(el("h2", { textContent: "Rollback script" }),
      el("p", { className: "hint", textContent: "Keep it with the ticket. It turns the new config back into the one before. In this demo, Reset sample data takes you back to the start." }),
      el("pre", { textContent: result.rollback }));
    toResult();
    await showRunning();
  } catch (error) {
    clearResult();
    setVerdict("bad", "Not applied", error.message);
  } finally {
    button.disabled = false;
  }
};
$("#lookup").onsubmit = async (event) => {
  event.preventDefault();
  const form = Object.fromEntries(new FormData(event.target));
  const out = $("#lookup-result");
  const port = form.proto === "icmp" ? 0 : form.port === "" ? null : Number(form.port);
  try {
    const hit = await call("/api/lookup", { ...form, port, change: $("#change").value });
    out.className = hit.action === "accept" ? "yes" : "no";
    out.textContent = `${hit.action.toUpperCase()} by ${hit.policy_id ? policyName({ id: hit.policy_id, name: hit.policy_name }) : "the implicit deny: no policy matches"}`;
  } catch (error) {
    out.className = "no";
    out.textContent = error.message;
  }
};

start();
