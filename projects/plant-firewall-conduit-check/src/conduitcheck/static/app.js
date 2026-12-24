const $ = (selector) => document.querySelector(selector);
let state;
let checkedVersion = null;

function el(tag, attributes = {}, ...children) {
  const node = document.createElement(tag);
  Object.assign(node, attributes);
  node.append(...children.filter((child) => child !== null));
  return node;
}

async function call(path, body) {
  const response = await fetch(path, body === undefined ? {} : {
    method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify(body),
  });
  const data = await response.json().catch(() => ({}));
  if (!response.ok) {
    const detail = typeof data.detail === "string" ? data.detail : "The request was not accepted.";
    throw new Error(detail);
  }
  return data;
}

function setVerdict(kind, title, text) {
  const box = $("#verdict");
  box.className = `verdict ${kind}`;
  box.replaceChildren(el("strong", { textContent: title }), el("span", { textContent: text }));
}

const HEADLINES = {
  BLOCKED: ["BLOCKED: opens a path no conduit allows", "Do not push this to the firewall."],
  INEFFECTIVE: ["NOT READY: no new path, but it does not do the job", "See the ticket and required flows below."],
  PASS: ["PASS: ticket met inside the conduits", "No new path, and required flows still work."],
};

function finding(v) {
  const e = v.example;
  const port = e.proto === "icmp" ? "icmp" : `${e.proto}/${e.port}`;
  const why = v.bypasses_dmz
    ? `${v.from_zone} reaches ${v.to_zone} directly and skips the industrial DMZ.`
    : v.conduit
      ? `${v.from_zone} to ${v.to_zone} is wider than conduit ${v.conduit}.`
      : `No conduit is declared from ${v.from_zone} to ${v.to_zone}.`;
  return el("div", { className: "finding" },
    el("div", { className: "packet", textContent: `${e.src} → ${e.dst} ${port} is ACCEPTED by policy ${v.policy_id} ${v.policy_name}` }),
    el("div", { textContent: why }),
    el("div", { textContent: `Outside the conduit: ${v.services}. ${v.addresses} address(es): ${v.reaches.join(", ") || "unnamed hosts"}.` }));
}

function tick(ok, text) {
  return el("li", { className: ok ? "ok" : "no", textContent: `${ok ? "✓" : "✗"} ${text}` });
}

function showReport(report) {
  setVerdict(report.verdict, ...HEADLINES[report.verdict]);
  const idle = report.never_matches.map((p) => el("div", { className: "finding",
    textContent: `Policy ${p.id} ${p.name} never matches a packet: policy ${p.hidden_by.join(", ") || "(none)"} above it takes the traffic first.` }));
  const need = report.need.met ? `Ticket need met ${report.need.via}` : "Ticket need NOT met: the integrator cannot reach the fill PLC by any path";
  $("#details").replaceChildren(
    ...report.violations.map(finding),
    ...idle,
    el("ul", {}, tick(report.need.met, need), ...report.flows.map((f) => tick(f.ok, `Required: ${f.name} (${f.service})`))),
    el("p", { className: "hint", textContent: "Policy order, top wins: " +
      report.order.map((p) => `${p.changed ? "[new or changed] " : ""}${p.id} ${p.name} (${p.action})`).join(" → ") }));
  $("#apply-box").hidden = report.verdict !== "PASS";
}

function showMatrix(cells) {
  const zones = state.zones;
  const head = el("tr", {}, el("th", { textContent: "from \\ to" }), ...zones.map((z) => el("th", { textContent: `${z.label} L${z.level}` })));
  const rows = zones.map((from) => el("tr", {}, el("th", { textContent: `${from.label} L${from.level}` }),
    ...zones.map((to) => {
      if (from.key === to.key) return el("td", { className: "self", textContent: "" });
      const cell = cells[`${from.key}>${to.key}`];
      return el("td", { className: cell, textContent: cell === "violation" ? "VIOLATION" : cell });
    })));
  $("#matrix").replaceChildren(head, ...rows);
}

function showState() {
  $("#ticket-title").textContent = `${state.ticket.id}: ${state.ticket.title}`;
  $("#ticket-asks").textContent = state.ticket.asks;
  $("#zones").replaceChildren(...state.zones.map((z) => el("li", { className: z.level > 3.5 ? "it" : z.level === 3.5 ? "dmz" : "ot" },
    el("b", { textContent: `L${z.level} ${z.label}` }), el("small", { textContent: z.interface }))));
  const columns = ["ID", "Name", "From", "To", "Source", "Destination", "Service", "Action"];
  $("#policies").replaceChildren(el("tr", {}, ...columns.map((c) => el("th", { textContent: c }))),
    ...state.policies.map((p) => el("tr", {}, ...[p.id, p.name, p.srcintf, p.dstintf, p.srcaddr, p.dstaddr, p.service, p.action]
      .map((v) => el("td", { textContent: Array.isArray(v) ? v.join(", ") : v })))));
  const label = Object.fromEntries(state.zones.map((z) => [z.key, z.label]));
  $("#conduits").replaceChildren(...state.conduits.map((c) =>
    el("li", { textContent: `${c.name}: ${label[c.from]} → ${label[c.to]}, ${c.services}` })));
}

function clearResult() {
  checkedVersion = null;
  $("#apply-box").hidden = true;
  $("#details").replaceChildren();
  $("#applied").replaceChildren();
  setVerdict("idle", "Not checked yet", "Press Check change.");
}

async function check() {
  clearResult();
  try {
    const report = await call("/api/check", { change: $("#change").value });
    checkedVersion = report.version;
    showReport(report);
    showMatrix(report.matrix);
  } catch (error) {
    setVerdict("refused", "Could not check this change", error.message);
  }
}

async function showRunning() {
  showMatrix((await call("/api/check", { change: "" })).matrix);
}

async function load(next) {
  state = next;
  showState();
  $("#change").value = state.drafts.requested;
  clearResult();
  $("#lookup-result").textContent = "";
  await showRunning();
}

$("#check").onclick = check;
$("#change").oninput = clearResult;
for (const button of document.querySelectorAll("[data-draft]")) {
  button.onclick = () => {
    $("#change").value = state.drafts[button.dataset.draft];
    check();
  };
}
$("#reset").onclick = async () => load(await call("/api/reset", {}));
$("#apply").onclick = async () => {
  try {
    const result = await call("/api/apply", { change: $("#change").value, base_version: checkedVersion });
    state = result;
    showState();
    $("#apply-box").hidden = true;
    setVerdict("PASS", "APPLIED to the sample firewall", "Keep this rollback script with the ticket.");
    $("#applied").replaceChildren(el("h2", { textContent: "Rollback" }), el("pre", { textContent: result.rollback }));
    await showRunning();
  } catch (error) {
    clearResult();
    setVerdict("refused", "Not applied", error.message);
  }
};
$("#lookup").onsubmit = async (event) => {
  event.preventDefault();
  const form = Object.fromEntries(new FormData(event.target));
  const out = $("#lookup-result");
  try {
    const hit = await call("/api/lookup", { ...form, port: Number(form.port), change: $("#change").value });
    out.className = hit.action === "accept" ? "ok" : "no";
    out.textContent = `${hit.action.toUpperCase()} by ${hit.policy_id ? `policy ${hit.policy_id} ${hit.policy_name}` : hit.policy_name}`;
  } catch (error) {
    out.className = "no";
    out.textContent = error.message;
  }
};

call("/api/state").then(load).catch((error) => setVerdict("refused", "Could not load", error.message));
