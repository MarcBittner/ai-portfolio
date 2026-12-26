const $ = (id) => document.getElementById(id);
const KEY = "raid-order-on-time-agent";
const esc = (s) => String(s).replace(/[&<>"']/g, (c) => `&#${c.charCodeAt(0)};`);
const DAYS = ["Sun", "Mon", "Tue", "Wed", "Thu", "Fri", "Sat"];
const MONTHS = ["Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec"];
const show = (iso) => {
  const d = new Date(iso);
  return `${DAYS[d.getUTCDay()]} ${d.getUTCDate()} ${MONTHS[d.getUTCMonth()]} ${iso.slice(11, 16)} UTC`;
};

const ERRORS = {
  private: "The newest pull was refused: this customer's history is private (error 1665, DestinyPrivacyRestriction).",
  maintenance: "The newest pull was refused: the game API is down (error 5).",
  throttled: "The newest pull was refused: too many calls (error 36).",
  refused: "The newest pull was refused by the game API.",
};

const addLine = (template, line) => {
  const lines = template.split("\n");
  const at = lines.findIndex((l) => l.includes("{{customer_question}}"));
  lines.splice(at < 0 ? lines.length : at, 0, line);
  return lines.join("\n");
};
const GUIDE = [
  { label: "Count only runs that qualify", why: "Drops other raids, checkpoints, wrong characters and old runs.", has: "runs_that_count", order: "A-1042",
    edit: (t) => t.includes("{{runs_in_history}}") ? t.replaceAll("{{runs_in_history}}", "{{runs_that_count}}") : addLine(t, "Runs done: {{runs_that_count}}") },
  { label: "Add the finish estimate", why: "Tells the agent about resets, loot limits and booked hours.", has: "finish_estimate", order: "A-1038",
    edit: (t) => addLine(t, "Expected finish: {{finish_estimate}}") },
  { label: "Add the state of the pull", why: "Tells the agent when the game API refused and the count is old.", has: "pull_state", order: "A-1051",
    edit: (t) => addLine(t, "State of the game data: {{pull_state}}") },
  { label: "Put this prompt live", why: "Refused while one of the ten answers is wrong." },
  { label: "A-1051 opens their history: pull again", why: "The refused pull works, and the answer changes from unknown to a date.", order: "A-1051" },
];

let sample, results = {}, busy = 0, turn = 0;
let state = load();

function load() {
  try {
    const s = JSON.parse(localStorage.getItem(KEY));
    return s && typeof s.tested === "string" && s.live && s.changes ? s : null;
  } catch { return null; }
}
function save() { try { localStorage.setItem(KEY, JSON.stringify(state)); } catch { /* private window: state lives in the page */ } }
const fresh = () => ({ draft: sample.template, tested: sample.template, live: { template: sample.template, version: 1 }, changes: {}, selected: "A-1042" });
const order = (id = state.selected) => sample.orders.find((o) => o.id === id);

async function call(path, body) {
  let r;
  try {
    r = await fetch(path, body && { method: "POST", headers: { "content-type": "application/json" }, body: JSON.stringify(body) });
  } catch { throw new Error("The server did not answer. Your work is kept in this browser. Try again in a moment, or reload the page."); }
  const d = await r.json().catch(() => ({}));
  if (!r.ok) throw Object.assign(new Error(d.error || "The server could not do that. Try again in a moment."), d);
  return d;
}

/** The message sits at the top of the page. When that is out of sight, the same text shows at the bottom of the screen. */
function say(text, bad = false) {
  $("message").textContent = text;
  $("message").className = bad ? "bad" : "";
  const r = $("message").getBoundingClientRect();
  if (r.top < 0 || r.bottom > innerHeight) toast(text, bad);
  else $("toast").hidden = true;
}
let toastEnd;
function toast(text, bad = false) {
  $("toast").textContent = text;
  $("toast").className = bad ? "bad" : "";
  $("toast").hidden = false;
  clearTimeout(toastEnd);
  toastEnd = setTimeout(() => { $("toast").hidden = true; }, 7000);
}

const ready = () => sample && state && sample.orders.every((o) => results[o.id]);

/** Runs one request at a time; buttons are off meanwhile, so a double press cannot start two. */
async function work(job, box) {
  if (busy) return;
  busy = 1;
  const mine = ++turn;
  if (!ready()) job = start; // the first load failed, so a press of any button loads the page again
  $("toast").hidden = true;
  const slow = setTimeout(() => toast("Checking the answers\u2026"), 1000);
  document.querySelectorAll("button").forEach((b) => { b.disabled = true; });
  try { await job(); } catch (e) {
    if (mine === turn) { if (box) box.textContent = e.message; else say(e.message, true); }
  } finally {
    clearTimeout(slow);
    if ($("toast").textContent.startsWith("Checking")) $("toast").hidden = true;
    busy = 0;
    document.querySelectorAll("button").forEach((b) => { b.disabled = false; });
    if (ready()) draw();
  }
}

const wrongIds = () => sample.orders.map((o) => o.id).filter((id) => results[id]?.problems.length);
function take(list) { for (const r of list) results[r.id] = r; }

async function test(template, select) {
  const before = wrongIds().length;
  const d = await call("/api/replay", { template, changes: state.changes });
  take(d.results);
  state.tested = state.draft = template;
  $("template").value = template;
  $("prompt-error").textContent = "";
  if (select) { state.selected = select; fillForm(); }
  save();
  const now = wrongIds().length;
  say(`Wrong answers: ${before} before, ${now} now.${select ? ` ${select} is open below.` : ""}`);
}

async function publish() {
  const d = await call("/api/publish", { template: state.tested, changes: state.changes });
  take(d.results);
  if (state.live.template !== state.tested) state.live = { template: state.tested, version: state.live.version + 1 };
  save();
  say(`Prompt version ${state.live.version} is live. All 10 answers passed the check.`);
}

async function changeOrder(id, change) {
  const d = await call("/api/replay", { template: state.tested, changes: { [id]: change }, only: [id] });
  state.changes[id] = change;
  take(d.results);
  save();
}

async function openHistory() {
  await changeOrder("A-1051", { ...state.changes["A-1051"], opened: true });
  state.selected = "A-1051";
  save(); fillForm();
  const f = results["A-1051"].facts;
  say(`The pull works again. A-1051: ${f.count} of ${f.target} count.`);
}

const guideDone = (i) => {
  if (i < 3) return state.tested.includes(`{{${GUIDE[i].has}}}`);
  if (i === 3) return state.live.version > 1 && state.live.template === state.tested;
  return Boolean(state.changes["A-1051"]?.opened);
};
function press(i) {
  const step = GUIDE[i];
  work(async () => {
    if (i < 3) await test(step.edit(state.tested), step.order);
    else if (i === 3) await publish();
    else await openHistory();
  });
}

function drawTop() {
  const wrong = wrongIds().length;
  const isLive = state.tested === state.live.template;
  $("version").textContent = isLive ? `Live prompt, version ${state.live.version}` : `Draft prompt, not live yet. Version ${state.live.version} is still live.`;
  $("score").innerHTML = wrong
    ? `<b>${wrong} of 10</b> customers get a wrong answer to “how is my order going?”`
    : '<b class="none">All 10</b> customers get a right answer to “how is my order going?”';
  $("clock").textContent = `Sample clock: ${show(sample.now)}`;
  const all = Object.values(results);
  const byModel = all.filter((r) => r.writer === "model").length;
  const why = all.find((r) => r.writer === "rules")?.why_rules;
  $("writer").textContent = byModel === all.length ? "Answers written by: a model"
    : byModel ? `Answers written by: a model (${byModel}) and plain rules (${all.length - byModel}), because ${why}`
      : `Answers written by: plain rules, because ${why}`;
  const next = GUIDE.findIndex((_, i) => !guideDone(i));
  $("guide").innerHTML = GUIDE.map((s, i) => `<li class="${guideDone(i) ? "done" : ""}">
    <button data-step="${i}" class="${i === next ? "" : "quiet"}">${guideDone(i) ? "✓" : `${i + 1}.`} ${esc(s.label)}</button>${esc(s.why)}</li>`).join("");
  $("guide").querySelectorAll("button").forEach((b) => {
    b.disabled = guideDone(+b.dataset.step);
    b.onclick = () => press(+b.dataset.step);
  });
}

function drawOrders() {
  $("orders").innerHTML = sample.orders.map((o) => {
    const r = results[o.id], bad = r.problems.length;
    return `<button data-id="${o.id}" aria-current="${o.id === state.selected}">
      <span class="mark ${bad ? "wrong" : "good"}" aria-label="${bad ? "Wrong answer" : "Right answer"}">${bad ? "✗" : "✓"}</span>
      <span><b>${o.id}</b> ${esc(o.title)}</span>
      <small>Agent says: ${sample.statuses[r.status]}. Real: ${r.facts.count} of ${r.facts.target}, ${sample.statuses[r.facts.status]}</small></button>`;
  }).join("");
  $("orders").querySelectorAll("button").forEach((b) => {
    b.onclick = () => {
      state.selected = b.dataset.id;
      save(); draw(); fillForm();
      if (matchMedia("(max-width: 1000px)").matches) $("detail").scrollIntoView({ behavior: "smooth" });
      else $("orders").querySelector(`[data-id="${state.selected}"]`).focus({ preventScroll: true });
    };
  });
}

function strip(o, r) {
  const f = r.facts, t = (x) => Date.parse(x), H = 3600e3, W = 7 * 24 * H;
  const counted = f.rows.filter((x) => x.counts);
  const ends = [f.now, f.promised, f.finish, ...r.sessions.flat(), ...f.runs.map((x) => x.end)].filter(Boolean).map(t);
  const from = Math.min(t(r.placed), ...r.sessions.map((s) => t(s[0])), t(f.now)) - 6 * H;
  const to = Math.max(...ends) + 10 * H, pos = (x) => ((t(x) - from) / (to - from)) * 100;
  const bar = (a, b, c, title) => `<b class="${c}" title="${esc(title)}" style="left:${pos(a)}%;width:${Math.max(0, pos(b) - pos(a))}%"></b>`;
  const label = (x, c, text) => `<i class="${c}" style="left:${pos(x)}%"></i><em class="${c}" style="${pos(x) > 60 ? `right:${100 - pos(x)}%` : `left:${pos(x)}%`}">${text}</em>`;
  const resets = [];
  if (f.next_reset) {
    let x = t(f.next_reset);
    while (x - W > from) x -= W;
    for (; x < to && resets.length < 6; x += W) resets.push(new Date(x).toISOString());
  }
  return `<div class="strip">${resets.map((x) => label(x, "reset", "weekly reset")).join("")}
    ${label(f.now, "now", "now")}${label(f.promised, "promised", "promised")}
    ${counted.map((x) => `<b class="hit" title="${esc(`Counted: ${show(x.at)}`)}" style="left:${pos(x.at)}%"></b>`).join("")}
    ${r.sessions.map((s) => bar(s[0], s[1], "booked", `Booked: ${show(s[0])} to ${show(s[1])}`)).join("")}
    ${f.runs.map((x) => bar(x.start, x.end, t(x.end) > t(f.promised) ? "run over" : "run", `Planned run: ${show(x.start)} to ${show(x.end)}`)).join("")}</div>
    <div class="key"><span style="--c:var(--ok)">run that counts</span><span style="--c:#56617a">pro is booked</span><span style="--c:var(--open)">planned run</span><span style="--c:var(--bad)">planned run after the promised time</span></div>`;
}

function drawDetail() {
  const o = order(), r = results[o.id], f = r.facts, bad = r.problems.length;
  const by = r.writer === "model" ? "Written by a model from the prompt below" : `Written by plain rules from the prompt below, because ${r.why_rules}`;
  const seen = f.pull.seen_at ? `Last good pull: ${show(f.pull.seen_at)}.` : "No pull has worked yet.";
  const real = { done: "done", on_time: "on time", late: "late", cannot_confirm: "nobody can tell yet" }[f.status];
  const finish = {
    done: "Nothing is left to play.",
    on_time: `Yes. The booked hours finish the last ${esc(o.unit)} by ${f.finish && show(f.finish)}, before ${show(f.promised)}.`,
    late: f.finish ? `No. The booked hours finish it by ${show(f.finish)}, after the promised ${show(f.promised)}.`
      : `No. The booked hours fit ${f.fit} of the ${f.target - f.count} missing run${f.target - f.count > 1 ? "s" : ""} before ${show(f.promised)}.`,
    cannot_confirm: `Nobody can tell yet. ${esc(r.truth)}`,
  }[f.status];
  $("detail").innerHTML = `
    <div class="head"><h2>${o.id}: ${esc(o.title)}</h2><span class="tag ${f.status}">Real state: ${real}, ${f.count} of ${f.target}</span></div>
    <div class="talk"><div><small>Customer, ${esc(o.game_name)}</small>${esc(o.question)}</div>
      <div class="agent"><small>Agent</small>${esc(r.reply)}</div></div>
    <div class="verdict ${bad ? "bad" : ""}">${bad ? `<p><b class="wrong">Wrong answer.</b> ${r.problems.map(esc).join(" ")}</p>` : '<p><b class="good">Right answer.</b> The check found nothing that the pull does not support.</p>'}</div>
    <p style="font-size:13px;color:var(--soft);margin-top:6px">${esc(by)}.</p>
    <h3>${o.game === "cod" ? "Which runs count? This game has no public API, so a checked screenshot is the proof" : "Which runs count?"}</h3>
    <p>${f.pull.error ? `<b class="wrong">${ERRORS[f.pull.error]}</b> ` : ""}${o.game === "cod" ? seen.replace("good pull", "copy of the pro's log") : seen} The pro logged ${o.pro_log}.</p>
    ${r.opened ? '<div class="row"><button id="again" class="quiet">Pull again now</button><button id="open">Customer opens their history: pull again</button></div>' : ""}
    ${f.rows.length ? `<div class="scroll"><table><thead><tr><th>When</th><th>Run</th><th>${{ d2: "Character", wow: "Timer", cod: "Proof" }[o.game]}</th><th>Counts?</th></tr></thead><tbody>
      ${f.rows.map((x) => `<tr class="${x.counts ? "yes" : "no"}"><td>${show(x.at)}</td><td>${esc(x.what)}</td><td>${esc(x.who)}</td><td>${x.counts ? "Counts" : `No. ${esc(x.reason)}`}</td></tr>`).join("")}</tbody></table></div>` : "<p>There are no runs in it.</p>"}
    <h3>Will it be done by the promised time?</h3>
    <p>${finish}</p>${f.remedy ? `<p class="remedy">To do: ${esc(f.remedy)}</p>` : ""}
    ${strip(o, r)}`;
  if (r.opened) {
    $("open").onclick = () => work(openHistory);
    $("again").onclick = () => work(async () => {
      await changeOrder(o.id, { ...state.changes[o.id], pulled_again: true });
      say("Still refused: the customer's history is private. The count stays as old as it was.", true);
    });
  }
}

function drawPrompt() {
  const r = results[state.selected], o = order();
  $("filled-title").textContent = `What the agent receives for ${o.id}`;
  $("filled").textContent = r.prompt;
  $("sizes").textContent = `${r.prompt.length} characters.${state.draft === state.tested ? "" : " This shows the last tested prompt, not your newest edit."}`;
  $("reacts").textContent = r.writer === "model" ? "A model writes the answers. It also gets a fixed instruction on the form of its answer."
    : `Fixed rules write the answers, because ${r.why_rules}. They react to the placeholders, not to your wording.`;
  const text = $("template").value;
  $("chips").querySelectorAll("button").forEach((b) => b.classList.toggle("in", text.includes(b.textContent)));
}

function draw() { drawTop(); drawOrders(); drawDetail(); drawPrompt(); }

const FORM = ["target", "run_minutes", "placed", "promised", "now"];
function fillForm() {
  const base = order(), change = state.changes[state.selected] || {}, form = $("form");
  const o = { ...base, ...(change.opened ? { pull: base.opened } : {}), ...change };
  $("own-title").textContent = `Change order ${o.id}`;
  $("pull-label").firstChild.textContent = o.game === "cod" ? "The pro's log, as JSON " : "Newest pull, as JSON ";
  for (const n of FORM) form[n].value = typeof o[n] === "string" ? o[n].slice(0, 16) : o[n];
  form.sessions.value = o.sessions.map((s) => s.map((x) => x.slice(0, 16).replace("T", " ")).join(" to ")).join("\n");
  form.pull.value = JSON.stringify(o.pull, null, 1);
  form.pull.dataset.was = form.pull.value;
  $("form-error").textContent = "";
}

function readForm() {
  const form = $("form"), change = { ...state.changes[state.selected] };
  for (const n of FORM) change[n] = n === "target" || n === "run_minutes" ? Number(form[n].value) : `${form[n].value}Z`;
  change.sessions = form.sessions.value.split("\n").filter((l) => l.trim()).map((line, i) => {
    const m = line.match(/^\s*(\d{4}-\d\d-\d\d)[ T](\d\d:\d\d)\s*(?:to|-)\s*(?:(\d{4}-\d\d-\d\d)[ T])?(\d\d:\d\d)\s*$/);
    if (!m) throw new Error(`Booked hours, line ${i + 1}: write it like 2026-12-21 20:00 to 2026-12-21 23:00.`);
    return [`${m[1]}T${m[2]}:00Z`, `${m[3] || m[1]}T${m[4]}:00Z`];
  });
  if (form.pull.value !== form.pull.dataset.was) {
    try { change.pull = JSON.parse(form.pull.value); } catch (e) { throw new Error(`The pull is not valid JSON. ${e.message}`); }
    if (change.pull === null) throw new Error("The pull must be a JSON object, starting with a curly brace.");
  }
  return change;
}

async function start() {
  sample = await call("/api/sample");
  state ??= fresh();
  if (!order()) state = fresh();
  $("template").value = state.draft;
  $("chips").innerHTML = Object.keys(sample.placeholders).map((n) => `<button type="button" class="quiet" title="${esc(sample.placeholders[n])}">{{${n}}}</button>`).join("");
  $("chips").querySelectorAll("button").forEach((b) => {
    const name = b.textContent.slice(2, -2);
    b.onmouseenter = b.onfocus = () => { $("about").textContent = `${name}: ${sample.placeholders[name]}.`; };
    b.onclick = () => {
      const box = $("template");
      box.setRangeText(b.textContent, box.selectionStart, box.selectionEnd, "end");
      box.dispatchEvent(new Event("input"));
      box.focus();
    };
  });
  let d;
  try { d = await call("/api/replay", { template: state.tested, changes: state.changes }); } catch (e) {
    if (!e.error) throw e;
    state = fresh(); save(); // kept work from an older version of this page
    say("Your kept changes could not be read again, so this is the sample.", true);
    $("template").value = state.draft;
    d = await call("/api/replay", { template: state.tested, changes: {} });
  }
  take(d.results);
  if ($("message").textContent.startsWith("The server did not answer")) say("");
  $("prompt-error").textContent = "";
  draw(); fillForm();
}

$("template").oninput = () => { if (!ready()) return; state.draft = $("template").value; $("prompt-error").textContent = ""; save(); drawPrompt(); };
$("test").onclick = () => { $("prompt-error").textContent = ""; work(() => test(state.draft), $("prompt-error")); };
$("publish").onclick = () => { $("prompt-error").textContent = ""; work(async () => { await test(state.draft); await publish(); }, $("prompt-error")); };
$("revert").onclick = () => { $("prompt-error").textContent = ""; work(() => test(state.live.template), $("prompt-error")); };
$("form").onsubmit = (e) => {
  e.preventDefault();
  $("form-error").textContent = "";
  const id = state.selected;
  work(async () => {
    await changeOrder(id, readForm());
    fillForm();
    say(`${id} was checked again with your changes.`);
    $("detail").scrollIntoView({ behavior: "smooth" });
  }, $("form-error"));
};
$("undo").onclick = () => work(async () => {
  const id = state.selected;
  await changeOrder(id, {});
  delete state.changes[id];
  save(); fillForm();
  say(`${id} is back to the sample.`);
}, $("form-error"));
$("reset").onclick = () => work(async () => {
  const old = state;
  state = fresh();
  try { await test(state.tested); } catch (e) { state = old; throw e; }
  fillForm();
  say("The sample data is back.");
});

window.addEventListener("pageshow", (e) => { if (e.persisted) location.reload(); });
work(start);
