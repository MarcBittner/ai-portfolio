const POLICIES = { retry: "Retry on timeout", check: "Read back, then retry", keyed: "Same key, read back, else hand off" };
const FAULTS = {
  none: "Nothing breaks", lost_reply: "Write succeeds, reply is lost", never_arrived: "Request never arrives",
  late_commit: "Reply lost, write lands late", outage: "Write succeeds, then system goes down",
};
const NAMES = { create_return_label: "Return label", issue_refund: "Refund of $84.00", send_confirmation_text: "Confirmation text" };
const WHO = { caller: "Caller", agent: "Agent", tool: "Tool", system: "System" };
const chosen = { policy: "retry", fault: "lost_reply" };
let call = null;
let latest = 0;

const $ = (id) => document.getElementById(id);
function el(tag, text, cls) {
  const node = document.createElement(tag);
  if (text !== undefined) node.textContent = text;
  if (cls) node.className = cls;
  return node;
}

async function api(path, body) {
  const res = await fetch(path, body === undefined ? {} : {
    method: "POST", headers: { "content-type": "application/json" }, body: JSON.stringify(body),
  });
  const data = await res.json().catch(() => ({}));
  if (!res.ok) throw Object.assign(new Error(data.detail || "Request failed"), { status: res.status });
  return data;
}

function fail(e) {
  $("error").textContent = e.message;
  $("error").hidden = false;
}

function headline(c) {
  const v = c.verdict, n = c.ledger;
  if (v.duplicates.includes("issue_refund")) {
    return ["bad", "The caller heard one refund. The order system paid two.", "$168.00 left the account for an $84.00 return."];
  }
  if (v.duplicates.length) {
    const what = v.duplicates.map((s) => NAMES[s].toLowerCase()).join(" and ");
    return ["bad", `The caller heard one ${what}. The order system made two.`, "A silent retry wrote it again."];
  }
  if (v.untrue.length) {
    const what = NAMES[v.untrue[0]].toLowerCase();
    return ["bad", `The caller was told the ${what} failed. It had gone through.`, "They will call back and ask for it again."];
  }
  if (v.open) {
    return ["warn", "Not confirmed, and the agent said so. A person owns it now.", "Nothing was claimed that the order system cannot back up."];
  }
  return ["good", "Every write happened once, and everything the agent said is true.",
    `${n.issue_refund} refund, ${n.create_return_label} label, ${n.send_confirmation_text} text.`];
}

function render() {
  const c = call;
  const [tone, title, detail] = headline(c);
  $("verdict").className = tone;
  $("verdict").replaceChildren(el("strong", title), el("span", `${detail} Longest silence on the line: ${c.longest_silence} s.`));

  $("events").replaceChildren(...c.events.map((e) => {
    const li = el("li", undefined, e.kind + (e.failed ? " failed" : ""));
    li.append(el("span", `${e.t.toFixed(1)} s ${WHO[e.kind]}`, "who"), el("span", e.text));
    return li;
  }));
  $("line").textContent = c.line_source === "model"
    ? `Refund line written by a language model. ${c.line_note}.`
    : `Refund line is the fixed rule-based one. ${c.line_note}.`;

  const head = el("tr");
  head.append(el("th", "Write"), el("th", "Records"), el("th", "Agent told the caller"));
  const rows = Object.entries(c.ledger).map(([step, count]) => {
    const said = c.events.filter((e) => e.step === step).pop();
    const words = { done: "done", not_done: "it failed", unconfirmed: "not confirmed" };
    const tr = el("tr", undefined, count > 1 || c.verdict.untrue.includes(step) ? "bad" : "");
    tr.append(el("td", NAMES[step]), el("td", String(count)), el("td", said ? words[said.claim] : "nothing"));
    return tr;
  });
  $("ledger").replaceChildren(head, ...rows);

  $("handoff").hidden = !c.pending;
  if (c.pending) {
    $("handoff-text").textContent = `${NAMES[c.pending]} on order R-20417 is unconfirmed. The original key is on file, so it can be finished without doing it twice.`;
  }
}

async function replay() {
  const mine = ++latest;
  $("error").hidden = true;
  $("handoff-note").textContent = "";
  try {
    const result = await api("api/calls", { ...chosen, fault_step: $("step").value });
    if (mine !== latest) return;
    call = result;
    render();
  } catch (e) { fail(e); }
}

async function reconcile(up) {
  $("error").hidden = true;
  try {
    call = await api(`api/calls/${call.id}/reconcile`, { order_system_up: up });
    render();
    if (!call.pending) $("verdict").scrollIntoView({ block: "nearest" });
  } catch (e) {
    if (e.status === 424) $("handoff-note").textContent = `424: ${e.message}`;
    else fail(e);
  }
}

async function runCheck() {
  $("error").hidden = true;
  try {
    const { rules } = await api("api/check");
    const table = el("table");
    const head = el("tr");
    ["Rule", "Verdict", "Paid twice", "Other doubles", "Untrue to caller", "Handed off", "Longest silence"]
      .forEach((h) => head.append(el("th", h)));
    table.append(head, ...rules.map((r) => {
      const tr = el("tr", undefined, r.ship ? "good" : "bad");
      [r.label, r.ship ? "Can ship" : "Do not ship", r.paid_twice, r.other_duplicates, r.untrue, r.handed_off, `${r.longest_silence} s`]
        .forEach((v) => tr.append(el("td", String(v))));
      return tr;
    }));
    const box = el("div", undefined, "scroll");
    box.append(table);
    $("check").replaceChildren(box, el("p", "Counts are calls out of 13.", "small"));
  } catch (e) { fail(e); }
}

function choices(name, options) {
  for (const [value, label] of Object.entries(options)) {
    const b = el("button", label);
    b.type = "button";
    b.setAttribute("aria-pressed", String(chosen[name] === value));
    b.addEventListener("click", () => {
      chosen[name] = value;
      for (const other of $(name).querySelectorAll("button")) other.setAttribute("aria-pressed", String(other === b));
      replay();
    });
    $(name).append(b);
  }
}

choices("policy", POLICIES);
choices("fault", FAULTS);
$("step").addEventListener("change", replay);
$("try-now").addEventListener("click", () => reconcile(false));
$("back").addEventListener("click", () => reconcile(true));
$("run-check").addEventListener("click", runCheck);
$("reset").addEventListener("click", async () => {
  try { await api("api/reset", {}); } catch (e) { fail(e); return; }
  location.reload();
});
replay();
