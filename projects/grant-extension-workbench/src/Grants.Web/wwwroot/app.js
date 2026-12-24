const $ = (id) => document.getElementById(id);
const money = (n) => n.toLocaleString("en-US", { maximumFractionDigits: 2 });
const statusName = { 1: "Draft", 2: "Under review", 3: "Awarded" };
let state;

function el(tag, text, cls) {
  const node = document.createElement(tag);
  if (text !== undefined) node.textContent = text;
  if (cls) node.className = cls;
  return node;
}

async function api(path, body) {
  const res = await fetch(path, {
    method: body === undefined ? "GET" : "POST",
    headers: { "Content-Type": "application/json", "X-Demo-User": $("who").value || "morgan" },
    body: body === undefined || body === null ? undefined : JSON.stringify(body),
  });
  const text = await res.text();
  try { return text ? JSON.parse(text) : {}; }
  catch { return { ok: false, message: "The server did not answer (" + res.status + "). Try again." }; }
}

function say(result) {
  const msg = $("msg");
  msg.hidden = false;
  msg.textContent = result.message + (result.ok ? "" : " Nothing was written.");
  msg.className = result.ok ? "" : "bad";
}

function showSteps(result) {
  if (!result.steps) return;
  $("pipeline").hidden = false;
  $("corr").textContent = "Correlation id " + result.correlation + (result.ok ? " · committed" : " · rolled back");
  $("steps").replaceChildren(...result.steps.map((s) => {
    const li = el("li");
    li.append(el("span", s.kind === "code" ? "code" : "configuration", "tag " + s.kind), el("strong", s.name),
      el("span", " · " + s.stage + " · "), el("span", s.ok ? "passed" : "refused", s.ok ? "yes" : "no"));
    if (s.trace.length) li.append(el("pre", s.trace.join("\n")));
    return li;
  }));
}

function button(label, run) {
  const b = el("button", label);
  b.type = "button";
  b.onclick = async () => { const r = await run(); say(r); showSteps(r); await load(); };
  return b;
}

async function load() {
  state = await api("/api/state");
  if (!$("who").options.length) {
    $("who").replaceChildren(...state.users.map((u) => new Option(u.name + " · " + u.role + ", " + u.unit, u.key)));
    $("who").value = "morgan";
  }
  $("code").checked = state.customCode;
  $("programs").replaceChildren(...state.opportunities.map((o) => {
    const card = el("div", undefined, "card");
    const meter = el("meter");
    meter.max = o.budget; meter.value = Math.min(o.committed, o.budget);
    const left = o.budget - o.committed;
    card.append(el("b", o.name), meter,
      el("div", left < 0 ? "Over budget by " + money(-left) : money(left) + " left of " + money(o.budget), left < 0 ? "over" : ""),
      el("div", "Ceiling " + money(o.ceiling) + " · closes " + o.closes, "muted"));
    return card;
  }));
  $("rows").replaceChildren(...state.applications.map((a) => {
    const tr = el("tr");
    const status = el("td", statusName[a.status]);
    if (a.payments.length) status.append(el("div", "4 payments: " + a.payments.map(money).join(" · "), "muted"));
    const actions = el("td");
    if (a.status === 1) actions.append(button("Submit", () => api("/api/submit/" + a.id, null)));
    else actions.append(button("Approve award", () => api("/api/approve/" + a.id, null)));
    tr.append(el("td", a.name), el("td", money(a.requested), "num"), status, el("td", a.enteredBy), actions);
    return tr;
  }));
  const chosen = $("opportunity").value;
  $("opportunity").replaceChildren(...state.opportunities.map((o) => new Option(o.name + " (closes " + o.closes + ")", o.id)));
  if (chosen) $("opportunity").value = chosen;
  checkForm();
}

// The parts of Xrm formContext that the form script uses.
const formContext = {
  getAttribute: (name) => ({ getValue: () => Number($(name).value) }),
  getControl: (name) => {
    const note = $(name === "grt_requestedamount" ? "ceiling" : "match");
    return { setNotification: (t) => { note.textContent = t; }, clearNotification: () => { note.textContent = ""; } };
  },
};

function checkForm() {
  const o = state && state.opportunities.find((x) => x.id === $("opportunity").value);
  if (o) window.Grants.onAmountChange({ getFormContext: () => formContext }, o.ceiling);
}

document.querySelectorAll("nav button").forEach((b) => {
  b.onclick = () => {
    document.querySelectorAll("nav button").forEach((x) => x.classList.toggle("on", x === b));
    document.querySelectorAll("main section").forEach((s) => { s.hidden = s.id !== b.dataset.tab; });
    $("msg").hidden = true;
    if (b.dataset.tab === "apps") $("apps").append($("pipeline"));
    if (b.dataset.tab === "new") $("newpipe").append($("pipeline"));
    $("pipeline").hidden = true;
  };
});
["grt_requestedamount", "grt_matchamount", "opportunity"].forEach((id) => { $(id).oninput = checkForm; });
$("who").onchange = () => { $("msg").hidden = true; $("pipeline").hidden = true; load(); };
$("code").onchange = async () => { await api("/api/extensions", { on: $("code").checked }); load(); };
$("reset").onclick = async () => { await api("/api/reset", null); $("msg").hidden = true; $("pipeline").hidden = true; load(); };
$("form").onsubmit = async (e) => {
  e.preventDefault();
  const r = await api("/api/applications", {
    name: $("grt_name").value, taxId: $("grt_taxid").value, opportunity: $("opportunity").value,
    requested: Number($("grt_requestedamount").value), match: Number($("grt_matchamount").value),
  });
  say(r); showSteps(r); await load();
};
$("run").onclick = async () => {
  const checks = await api("/api/checks");
  $("score").textContent = checks.filter((c) => c.passed).length + " of " + checks.length + " passed";
  $("checkrows").replaceChildren(...checks.map((c) => {
    const tr = el("tr");
    tr.append(el("td", c.name), el("td", c.passed ? "passed" : "failed", c.passed ? "yes" : "no"), el("td", c.observed));
    return tr;
  }));
};
api("/api/fitgap").then((rows) => $("fitrows").replaceChildren(...rows.map((r) => {
  const tr = el("tr");
  tr.append(el("td", r.id), el("td", r.need), el("td", r.built), el("td", r.why));
  return tr;
})));
load();
