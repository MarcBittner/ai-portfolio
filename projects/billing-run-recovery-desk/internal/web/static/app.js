"use strict";

const LABEL = {
  refund: "Return money", mark_paid: "Correct ledger", carry_forward: "Add to next invoice", dunning: "Hand to dunning",
  retry_same_key: "Ask again, same key", charge: "Charge once", wait: "Wait for proof", hold: "Needs a person", none: "Nothing to do",
};
const RETRY = { same: "Same key, so the first charge comes back", changes: "New key, so a second charge is made", varies: "The format varies, so a retry may be a second charge",
  unproven: "No retry in the log to prove it, so taken as a new key" };
const STORE = "billing-run-recovery";
const SAMPLE = { type: "sample" };
const $ = (id) => document.getElementById(id);
const utc = (v) => (v.length === 16 ? v + ":00Z" : v.slice(0, 19) + "Z");

// Everything the reader did. The server keeps nothing and works the desk out again from this list.
let ops = [SAMPLE];
let query = { open: "", group: "", search: "", offset: 0 };
let view = null;
let kill = { on: null, at: 40 }; // on: null means the reader has not chosen, so only the first run is killed
let latest = 0;
let pressed = -500;

try {
  const saved = JSON.parse(sessionStorage.getItem(STORE));
  if (Array.isArray(saved) && saved.length) ops = saved;
} catch { /* a private window without storage starts from the sample */ }

function el(tag, props = {}, ...children) {
  const node = document.createElement(tag);
  for (const [k, v] of Object.entries(props)) {
    if (k in node) node[k] = v;
    else node.setAttribute(k, v);
  }
  node.append(...children.filter((c) => c !== null && c !== undefined));
  return node;
}

function say(text) {
  $("message").textContent = text ? text[0].toUpperCase() + text.slice(1) : "";
  $("message").hidden = !text;
  if (text) $("message").scrollIntoView({ block: "center" });
}

async function call(path, body) {
  let res;
  try {
    res = await fetch(path, { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify(body) });
  } catch {
    throw { error: "The desk cannot be reached. Your steps are kept in this tab, so try again in a moment.", retry: true };
  }
  if (res.ok) return res;
  const f = await res.json().catch(() => ({ error: `The desk answered ${res.status}. Your steps are kept, so try again.`, retry: true }));
  f.retry = f.retry || res.status === 424;
  throw f;
}

async function load(next = ops, nextQuery = query) {
  const mine = ++latest;
  $("main").setAttribute("aria-busy", "true");
  try {
    const res = await call("api/v1/desk", { ops: next, query: nextQuery });
    const fresh = await res.json();
    if (mine !== latest) return true;
    ops = next;
    query = nextQuery;
    view = fresh;
    let kept = true;
    try { sessionStorage.setItem(STORE, JSON.stringify(ops)); } catch {
      kept = false;
      try { sessionStorage.removeItem(STORE); } catch { /* storage is switched off */ }
    }
    $("unkept").hidden = kept;
    say("");
    draw();
    return true;
  } catch (f) {
    if (mine !== latest) return false;
    if (!("error" in f)) throw f;
    if (!f.retry && f.index < ops.length && next.length > f.index && next !== ops) {
      say(f.error);
    } else if (!f.retry && f.index < next.length && next === ops && ops.length > 1) {
      ops = [SAMPLE];
      if (await load()) say("Your earlier steps no longer fit this desk, so it starts again from the sample. " + f.error);
    } else {
      say(f.error);
    }
    return false;
  } finally {
    if (mine === latest) $("main").setAttribute("aria-busy", "false");
  }
}

const act = (op) => load([...ops, op], { ...query, open: "", offset: 0 });
const look = (change) => load(ops, { ...query, ...change });

function button(text, onclick, main) {
  return el("button", { type: "button", className: main ? "go" : "", onclick: async (e) => {
    // The next step's button appears in the same place, so the second half of a double click would press it.
    if (main && e.timeStamp - pressed < 500) return;
    if (main) pressed = e.timeStamp;
    e.currentTarget.disabled = true;
    const b = e.currentTarget;
    await onclick();
    b.disabled = false;
  } }, text);
}

function draw() {
  const v = view;
  $("facts").textContent = [`${v.sample ? "December billing run" : "Your billing run"}${v.stopped ? `, last call ${v.stopped} UTC` : ""}`,
    `${v.invoices} invoices`, `${v.open} still open in our ledger`].join(" · ");
  $("kind").textContent = v.sample ? "Invented data, simulated card processor." : "Your files, simulated card processor: no real money moves.";
  $("verdict").textContent = v.verdict;
  $("why").textContent = v.why;
  $("outcomes").tBodies[0].replaceChildren(...v.outcomes.map((o, i) => el("tr", { className: i === v.outcomes.length - 1 ? "ours" : o.again ? "harm" : "" },
    el("th", { scope: "row" }, o.name), el("td", { className: "n big" }, String(o.again)),
    el("td", { className: "n big" }, String(o.over)), el("td", { className: "n big" }, String(o.unpaid)), el("td", {}, o.again_money.join(", ") || "none"))));
  const ours = v.outcomes[v.outcomes.length - 1];
  $("basis").textContent = `Each row was run on a copy of a simulated card processor. The export runs to ${v.export_through}, and can prove that a charge is missing up to ${v.proven_to}. `
    + (v.sample ? "" : "Pending charges, and newer calls without an answer, are taken as gone through. ") + "Invoices with dunning are not counted as uncharged. "
    + (ours.over + ours.unpaid ? `What the plan leaves (${ours.over} overcharged, ${ours.unpaid} uncharged) waits for proof or needs a person.` : "");
  drawStep(v);
  drawPlan(v);
  $("versions").tBodies[0].replaceChildren(...v.versions.map((k) => el("tr", {}, el("th", { scope: "row" }, k.version || "(none)"), el("td", {}, k.since),
    el("td", {}, ...k.shapes.flatMap((s, i) => [i ? el("br") : null, el("code", {}, s)])), el("td", {}, RETRY[k.kind]))));
  $("notes").replaceChildren(...(v.notes || []).map((n) => el("li", {}, n)));
  const f = $("rules").elements;
  f.now.value = v.settings.now.slice(0, 19);
  f.key_life_hours.value = v.settings.key_life_hours;
  f.export_lag_minutes.value = v.settings.export_lag_minutes;
  f.refund_limit.value = v.settings.refund_limit;
  const last = ops[ops.length - 1].type;
  const lines = (v.changes || []).map((c) => el("p", {}, el("b", {}, `${c.count} moved from “${LABEL[c.from]}” to “${LABEL[c.to]}”. `), `${c.example}: ${c.reason}`));
  $("changes").replaceChildren(...(last === "settings" && !lines.length ? [el("p", {}, "The rules are set. No invoice needs a different step.")] : lines));
  $("update").textContent = v.update;
  $("journal").textContent = v.journal.join("\n") || "Empty. Every step is written here before it is sent, and again when its result is known.";
}

function drawStep(v) {
  const said = [];
  const buttons = [];
  const run = v.last_run;
  if (run && v.phase !== "crashed" && ["run", "resume"].includes(ops[ops.length - 1].type)) {
    const t = run.tally;
    const parts = [`Plan ${run.plan} is done: ${run.steps} ${run.steps === 1 ? "step" : "steps"}.`];
    if (t.skipped) parts.push(`${t.skipped} were already finished and were skipped.`);
    if (t.resent) parts.push(`${t.resent} was sent a second time under the same key.`);
    if (t.returned) parts.push(`${t.returned} ${t.returned === 1 ? "time" : "times"} the processor returned its first result and moved no money.`);
    if (t.refused) parts.push(`${t.refused} refused: that money had already been returned.`);
    if (t.declined) parts.push(`${t.declined} declined and handed to dunning.`);
    said.push(el("p", {}, parts.join(" ")));
  }
  if (v.rating_down) said.push(el("p", {}, "The invoice service is not answering. The plan below uses the billed amounts and cannot be approved yet."));
  if (v.phase === "plan") {
    said.push(el("p", {}, el("b", {}, `Plan ${v.plan}: ${v.steps} ${v.steps === 1 ? "step" : "steps"}. `), "Refunds first, new charges last." + (v.rating_down ? "" : " Approve it to run it. The approval counts for exactly this plan.")));
    buttons.push(button("Approve plan", () => act({ type: "approve", plan: v.plan }), true));
  } else if (v.phase === "approved") {
    said.push(el("p", {}, el("b", {}, `Plan ${v.plan} is approved. `), "Run it, and let the worker be killed part way: the recovery has to survive that too."));
    kill.on = kill.on ?? v.rounds === 0;
    const box = el("input", { type: "checkbox", checked: kill.on, onchange: (e) => { kill.on = e.target.checked; } });
    const at = el("input", { type: "number", min: 1, max: v.steps, value: Math.min(kill.at, v.steps), "aria-label": "Step at which the worker is killed", oninput: (e) => { kill.at = Number(e.target.value); } });
    buttons.push(el("label", {}, box, "Kill the worker at step"), at,
      button("Run recovery", () => act({ type: "run", die_at: kill.on ? Math.trunc(Number(at.value)) || -1 : 0 }).then((ok) => { if (ok) kill.on = null; }), true));
  } else if (v.phase === "crashed") {
    said.push(el("p", {}, el("b", {}, `Worker killed at step ${run.died_at} of ${run.steps}. `), "The processor acted, but the journal has no result for that step. A new worker reads the journal, skips what is done and sends this step again under the same key."));
    buttons.push(button("Resume recovery", () => act({ type: "resume" }), true));
  } else if (v.phase === "waiting") {
    const n = v.groups.find((g) => g.action === "wait").count;
    said.push(el("p", {}, el("b", {}, `${n} ${n === 1 ? "invoice waits" : "invoices wait"} for proof. `), v.sample ? "A newer export shows how the unanswered calls ended." : "In this practice run a newer export shows pending charges and unanswered calls as gone through."));
    buttons.push(button("Take a fresh export", () => act({ type: "export" }), true));
  } else {
    said.push(el("p", {}, el("b", {}, v.rounds ? "Nothing is left to run. Reset sample data starts again." : "Nothing is left to run.")));
  }
  $("said").replaceChildren(...said);
  $("buttons").replaceChildren(...buttons);
}

function drawPlan(v) {
  $("groups").replaceChildren(...v.groups.filter((g) => g.count).map((g) =>
    el("button", { type: "button", "aria-pressed": String(g.action === v.group), title: g.money.join(", "), onclick: () => { $("search").value = ""; look({ group: g.action, search: "", open: "", offset: 0 }); } },
      LABEL[g.action], el("b", {}, String(g.count)))));
  const chosen = v.detail && v.detail.invoice_id;
  $("rows").tBodies[0].replaceChildren(...(v.rows.length ? v.rows.map((r) => el("tr", { className: r.invoice_id === chosen ? "on" : "" },
    el("td", {}, el("button", { type: "button", onclick: async () => {
      if (await look({ open: r.invoice_id }) && matchMedia("(max-width: 860px)").matches) $("detail").scrollIntoView({ block: "start" });
    } }, r.invoice_id)),
    el("td", {}, r.merchant), el("td", { className: "n due" }, r.due), el("td", { className: "n taken" }, r.taken), el("td", { className: "n step" }, r.amount || LABEL[r.action])))
    : [el("tr", {}, el("td", { colSpan: 5 }, "No invoice matches."))]));
  const from = v.rows.length ? v.offset + 1 : 0;
  $("page").textContent = `${from} to ${v.offset + v.rows.length} of ${v.matching}`;
  $("prev").disabled = v.offset === 0;
  $("next").disabled = v.offset + v.rows.length >= v.matching;
  drawDetail(v.detail);
}

function drawDetail(d) {
  if (!d) return $("detail").replaceChildren(el("p", { className: "quiet" }, "Choose an invoice to see its evidence."));
  const list = (items, empty) => el("ul", {}, ...(items.length ? items : [el("li", {}, empty)]));
  const tone = d.action === "wait" || d.action === "hold" ? " " + d.action : "";
  const lines = d.lines.map((l) => el("li", {}, el("span", {}, l.label), el("span", {}, l.amount)));
  lines.push(el("li", {}, el("b", {}, "Due"), el("b", {}, d.due), d.billed !== d.due ? el("small", {}, `The run billed ${d.billed}.`) : null));
  $("detail").replaceChildren(...[
    el("h3", {}, `${d.invoice_id} · ${d.merchant}`),
    el("div", { className: "reason" + tone }, el("b", {}, LABEL[d.action] + (d.amount ? `: ${d.amount}` : "")), d.reason),
    d.release ? button("Release refund", () => act({ type: "release", invoice_id: d.invoice_id })) : null,
    el("h4", {}, d.verified ? "What is due, worked out by the invoice service" : "What is due, taken from the invoice and not checked"),
    list(lines),
    el("h4", {}, "Calls in the worker log"),
    list(d.calls.map((c) => el("li", {}, el("span", {}, `${c.at} · ${c.version}`), el("b", {}, c.outcome), el("small", {}, `${c.amount} · `, el("code", {}, c.key)))), "None. The run did not get here."),
    el("h4", {}, "Charges at the processor"),
    list(d.charges.map((c) => el("li", {}, el("span", {}, c.label), el("b", {}, c.amount), el("small", {}, c.note))), "None that we can see."),
    d.key ? el("h4", {}, "Key this step sends") : null,
    d.key ? el("code", {}, d.key) : null,
  ].filter(Boolean));
}

$("reset").onclick = () => {
  $("search").value = "";
  kill = { on: null, at: 40 };
  load([SAMPLE], { open: "", group: "", search: "", offset: 0 });
};
$("prev").onclick = () => look({ offset: Math.max(0, view.offset - 25), open: "" });
$("next").onclick = () => look({ offset: view.offset + 25, open: "" });
let typing;
$("search").oninput = (e) => {
  clearTimeout(typing);
  typing = setTimeout(() => look({ search: e.target.value.trim(), offset: 0, open: "" }), 200);
};
$("rules").onsubmit = (e) => {
  e.preventDefault();
  const f = e.target.elements;
  act({ type: "settings", settings: { now: utc(f.now.value), key_life_hours: Number(f.key_life_hours.value),
    export_lag_minutes: Number(f.export_lag_minutes.value), refund_limit: Number(f.refund_limit.value) } });
};
$("csv").onclick = async () => {
  try {
    const res = await call("api/v1/plan.csv", { ops });
    const url = URL.createObjectURL(await res.blob());
    el("a", { href: url, download: "recovery-plan.csv" }).click();
    setTimeout(() => URL.revokeObjectURL(url), 1000);
  } catch (f) { say(f.error || "The file could not be made."); }
};
$("copy").onclick = async () => {
  try {
    await navigator.clipboard.writeText(view.update);
    $("copy").textContent = "Copied";
  } catch {
    getSelection().selectAllChildren($("update"));
    $("copy").textContent = "Selected, press copy";
  }
  setTimeout(() => { $("copy").textContent = "Copy update"; }, 2000);
};

function problems(list) {
  $("problems").replaceChildren(...list.map((p) => el("li", {}, p)));
  if (list.length) $("problems").scrollIntoView({ block: "center" });
}
$("own").onclick = () => { problems([]); $("files").showModal(); };
$("close").onclick = () => $("files").close();
$("fill").onclick = async () => {
  try {
    const read = async (name) => (await fetch("sample/" + name)).text();
    [$("f-invoices").value, $("f-log").value, $("f-export").value] = await Promise.all(["invoices.csv", "worker.log", "processor.csv"].map(read));
    $("f-through").value = "2026-12-01T03:00:00";
    $("f-now").value = "2026-12-01T08:30:00";
    problems([]);
  } catch { problems(["The sample files could not be loaded."]); }
};
for (const input of document.querySelectorAll("input[type=file]")) {
  input.onchange = async () => { if (input.files[0]) $(input.dataset.for).value = await input.files[0].text(); };
}
$("own-form").onsubmit = async (e) => {
  e.preventDefault();

  const s = view ? view.settings : { key_life_hours: 24, export_lag_minutes: 20, refund_limit: 500 };
  const op = { type: "files", invoices: $("f-invoices").value, log: $("f-log").value, export: $("f-export").value, export_through: utc($("f-through").value),
    settings: { ...s, now: utc($("f-now").value) } };
  try {
    await call("api/v1/desk", { ops: [op], query: {} });
  } catch (f) { return problems(f.problems || [f.error]); }
  kill = { on: null, at: 40 };
  if (await load([op], { open: "", group: "", search: "", offset: 0 })) $("files").close();
};

load();
