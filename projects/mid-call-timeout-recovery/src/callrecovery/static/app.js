const POLICIES = { retry: "Retry on timeout", check: "Read back, then retry", keyed: "Same key, read back, else hand off" };
const RULES = {
  retry: "Sends the write again, up to three times in all, and says nothing while it waits.",
  check: "Looks the write up. If it is not there, sends it again.",
  keyed: "Every write carries an idempotency key. After a timeout: look it up, resend with the same key, and hand off if it still cannot tell.",
};
const FAULTS = {
  none: "Nothing breaks", never_arrived: "Request never arrives", lost_reply: "Write succeeds, reply is lost",
  late_commit: "Reply lost, write lands late", outage: "Write succeeds, then system goes down",
};
const NAMES = { create_return_label: "Return label", issue_refund: "Refund of $84.00", send_confirmation_text: "Confirmation text" };
const WHO = { caller: "Caller", agent: "Agent", tool: "Tool", system: "System" };
const START = { policy: "retry", fault: "lost_reply" };
const PRICE = 84;
const chosen = { ...START };
let call = null;
let latest = 0;
let reconciled = false;

const $ = (id) => document.getElementById(id);
function el(tag, text, cls) {
  const node = document.createElement(tag);
  if (text !== undefined) node.textContent = text;
  if (cls) node.className = cls;
  return node;
}

async function api(path, body) {
  const quiet = "This demo's server did not answer. Wait a few seconds and press the button again.";
  let res, data;
  try {
    res = await fetch(path, {
      signal: AbortSignal.timeout(10000),
      ...(body === undefined ? {} : { method: "POST", headers: { "content-type": "application/json" }, body: JSON.stringify(body) }),
    });
    data = await res.json();
  } catch { throw new Error(quiet); }
  if (!res.ok) throw Object.assign(new Error(typeof data.detail === "string" ? data.detail : quiet), { status: res.status });
  return data;
}

function fail(e, more = "") {
  $("error").textContent = e.message + more;
  $("error").hidden = false;
  $("error").scrollIntoView({ block: "nearest" });
}

function headline(c) {
  const v = c.verdict, n = c.ledger;
  if (v.duplicates.includes("issue_refund")) {
    return ["bad", "The caller heard about one refund. The order system paid two.",
      `$${(PRICE * n.issue_refund).toFixed(2)} left the account for an $${PRICE.toFixed(2)} return.`];
  }
  if (v.duplicates.length) {
    const what = v.duplicates.map((s) => NAMES[s].toLowerCase()).join(" and ");
    return ["bad", `The caller heard about one ${what}. The order system made two.`, "The retry wrote it again."];
  }
  if (v.untrue.length) {
    const what = NAMES[v.untrue[0]].toLowerCase();
    return ["bad", `The caller was told the ${what} failed. It had gone through.`, "The agent also asked them to call back."];
  }
  if (v.open) {
    return ["warn", "The agent cannot confirm it, and says so. A person takes over.", "The caller was not told it worked, and not told it failed."];
  }
  return ["good", "Every write happened once, and everything the agent said is true.",
    `${n.issue_refund} refund, ${n.create_return_label} label, ${n.send_confirmation_text} text.`];
}

function nextStep(c) {
  if (c.pending) return "Next: finish the call by hand in the box below.";
  if (reconciled) return "Next: press “Run release check” to try every failure on all three rules.";
  if (c.policy !== "keyed") return `Next: press “${POLICIES.keyed}” to replay this call.`;
  if (chosen.fault !== "outage") return `Next: press “${FAULTS.outage}”, the case no retry can settle.`;
  return "";
}

function render() {
  const c = call;
  const [tone, title, detail] = headline(c);
  $("verdict").className = tone;
  $("verdict").replaceChildren(el("strong", title), el("span", `${detail} Longest silence on the line: ${c.longest_silence} s.`));
  $("next").textContent = nextStep(c);

  $("events").replaceChildren(...c.events.map((e) => {
    const li = el("li", undefined, e.kind + (e.failed ? " failed" : ""));
    li.append(el("span", `${e.after ? "After call" : `${e.t.toFixed(1)} s`} ${WHO[e.kind]}`, "who"), el("span", e.text));
    return li;
  }));
  const source = { model: "A language model worded the refund line. ", rule: "The refund line is fixed text, not a model's. ", none: "" };
  $("line").textContent = `${source[c.line_source]}${c.line_note}.`;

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
    $("handoff-text").textContent = `${NAMES[c.pending]} on order R-20417 is unconfirmed. The key is on file, so you can finish it without doing it twice.`;
  }
}

async function replay() {
  const mine = ++latest;
  reconciled = false;
  $("rule").textContent = RULES[chosen.policy];
  $("result").setAttribute("aria-busy", "true");
  $("error").hidden = true;
  $("handoff-note").textContent = "";
  try {
    const result = await api("api/calls", { ...chosen, fault_step: $("step").value });
    if (mine !== latest) return;
    call = result;
    render();
    // On a phone the choices can push the result off the screen. The first load stays at the top.
    if (mine > 1) $("next").scrollIntoView({ block: "nearest" });
  } catch (e) {
    if (mine === latest) fail(e, call ? " The call below is the previous one." : "");
  } finally {
    if (mine === latest) $("result").removeAttribute("aria-busy");
  }
}

async function reconcile(up) {
  const { id } = call;
  $("error").hidden = true;
  $("handoff-note").textContent = "";
  try {
    const result = await api(`api/calls/${id}/reconcile`, { order_system_up: up });
    if (call.id !== id) return;
    call = result;
    reconciled = true;
    render();
    $("verdict").scrollIntoView({ block: "nearest" });
  } catch (e) {
    if (call.id !== id) return;
    if (e.status === 424) $("handoff-note").textContent = `${e.message} (HTTP 424)`;
    else if (e.status === 404) {
      await replay();
      if (call.id !== id) $("handoff-note").textContent = "The server had dropped this call, so it was replayed. Press the button again.";
    } else fail(e);
  }
}

// One request per press, so a double click cannot answer a success with an error.
function press(id, work) {
  $(id).addEventListener("click", async () => {
    const buttons = id === "run-check" || id === "reset" ? [$(id)] : [$("try-now"), $("back")];
    buttons.forEach((b) => { b.disabled = true; });
    try { await work(); } finally { buttons.forEach((b) => { b.disabled = false; }); }
  });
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
    if (reconciled) $("next").textContent = "";
    $("check").replaceChildren(el("p", "Swipe the table sideways for all columns.", "small swipe"), box, el("p", `Counts are calls, out of ${rules[0].calls} for each rule. A handed-off call is finished by a person.`, "small"));
  } catch (e) { fail(e); }
}

function mark(name) {
  for (const b of $(name).querySelectorAll("button")) b.setAttribute("aria-pressed", String(b.dataset.value === chosen[name]));
}

function choices(name, options) {
  for (const [value, label] of Object.entries(options)) {
    const b = el("button", label);
    b.type = "button";
    b.dataset.value = value;
    b.addEventListener("click", () => {
      chosen[name] = value;
      mark(name);
      replay();
    });
    $(name).append(b);
  }
  mark(name);
}

choices("policy", POLICIES);
choices("fault", FAULTS);
$("step").addEventListener("change", replay);
press("try-now", () => reconcile(false));
press("back", () => reconcile(true));
press("run-check", runCheck);
press("reset", async () => {
  try { if (call) await api("api/reset", { call_id: call.id }); } catch (e) { fail(e); return; }
  Object.assign(chosen, START);
  mark("policy");
  mark("fault");
  $("step").value = "issue_refund";
  $("check").replaceChildren();
  await replay();
  scrollTo(0, 0);
});
replay();
