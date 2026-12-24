const $ = (id) => document.getElementById(id);
const NAMES = { status_page: "Status page", customers: "Customer email", leadership: "Leadership" };
const SEND = { status_page: "Publish to status page", customers: "Send to customers", leadership: "Send to leadership" };
const MAIN_BUTTONS = ["check", "rewrite", "signoff", "publish", "reading"];

// Kept per tab, so a reload does not lose the visitor's place or their text.
let saved = {};
try { saved = JSON.parse(sessionStorage.getItem("factcheck")) ?? {}; } catch { /* storage is off or unreadable */ }
const session = saved.session ?? Math.random().toString(36).slice(2) + Date.now().toString(36);
let { run, selected, shownCorrection, drafts = {} } = saved;
let state, busy = false;

function save() {
  try {
    sessionStorage.setItem("factcheck", JSON.stringify({ session, run, selected, shownCorrection,
      drafts: Object.fromEntries(Object.entries(drafts).map(([id, d]) => [id, { ...d, result: [] }])) }));
  } catch { /* storage is off */ }
}

function el(tag, text, cls) {
  const node = document.createElement(tag);
  if (text !== undefined) node.textContent = text;
  if (cls) node.className = cls;
  return node;
}

function fit() {
  const box = $("text");
  box.style.height = "auto";
  box.style.height = `${box.scrollHeight + 2}px`;
}

const current = () => state.incidents.find((i) => i.id === selected);

function draftFor(inc) {
  drafts[inc.id] ??= {
    text: inc.draft,
    audience: "status_page",
    origin: "Draft left by the on-call engineer. Not sent, not checked.",
    result: [],
    next: "check",
  };
  return drafts[inc.id];
}

function banner(cls, title, findings) {
  const box = el("div", undefined, `banner ${cls}`);
  box.append(el("strong", title));
  if (findings?.length) {
    const list = el("ul");
    for (const f of findings) {
      const item = el("li", f.why);
      if (f.sentence) item.append(el("q", f.sentence));
      list.append(item);
    }
    box.append(list);
  }
  return box;
}

function render() {
  if (run !== state.run) {
    // The server restarted, or this copy was dropped or reset: old drafts no longer fit the record.
    const restarted = run !== undefined;
    run = state.run;
    selected = state.incidents[0].id;
    shownCorrection = undefined;
    drafts = {};
    if (restarted) draftFor(current()).result = [banner("warn", "The sample data is back at the start.")];
  }
  const inc = current();
  const d = draftFor(inc);
  if (inc.correction && shownCorrection !== inc.id + inc.correction.audience + inc.correction.sent_at) {
    shownCorrection = inc.id + inc.correction.audience + inc.correction.sent_at;
    Object.assign(d, {
      text: inc.correction.text,
      audience: inc.correction.audience,
      origin: "Rule-based correction, written from the record. Read it, then send it.",
      next: "publish",
    });
  }
  $("clock").textContent = `${state.now} UTC`;
  $("headline").textContent = state.headline;
  $("queue").replaceChildren(...state.incidents.map((i) => {
    const b = el("button");
    b.setAttribute("aria-pressed", i.id === selected);
    const when = i.correction ? "Correction needed" : i.pending ? "Send unconfirmed"
      : i.overdue_minutes ? `Update ${i.overdue_minutes} min overdue` : `Update due ${i.due} UTC`;
    b.append(el("b", `SEV${i.sev} · ${i.title}`),
      el("span", when, i.correction || i.pending || i.overdue_minutes ? "late" : "hint"));
    b.onclick = () => { selected = i.id; render(); };
    return b;
  }));
  $("title").textContent = `SEV${inc.sev} · ${inc.title}`;
  const fix = $("correction");
  fix.hidden = !inc.correction;
  if (inc.correction) {
    const c = inc.correction;
    fix.replaceChildren(...banner("bad",
      `Correction needed: the ${NAMES[c.audience].toLowerCase()} update of ${c.sent_at} UTC is now wrong.`,
      c.reasons).childNodes);
  }
  $("audience").value = d.audience;
  if ($("text").value !== d.text) $("text").value = d.text;
  fit();
  $("origin").textContent = d.origin;
  $("publish").textContent = SEND[d.audience];
  $("signoff").hidden = !inc.needs_legal || d.audience === "leadership" || inc.legal_signoff === d.text;
  for (const id of MAIN_BUTTONS) $(id).className = id === d.next && !inc.pending ? "primary" : "";
  document.querySelectorAll("button").forEach((b) => { b.disabled = busy; });
  $("text").readOnly = $("audience").disabled = busy;
  if (inc.pending) $("publish").disabled = true;
  const result = [...d.result];
  if (inc.pending) {
    const box = banner("warn", "The status page did not answer in time. We do not know whether it posted.");
    box.append(el("p", "Retry asks the status page first, so it cannot post twice."));
    const retry = el("button", "Retry publish", "primary");
    retry.onclick = () => act("retry");
    box.append(retry);
    result.unshift(box);
  }
  $("result").replaceChildren(...result);
  $("facts").replaceChildren(...inc.facts.map(({ name, value, status, source }) => {
    const row = el("tr");
    const tag = el("td");
    tag.append(el("span", status, `tag ${status}`));
    const what = el("td", value);
    what.append(el("small", source));
    row.append(el("td", name), what, tag);
    return row;
  }));
  $("room").textContent = `Needed on the call: ${inc.room}.`;
  $("reading").hidden = !inc.has_reading;
  $("sent").replaceChildren(...(inc.published.length ? inc.published.map((p) => {
    const item = el("li");
    item.append(el("b", `${p.at} UTC · ${NAMES[p.audience]}`), el("div", p.text));
    return item;
  }) : [el("li", "Nothing has been sent for this incident.", "hint")]));
  save();
}

async function call(path, method = "POST", body) {
  const res = await fetch(path, {
    method,
    headers: { "content-type": "application/json", "x-session": session },
    body: body && JSON.stringify(body),
    signal: AbortSignal.timeout(30000),
  });
  return { status: res.status, ok: res.ok, data: await res.json() };
}

async function refresh() {
  const r = await call("/api/state", "GET");
  if (!r.ok) throw new Error("no state");
  state = r.data;
}

function outcome(action, r, d) {
  if (!r.ok) {
    if (r.status === 424) return [];
    if (r.data.findings?.length) d.next = "rewrite";
    const why = typeof r.data.detail === "string" ? r.data.detail : "That was not accepted. Use 1 to 2,000 characters.";
    return [banner("bad", why, r.data.findings)];
  }
  if (action === "check") {
    const n = r.data.findings.length;
    const onlyLegal = n === 1 && r.data.findings[0].rule === "legal";
    d.next = onlyLegal ? "signoff" : n ? "rewrite" : "publish";
    return [n ? banner("bad", `Do not send this yet. ${n} problem${n > 1 ? "s" : ""}:`, r.data.findings)
      : banner("ok", "No problem found against the record. The rules look for known kinds of mistake, so read it once yourself.")];
  }
  if (action === "draft") {
    d.text = r.data.text;
    d.next = current().needs_legal && d.audience !== "leadership" ? "signoff" : "publish";
    d.origin = r.data.source === "model"
      ? `Written by a language model (${r.data.label}). It passed the check.`
      : `Written by fixed rules from the record, not by a language model. ${r.data.note}`;
    return [];
  }
  const move = current().has_reading ? " Now press Add new monitoring reading to see the facts move." : "";
  if (action === "publish" || action === "retry") {
    d.next = "reading";
    d.origin = "This text has been sent. Edit it to write the next update.";
  }
  if (action === "publish") {
    return [banner("ok", d.audience === "leadership"
      ? "Sent to leadership. The customer clock has not moved."
      : `Sent. The clock now runs to the time you promised.${move}`)];
  }
  if (action === "retry") {
    return [banner("ok", r.data.outcome === "already_posted"
      ? `It had arrived the first time. Recorded once, not posted again.${move}`
      : `It had not arrived. It has now been sent.${move}`)];
  }
  if (action === "reading") return [banner("warn", r.data.note)];
  d.next = "publish";
  return [banner("ok", "Legal sign-off recorded for this exact text. Any edit needs a new one.")];
}

async function act(action) {
  if (busy) return;
  const id = selected;
  const d = draftFor(current());
  if (["check", "publish", "signoff"].includes(action) && !d.text.trim()) {
    d.result = [banner("bad", "Write an update first.")];
    return render();
  }
  const hadCorrection = current().correction;
  busy = true;
  d.result = [banner("", action === "draft" ? "Writing from the record…" : "Working…")];
  render();
  try {
    const body = action === "draft" ? { audience: d.audience } : { audience: d.audience, text: d.text };
    const r = await call(`/api/incidents/${id}/${action}`, "POST", body);
    d.result = outcome(action, r, d);
    await refresh();
  } catch {
    d.result = [banner("bad", "The app did not answer. Your text is still here. Try again in a moment.")];
  }
  busy = false;
  render();
  if (!state) return;
  const target = current().correction && !hadCorrection ? $("title") : $("result");
  target.scrollIntoView({ block: target === $("title") ? "start" : "nearest" });
}

$("check").onclick = () => act("check");
$("rewrite").onclick = () => act("draft");
$("publish").onclick = () => act("publish");
$("reading").onclick = () => act("reading");
$("signoff").onclick = () => act("signoff");
$("text").oninput = () => {
  Object.assign(draftFor(current()),
    { text: $("text").value, origin: "Edited by you. It is checked again when you send it.", result: [], next: "check" });
  render();
};
$("audience").onchange = () => {
  Object.assign(draftFor(current()), { audience: $("audience").value, result: [], next: "check" });
  render();
};
addEventListener("resize", fit);
$("reset").onclick = async () => {
  try {
    await call("/api/reset");
    await refresh();
    run = state.run;
    selected = state.incidents[0].id;
    shownCorrection = undefined;
    drafts = {};
    draftFor(current()).result = [banner("ok", "Sample data reset. You are back at the start.")];
  } catch {
    draftFor(current()).result = [banner("bad", "The app did not answer. Try again in a moment.")];
  }
  render();
};

async function start() {
  try {
    await refresh();
    render();
  } catch {
    const again = el("button", "Try again");
    again.onclick = start;
    $("headline").replaceChildren("The app did not answer. ", again);
  }
}
$("headline").textContent = "Loading the open incidents…";
start();
