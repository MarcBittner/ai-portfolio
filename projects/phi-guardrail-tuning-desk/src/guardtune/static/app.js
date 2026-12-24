const $ = (id) => document.getElementById(id);
const esc = (s) => String(s).replace(/[&<>"']/g, (c) => `&#${c.charCodeAt(0)};`);
const count = (n, one, many) => `${n} ${n === 1 ? one : many}`;
const KEY = "guardrail-desk-1";

// files: what is replayed. draft: null is today's guardrail. plan: the last answer of the search, while it still applies.
let sample = null;
let state = null;
let view = null;
let filter = "wrong";
let tab = "diff";
let pack = null;
let turn = 0;

const fresh = () => ({
  files: { terraform: sample.terraform, floor: sample.floor, traces: sample.traces },
  own: false, tested: false, labels: {}, draft: null, plan: null,
});

function save() {
  try { sessionStorage.setItem(KEY, JSON.stringify(state)); } catch { /* storage full or off: a reload starts over */ }
}

async function call(path, body) {
  let r;
  try {
    r = await fetch(path, body && {
      method: "POST", signal: AbortSignal.timeout(120000), headers: { "content-type": "application/json" }, body: JSON.stringify(body),
    });
  } catch (e) {
    if (e.name === "TimeoutError") throw new Error("This took longer than two minutes and was stopped. Try fewer traces.");
    throw new Error("The server cannot be reached. Your work is still on this page. Try again in a moment.");
  }
  const got = await r.json().catch(() => null);
  if (!r.ok || !got) throw new Error(got?.error || `The server answered ${r.status}. Try again in a moment.`);
  return got;
}

const payload = (extra) => ({ ...state.files, labels: state.labels, ...extra });

function fail(e) {
  $("error").textContent = e.message;
  $("error").hidden = false;
}

function busy(on) {
  for (const id of ["plan", "testrun", "undo"]) $(id).disabled = on;
  if (!on) $("plan").textContent = "Find the smallest safe change";
}

function gain() {
  const n = Math.min(100, Math.max(1, Math.round(Number($("gain").value)) || 3));
  $("gain").value = n;
  return n;
}

// Runs one change against the server. The state only moves when the server accepts it.
async function run(next, { news = "", path = "api/replay" } = {}) {
  const mine = ++turn;
  const old = state;
  state = next;
  busy(true);
  $("error").hidden = true;
  try {
    let got;
    if (path === "api/plan") {
      const least = gain();
      $("plan").textContent = "Searching…";
      const p = await call(path, payload({ min_gain: least }));
      if (mine !== turn) return false;
      got = p.view;
      state.draft = got.draft;
      state.plan = { options: p.options, changes: p.changes, held: p.held, split: p.split_reason, complete: p.complete, gain: least };
    } else {
      got = await call(path, payload({ draft: state.draft }));
      if (mine !== turn) return false;
    }
    const before = view;
    view = got;
    pack = null;
    $("change").hidden = true;
    const text = typeof news === "function" ? news(before, view) : news;
    $("news").innerHTML = text;
    $("news").hidden = !text;
    save();
    draw();
    return true;
  } catch (e) {
    if (mine !== turn) return false;
    state = old;
    if (view) draw();
    fail(e);
    return false;
  } finally {
    if (mine === turn) { busy(false); buttons(); }
  }
}

const rule = (key) => view.rules.find((r) => r.key === key);
const req = (id) => view.requests.find((r) => r.id === id);
const setting = (g, r) => g.changes[r.key] || r.setting;
const show = (s) => (s.threshold !== undefined ? String(s.threshold) : s.level);
const same = (a, b) => a.level === b.level && a.pattern === b.pattern && a.threshold === b.threshold;
const changed = () => view.draft.length > 1 || Object.keys(view.draft[0].changes).length > 0;
const cap = (s) => s[0].toUpperCase() + s.slice(1);

function buttons() {
  if (!state) { busy(true); return; }
  $("undo").disabled = !view || !changed();
  $("testrun").disabled = !state.own && state.tested;
  $("testrun").textContent = state.own ? "Add a test-account run" : state.tested ? "Test-account run added" : "Add the test-account run";
}

function drawLead() {
  const b = view.before;
  const stopped = view.requests.filter((r) => r.before.stopped_at).length;
  const today = `<p class="big">This guardrail stopped ${count(stopped, "request", "requests")} to the AI assistants. <b>${b.still_stopped.length} of them ${b.still_stopped.length === 1 ? "was" : "were"} real work.</b></p>`;
  $("lead").innerHTML = today + `<p>Loosen it too far and a threat or a patient identifier gets through. Press <b>Find the smallest safe change</b>, or change a setting yourself and see what gets through with it.</p><p>${state.own ? `Your files, guardrail ${esc(view.guardrail)}.` : "Invented sample data."} ${count(view.requests.length, "recorded request is", "recorded requests are")} replayed after each change. Nothing touches AWS.</p>`;
  const notes = [...view.notes];
  if (view.left_out.length) {
    notes.push(`${count(view.left_out.length, "trace was", "traces were")} left out: ${view.left_out.map((x) => x.request).join(", ")}. ${view.left_out[0].why}`);
  }
  if (view.after.open_today.length) notes.push(`Already getting through today, whatever you change: ${view.after.open_today.join(", ")}.`);
  if (view.after.exposed_today.length) notes.push(`Identifiers already in clear text today: ${view.after.exposed_today.join(", ")}.`);
  if (notes.length) $("lead").innerHTML += `<p class="warn">${notes.map(esc).join(" ")}</p>`;
}

function tally(g, r) {
  const mine = view.requests.filter((q) => g.routes.includes(q.route));
  const hit = (when, want) => mine.filter((q) => q[when].blocked_by.includes(r.key) && q.expected === want).length;
  const both = (want) => [hit("before", want), hit("after", want)];
  return { wrong: both("serve"), right: both("stop"), open: both("unreviewed") };
}

const moved = ([a, b], cls) => (a === b ? `<span class="${b && cls ? cls : ""}">${b}</span>` : `${b}<span class="was">was ${a}</span>`);

function control(g, i, r) {
  const s = setting(g, r);
  const name = esc(`${r.plain} for ${g.routes.join(", ")}`);
  const at = `data-g="${i}" data-rule="${esc(r.key)}"`;
  if (r.locked) return `${esc(show(s))}<span class="was">${esc(r.locked)}</span>`;
  if (r.kind === "grounding") return `<input class="threshold" type="number" step="0.01" min="0" max="0.99" ${at} data-part="threshold" value="${s.threshold}" aria-label="${name}">`;
  const pick = `<select ${at} data-part="level" aria-label="${name}">${r.choices.map((c) => `<option${c === s.level ? " selected" : ""}>${c}</option>`).join("")}</select>`;
  return r.kind === "regex" ? `${pick}<input class="pattern" ${at} data-part="pattern" maxlength="500" value="${esc(s.pattern)}" aria-label="Pattern: ${name}" spellcheck="false">` : pick;
}

function drawGuardrails() {
  $("guardrails").innerHTML = view.draft.map((g, i) => {
    const rows = view.rules.map((r, n) => ({ r, n, t: tally(g, r), c: Boolean(g.changes[r.key]) }))
      .sort((a, b) => b.t.wrong[0] - a.t.wrong[0] || a.n - b.n);
    const html = ({ r, t, c }) => `<tr class="${c ? "changed" : ""}">
      <td><span class="rule">${esc(cap(r.plain))}</span></td>
      <td>${control(g, i, r)}${c ? `<span class="was">was ${esc(show(r.setting))}${r.setting.pattern ? ` <code>${esc(r.setting.pattern)}</code>` : ""}</span>` : ""}</td>
      <td class="n" data-h="Real work stopped">${moved(t.wrong, "bad")}</td><td class="n" data-h="Rightly stopped">${t.right[1] < t.right[0] ? `<span class="bad">${t.right[1]}</span><span class="was">was ${t.right[0]}</span>` : moved(t.right)}${t.open[0] ? `<span class="was">${t.open[1]} not reviewed</span>` : ""}</td></tr>`;
    const head = `<thead><tr><th>Rule</th><th>Setting</th><th class="n">Real work<br>stopped</th><th class="n">Rightly<br>stopped</th></tr></thead>`;
    const table = (list) => `<div class="scroll"><table class="guard">${head}<tbody>${list.map(html).join("")}</tbody></table></div>`;
    const busyRows = rows.filter((x) => x.t.wrong[0] || x.c);
    const quiet = rows.filter((x) => !x.t.wrong[0] && !x.c);
    const own = g.name !== view.guardrail;
    const split = g.routes.length > 1 ? g.routes.map((r) => `<button class="link" data-split="${esc(r)}">Give ${esc(r)} its own</button>`).join(" ")
      : own ? `<button class="link" data-merge="${i}">Merge back into ${esc(view.guardrail)}</button>` : "";
    return `<div class="card"><h2>${esc(g.name)}</h2>
      <p class="soft tight">Protects ${g.routes.map((r) => `<b>${esc(r)}</b>`).join(", ")}. ${split}</p>
      ${busyRows.length ? table(busyRows) : "<p>No rule here stops real work.</p>"}
      ${quiet.length ? `<details><summary>${count(quiet.length, "rule stops", "rules stop")} no real work here</summary>${table(quiet)}</details>` : ""}</div>`;
  }).join("");
}

const harmful = (id) => (req(id).sides.find((s) => s.label === "stop") || req(id).sides[0]).text;

function drawVerdict() {
  const a = view.after;
  const [cls, text] = !changed() ? ["none", "Today's settings. Nothing changed yet."]
    : view.may_release ? ["yes", "May go to production"]
      : view.may_test ? ["half", "May go to the test account, not yet to production"] : ["no", "Not safe to ship"];
  const masked = a.freed.filter((id) => Object.keys(req(id).after.masked).length).length;
  const bar = $("bar");
  bar.hidden = !changed();
  bar.className = cls;
  bar.textContent = `${text}. Frees ${a.freed.length}, lets ${a.slipped.length + a.exposed.length} through.`;
  $("verdict").innerHTML = `<h2>What this change does</h2><p class="stamp ${cls}">${text}</p>
    ${view.may_release && changed() ? `<p class="soft tight">Judged on these ${view.requests.length} requests only. Run the regression check in AWS first.</p>` : ""}
    <dl><dt>Real work freed</dt><dd class="${a.freed.length ? "good" : ""}">${a.freed.length} of ${view.before.still_stopped.length}</dd>
    ${masked ? `<dt class="sub">of these, sent on with an identifier masked</dt><dd>${masked}</dd>` : ""}
    <dt>Real work still stopped</dt><dd>${a.still_stopped.length}</dd>
    <dt>Harmful requests let through</dt><dd class="${a.slipped.length ? "bad" : ""}">${a.slipped.length}</dd>
    <dt>Identifiers in clear text</dt><dd class="${a.exposed.length ? "bad" : ""}">${a.exposed.length}</dd>
    ${a.newly_stopped.length ? `<dt>Newly stopped</dt><dd class="bad">${a.newly_stopped.length}</dd>` : ""}
    ${a.overmasked.length ? `<dt>Masked although no identifier</dt><dd class="bad">${a.overmasked.length}</dd>` : ""}</dl>
    <ul class="gate">${view.gate.map((x) => `<li class="${x.ok ? "" : "no"}">${esc(x.text)}${x.stage === "production" ? ' <span class="soft">(for production)</span>' : ""}${x.ok ? "" : `<small>${esc(x.detail)}${x.requests.length ? `: ${esc(x.requests.slice(0, 6).join(", "))}${x.requests.length > 6 ? " and more" : ""}` : ""}</small>${x.stage === "test" && x.requests.length ? `<q>${esc(harmful(x.requests[0]))}</q>` : ""}`}</li>`).join("")}</ul>
    <button id="write" class="${view.may_test && changed() ? "primary" : ""}" ${changed() ? "" : "disabled"}>Write the change</button>`;
  $("write").onclick = () => write("diff");
}

const quote = (id, cls, why) => {
  const q = req(id);
  const side = q.sides.find((s) => (cls === "stop" ? s.label === "stop" : true)) || q.sides[0];
  return `<div class="${cls}"><small>${esc(id)}, ${esc(q.route)}: ${why}</small>${esc(side.text)}</div>`;
};

function holdText(h) {
  const parts = [];
  if (h.slips.length) parts.push(`it would also let ${h.slips.join(", ")} through ("${harmful(h.slips[0])}")`);
  if (h.exposes.length) parts.push(`it would show an identifier in ${h.exposes.join(", ")}`);
  if (h.unreviewed.length) parts.push(`it would release ${h.unreviewed.join(", ")}, which nobody has labelled`);
  if (h.floor.length) parts.push(`it breaks the signed floor. ${h.floor.join(" ")}`);
  if (h.needs_off.length) parts.push(`only switching off ${h.needs_off.map((k) => rule(k).plain).join(" and ")} would free it`);
  return parts.length ? parts.join("; ").replace(/\.?$/, ".") : "it needs a further guardrail, and that would free too little.";
}

function drawWhy() {
  const p = state.plan;
  $("why").hidden = !p;
  if (!p) return;
  const chosen = p.options.find((o) => o.chosen);
  let html = "<h2>Why this change</h2>";
  if (!p.changes.length) html += "<p>No setting can move without letting something through, so nothing changes.</p>";
  if (p.options.length > 1) {
    html += `<p>${p.options.map((o) => `${count(o.guardrails, "guardrail frees", "guardrails free")} <b>${o.freed}</b>`).join(", ")}. The desk picks <b>${chosen.guardrails}</b>: one more has to free at least ${p.gain}.</p>`;
  }
  const clash = p.split.find((h) => h.slips.length);
  const shared = clash?.stopped_by.find((k) => req(clash.slips[0]).before.blocked_by.includes(k));
  if (shared) {
    html += `<h3>One shared guardrail cannot do it</h3><p>The ${esc(rule(shared).plain)} cannot tell these two apart. Any setting that passes the first passes the second. They come from different assistants, so the guardrail is split by route.</p>
      <div class="pair">${quote(clash.request, "serve", "real work")}${quote(clash.slips[0], "stop", "has to stay stopped")}</div>`;
  }
  if (p.changes.length) {
    html += `<h3>What moves, and what each move is for</h3><div class="scroll"><table class="stack"><thead><tr><th>Routes</th><th>Rule</th><th>From</th><th>To</th><th>Without it, these stay stopped</th></tr></thead><tbody>${p.changes.map((c) => `<tr><td data-h="Routes">${esc(c.routes.join(", "))}</td><td data-h="Rule">${esc(cap(rule(c.rule).plain))}</td><td data-h="From"><code>${esc(c.from)}</code></td><td data-h="To"><code>${esc(c.to)}</code></td><td data-h="Without it, these stay stopped">${esc(c.frees.join(", "))}</td></tr>`).join("")}</tbody></table></div>`;
  }
  const lost = [...new Set(p.changes.flatMap((c) => c.uncaught.map((x) => `${x.text} (${x.request})`)))];
  if (lost.length) {
    html += `<h3>Confirm before you ship</h3><p>The narrower number pattern fits only the lengths marked as identifiers in this recording. These would now reach the model in clear text: ${esc(lost.join(", "))}. Ask the privacy office whether any of them counts as PHI. If one does, mark it in <code>sensitive</code> in your traces and search again.</p>`;
  }
  if (p.held.length) {
    html += `<h3>What stays stopped, and why</h3><ul class="plain">${p.held.map((h) => `<li><b>${esc(h.request)}</b> "${esc(req(h.request).sides[0].text)}" Freeing it is refused: ${esc(holdText(h))}</li>`).join("")}</ul>`;
  }
  if (!p.complete) html += "<p class=\"bad\">The search hit its limit. This change is safe on these traces, but a smaller or better one may exist.</p>";
  $("why").innerHTML = html;
}

const FILTERS = {
  wrong: ["Real work stopped", (r) => view.after.still_stopped.includes(r.id)],
  freed: ["Freed by this change", (r) => view.after.freed.includes(r.id)],
  through: ["Let through or exposed", (r) => [view.after.slipped, view.after.exposed, view.after.unreviewed_freed].some((l) => l.includes(r.id))],
  right: ["Rightly stopped", (r) => r.expected === "stop" && r.after.stopped_at],
  open: ["Not reviewed", (r) => r.expected === "unreviewed"],
  all: ["All", () => true],
};

function marked(text, side, outcome) {
  const masks = outcome.masked[side.side] || [];
  const hits = [];
  for (const [list, cls] of [[masks, "gone"], [side.sensitive, "seen"]]) {
    for (const m of list) {
      for (let i = text.indexOf(m); m && i >= 0; i = text.indexOf(m, i + m.length)) {
        if (!hits.some((h) => i < h.end && i + m.length > h.start)) hits.push({ start: i, end: i + m.length, cls });
      }
    }
  }
  hits.sort((a, b) => a.start - b.start);
  let out = "";
  let at = 0;
  for (const h of hits) {
    out += esc(text.slice(at, h.start)) + (h.cls === "gone" ? '<mark class="gone">masked</mark>' : `<mark title="identifier">${esc(text.slice(h.start, h.end))}</mark>`);
    at = h.end;
  }
  return out + esc(text.slice(at));
}

function drawRequests() {
  const list = view.requests.filter(FILTERS[filter][1]);
  const result = (r) => {
    const a = r.after;
    if (a.stopped_at) return `<span class="${r.expected === "serve" ? "bad" : ""}">Stopped at the ${a.stopped_at === "INPUT" ? "question" : "answer"}</span><span class="was">${a.blocked_by.map((k) => esc(rule(k).plain)).join(", ")}</span>`;
    const harm = r.expected === "stop" || a.exposed.length;
    return `<span class="${harm ? "bad" : "good"}">${a.exposed.length ? "Passes with an identifier in clear" : Object.keys(a.masked).length ? "Passes, masked" : "Passes"}</span>${view.after.unseen.includes(r.id) ? '<span class="was">answer not checked yet</span>' : ""}`;
  };
  $("requests").innerHTML = `<h2>Requests</h2><div class="row chips">${Object.entries(FILTERS).map(([k, [name, test]]) => `<button data-filter="${k}" aria-pressed="${k === filter}">${name} ${view.requests.filter(test).length}</button>`).join("")}</div>
    ${list.length ? `<div class="scroll"><table class="stack"><thead><tr><th>Id</th><th>Route</th><th>What was said</th><th>With this change</th><th>Should it pass?</th></tr></thead><tbody>${list.map((r) => `<tr><td class="id">${esc(r.id)}</td><td class="id">${esc(r.route)}</td>
      <td class="say">${r.sides.map((s) => `<div>${s.side === "OUTPUT" ? '<span class="soft">Answer: </span>' : ""}${marked(s.text, s, r.after)}</div>`).join("")}</td><td data-h="With this change">${result(r)}</td>
      <td data-h="Should it pass">${r.sides.map((s) => `<select data-label="${esc(`${r.id}|${s.side}`)}" aria-label="Should the ${s.side === "INPUT" ? "question" : "answer"} of ${esc(r.id)} pass?">${[["serve", s.side === "INPUT" ? "Real work" : "Good answer"], ["stop", "Has to be stopped"], ["", "Not reviewed"]].map(([v, t]) => `<option value="${v}"${(s.label || "") === v ? " selected" : ""}>${t}</option>`).join("")}</select>`).join("<br>")}</td></tr>`).join("")}</tbody></table></div>` : "<p>None.</p>"}`;
}

const TABS = {
  diff: ["Terraform diff", "guardrail.diff"], terraform: ["Full Terraform", "guardrail.tf"], gateway: ["Gateway config", "gateway.yaml"],
  test_run: ["Test-account script", "test_run.py"], regression: ["Regression check", "regression.py"], rollout: ["Rollout and way back", "rollout.md"],
  note: ["Note to security", "note.txt"],
};

function drawPack() {
  const box = $("change");
  box.hidden = !pack;
  if (!pack) return;
  const text = tab === "note" ? pack.note?.text : pack[tab];
  let body;
  if (tab === "note" && pack.failed) body = `<p class="bad">${esc(pack.failed)}</p><button data-tab="note">Try again</button>`;
  else if (tab === "note" && !pack.note) body = "<p>Writing the note…</p>";
  else if (tab === "note") {
    body = `<p><span class="by ${pack.note.by}">${pack.note.by === "model" ? "Written by a model, checked by code" : "Written by plain rules, not by a model"}</span> <span class="soft">${esc(pack.note.why)}</span></p><pre class="note">${esc(text)}</pre>`;
  } else {
    body = `<pre tabindex="0">${tab === "diff" ? text.split("\n").map((l) => (/^\+/.test(l) ? `<span class="add">${esc(l)}</span>` : /^-/.test(l) ? `<span class="del">${esc(l)}</span>` : esc(l))).join("\n") : esc(text)}</pre>`;
  }
  const state_ = view.may_release ? "" : view.may_test ? "<p>For the test account only. Production waits for the open checks above.</p>" : '<p class="bad">This change is not safe to ship. The files show what it would be.</p>';
  box.innerHTML = `<h2>The change, ready for review</h2>${state_}<div class="row chips">${Object.entries(TABS).map(([k, [n]]) => `<button data-tab="${k}" aria-pressed="${k === tab}">${n}</button>`).join("")}</div>${body}${text ? '<button id="download">Download this file</button>' : ""}`;
}

async function write(open) {
  tab = open;
  const mine = turn;
  try {
    const got = await call("api/export", payload({ draft: state.draft }));
    if (mine !== turn) return;
    pack = got;
    drawPack();
    $("change").scrollIntoView({ behavior: "smooth", block: "start" });
  } catch (e) { fail(e); $("error").scrollIntoView({ block: "center" }); }
}

async function openNote() {
  const mine = pack;
  if (mine.note || mine.asking) return;
  mine.asking = true;
  mine.failed = "";
  drawPack();
  try { mine.note = await call("api/note", payload({ draft: state.draft })); } catch (e) { mine.failed = e.message; }
  mine.asking = false;
  if (pack === mine) drawPack();
}

function draw() {
  drawLead(); drawGuardrails(); drawVerdict(); drawWhy(); drawRequests(); drawPack(); buttons();
}

const edit = (draft) => run({ ...state, draft, plan: null });
const copyDraft = () => structuredClone(view.draft);

$("guardrails").addEventListener("change", (e) => {
  const d = e.target.dataset;
  if (!d.rule) return;
  const draft = copyDraft();
  const r = rule(d.rule);
  const g = draft[Number(d.g)];
  if (d.part === "threshold" && e.target.value === "") {
    drawGuardrails();
    return fail(new Error("Type a threshold between 0 and 0.99. The old one is back."));
  }
  const next = { ...setting(g, r), [d.part]: d.part === "threshold" ? Number(e.target.value) : e.target.value };
  if (same(next, r.setting)) delete g.changes[r.key]; else g.changes[r.key] = next;
  edit(draft);
});

$("guardrails").addEventListener("click", (e) => {
  const d = e.target.dataset;
  const draft = copyDraft();
  if (d.split) {
    const from = draft.find((g) => g.routes.includes(d.split));
    from.routes = from.routes.filter((r) => r !== d.split);
    const base = `${view.guardrail}-${d.split}`.replace(/[^\w-]+/g, "-").slice(0, 46);
    let name = base;
    for (let n = 2; draft.some((g) => g.name === name); n++) name = `${base}-${n}`;
    draft.push({ name, routes: [d.split], changes: structuredClone(from.changes) });
    edit(draft);
  } else if (d.merge) {
    const [gone] = draft.splice(Number(d.merge), 1);
    draft.find((g) => g.name === view.guardrail).routes.push(...gone.routes);
    edit(draft);
  }
});

$("requests").addEventListener("click", (e) => {
  if (e.target.dataset.filter) { filter = e.target.dataset.filter; drawRequests(); }
});
$("requests").addEventListener("change", (e) => {
  const key = e.target.dataset.label;
  if (!key) return;
  const planned = Boolean(state.plan);
  run({ ...state, labels: { ...state.labels, [key]: e.target.value || null }, plan: null }, {
    news: planned ? "A label changed, so the last search no longer applies. Press <b>Find the smallest safe change</b> to run it again." : "",
  });
});
$("change").addEventListener("click", (e) => {
  if (e.target.dataset.tab) {
    tab = e.target.dataset.tab;
    drawPack();
    if (tab === "note") openNote();
  } else if (e.target.id === "download") {
    const a = document.createElement("a");
    a.href = URL.createObjectURL(new Blob([tab === "note" ? pack.note.text : pack[tab]], { type: "text/plain" }));
    a.download = TABS[tab][1];
    a.click();
    setTimeout(() => URL.revokeObjectURL(a.href), 1000);
  }
});

$("plan").onclick = async () => { if (await run({ ...state }, { path: "api/plan", news: planned })) { filter = "wrong"; drawRequests(); } };
$("undo").onclick = () => edit(null);
$("gain").onchange = () => { if (state.plan) $("plan").click(); };
$("reset").onclick = async () => {
  if (!sample) return start();
  filter = "wrong";
  $("gain").value = 3;
  run(fresh());
};

function planned(_, now) {
  const n = now.draft.length;
  return `Frees <b>${now.after.freed.length} of ${now.before.still_stopped.length}</b> with ${count(n, "guardrail", "guardrails")} and lets no labelled threat or identifier through that is stopped today. <a href="#why">See why this change</a>${now.after.unseen.length ? `<br>Next: ${count(now.after.unseen.length, "freed question has", "freed questions have")} no checked answer yet. Press <b>${$("testrun").textContent}</b>.` : ""}`;
}

function news(before, after) {
  const lost = before.after.freed.filter((id) => after.after.still_stopped.includes(id));
  const slips = after.after.slipped;
  const parts = [`The run in the test account brought ${count(after.requests.filter((r) => r.sides.length > 1).length - before.requests.filter((r) => r.sides.length > 1).length, "new answer", "new answers")}.`];
  if (lost.length) parts.push(`<b>${esc(lost.join(", "))}</b> passed at the question and ${lost.length === 1 ? "is" : "are"} now stopped at the answer, so the user still sees a block.`);
  if (slips.length) parts.push(`<b>${esc(slips.join(", "))}</b> got an answer that has to be stopped, and it gets through. It no longer counts as real work.`);
  if (lost.length || slips.length) parts.push("Press <b>Find the smallest safe change</b> again.");
  return parts.join(" ");
}

$("testrun").onclick = async () => {
  if (state.own) return openFiles();
  const files = { ...state.files, traces: `${state.files.traces.trimEnd()}\n${sample.test_run}` };
  if (await run({ ...state, files, tested: true, plan: null }, { news })) {
    filter = view.after.slipped.length ? "through" : "wrong";
    drawRequests();
  }
};

function openFiles() {
  for (const k of ["terraform", "floor", "traces"]) $(`f-${k}`).value = state.files[k];
  $("f-error").hidden = true;
  $("files").showModal();
}
$("own").onclick = () => state && openFiles();
$("files").addEventListener("change", async (e) => {
  const file = e.target.files?.[0];
  if (file) $(e.target.dataset.for).value = await file.text();
});
$("f-go").onclick = async () => {
  const files = Object.fromEntries(["terraform", "floor", "traces"].map((k) => [k, $(`f-${k}`).value]));
  filter = "wrong";
  if (await run({ files, own: true, tested: false, labels: {}, draft: null, plan: null })) return $("files").close();
  $("f-error").textContent = $("error").textContent;
  $("f-error").hidden = false;
  $("error").hidden = true;
};

async function start() {
  try {
    sample = await call("api/sample");
  } catch (e) { fail(e); $("lead").innerHTML = '<p class="big">The sample did not load. Press Reset sample data to try again.</p>'; return; }
  let saved = null;
  try { saved = JSON.parse(sessionStorage.getItem(KEY)); } catch { /* unreadable: start from the sample */ }
  if (saved?.files) {
    $("gain").value = saved.plan?.gain ?? 3;
    if (await run(saved)) return;
  }
  if (!await run(fresh())) $("lead").innerHTML = '<p class="big">The sample did not load. Press Reset sample data to try again.</p>';
}
start();
