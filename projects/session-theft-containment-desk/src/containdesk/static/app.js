const $ = (id) => document.getElementById(id);
const unchecked = new Set();
let state, busy = false, turn = 0;

// One incident per browser tab. It survives a reload and goes away with the tab.
function visitId() {
  const fresh = Array.from(crypto.getRandomValues(new Uint8Array(16)), (b) => b.toString(16).padStart(2, "0")).join("");
  try {
    if (!sessionStorage.getItem("visit")) sessionStorage.setItem("visit", fresh);
    return sessionStorage.getItem("visit");
  } catch {
    return fresh;
  }
}
const visit = visitId();

function el(tag, text, cls) {
  const n = document.createElement(tag);
  if (text !== undefined) n.textContent = text;
  if (cls) n.className = cls;
  return n;
}

function table(node, head, rows) {
  const h = el("tr");
  head.forEach((t) => h.append(el("th", t)));
  node.replaceChildren(h, ...rows.map((cells) => {
    const tr = el("tr");
    cells.forEach((c, i) => {
      const td = el("td");
      td.dataset.label = head[i];
      td.append(c);
      tr.append(td);
    });
    return tr;
  }));
}

const STATUS = {
  sent: ["Accepted, unconfirmed", "warn"],
  unknown: ["Unknown: no reply", "bad"],
  there: ["Still there", "bad"],
  verified: ["Confirmed gone", "good"],
};

function box(h) {
  const label = el("label");
  const input = el("input");
  input.type = "checkbox";
  input.checked = h.approved || (["investigated", "ran"].includes(state.stage) && !unchecked.has(h.id));
  input.disabled = h.sent || h.status === "verified" || !["investigated", "approved", "ran"].includes(state.stage);
  input.dataset.id = h.id;
  input.onchange = () => (input.checked ? unchecked.delete(h.id) : unchecked.add(h.id));
  label.append(input, " " + h.do);
  return label;
}

function status(h) {
  const [text, cls] = STATUS[h.status] ||
    (state.stage === "approved" || state.stage === "ran"
      ? [h.approved ? "Approved" : "Not approved", h.approved ? "warn" : "bad"]
      : ["Open", "bad"]);
  return el("span", text, "pill " + cls);
}

function render() {
  $("incident").textContent = `${state.incident} · ${state.stage === "closed" ? "closed" : "active"} · ${state.account}`;
  table($("sightings"), ["Time", "What happened", "Device", "Address"],
    state.sightings.map((e) => [e.time, e.what, e.device, e.ip]));
  $("found").hidden = state.stage === "new";
  $("start").hidden = state.stage !== "new";
  $("has").textContent = state.stage === "closed" ? "What the attacker had" : "What the attacker still has";
  if (state.plan.length) {
    $("digest").textContent = state.digest;
    table($("plan"), ["Attacker has", "Action to approve", "Permission needed", "Live state"], state.plan.map((h) => {
      const holds = el("div", h.holds);
      holds.append(el("small", `${h.target} · evidence ${h.event}`));
      return [holds, box(h), el("code", h.scope), status(h)];
    }));
  }
  const s = state.summary;
  $("source").textContent = s ? `Written by ${s.source}. ${s.checked}.` : "";
  $("claims").replaceChildren(...(s ? s.claims : []).map((c) => el("li", `${c.text} [${c.events.join(", ")}]`)));
  table($("events"), ["Id", "Time", "Source", "Event"],
    state.events.filter((e) => e.account === state.account).map((e) => {
      const what = el("div", e.what);
      if (e.untrusted) what.append(el("small", "Outsider text, treated as data. " + e.untrusted, "untrusted"));
      return [e.id, e.time, e.source, what];
    }));
  $("quiet").textContent = "Did not fire: " + state.quiet.map((e) => `${e.time} ${e.what}`).join("; ") +
    ". Same laptop and company addresses, so no alert.";
  $("audit").replaceChildren(...state.audit.map((a) => el("li", `${a.at} ${a.who}: ${a.what}`)));
  $("closed").hidden = !state.report;
  $("report").textContent = state.report || "";

  const leftOut = state.stage === "ran" && state.plan.some((h) => !h.sent && h.status !== "verified");
  const unclear = state.plan.some((h) => h.sent && h.status !== "verified");
  const next = leftOut && !unclear ? "approve" : { new: "investigate", investigated: "approve", approved: "run", ran: "check" }[state.stage];
  const can = {
    investigate: state.stage === "new",
    approve: ["investigated", "approved"].includes(state.stage) || leftOut,
    run: state.stage === "approved",
    check: state.stage === "ran",
  };
  const done = state.stage === "ran" && state.plan.every((h) => h.status === "verified");
  for (const id of ["investigate", "approve", "run", "check"]) {
    $(id).disabled = busy || !can[id];
    $(id).classList.toggle("next", id === next && !done);
  }
  // Always pressable: the refusal is the point, and it names what is still open.
  $("close").disabled = busy || state.stage === "closed";
  $("close").classList.toggle("next", done);
}

async function call(path, body) {
  const mine = ++turn;
  busy = true;
  if (state) render();
  $("message").textContent = path === "investigate" ? "Reading the events. This can take 15 seconds." : "Working...";
  $("message").className = "";
  try {
    const res = await fetch("api/" + path, {
      method: path === "state" ? "GET" : "POST",
      headers: { "content-type": "application/json", "x-visit": visit },
      body: body ? JSON.stringify(body) : undefined,
      signal: AbortSignal.timeout(25000),
    });
    const answer = await res.json();
    if (mine !== turn) return;
    if (!answer.plan) throw new Error("not a desk answer");
    state = answer;
    $("message").textContent = state.message;
    $("message").className = res.ok ? "" : "refused";
  } catch {
    if (mine !== turn) return;
    $("message").textContent = "The desk did not answer. Check your connection and reload the page.";
    $("message").className = "refused";
  }
  busy = false;
  if (state) render();
}

for (const id of ["investigate", "run", "check", "close"]) $(id).onclick = () => call(id);
$("reset").onclick = () => { unchecked.clear(); call("reset"); };
$("approve").onclick = () => call("approve", {
  digest: state.digest,
  actions: [...document.querySelectorAll("#plan input:checked")].map((i) => i.dataset.id),
});
call("state");
