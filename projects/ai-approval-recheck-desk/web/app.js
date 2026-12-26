const KEY = "approval-recheck-2";
const $ = (id) => document.getElementById(id);
const VERDICT = { stop: "Approval void", retest: "Repeat tests", holds: "Approval holds" };
const PATTERN_NAMES = {
  lock_recipient: "Lock to the address on file", person_approves: "A person approves each run", person_decides: "A person decides",
  fixed_fields: "Separate reading step, fixed fields only", masked: "Mask personal fields", consent: "Consent filter",
  change_vendor: "Move to another vendor", lower_limit: "Lower the limit", shorter_keep: "Delete sooner",
  lookup: "Exact lookup instead of a model", off_switch: "Off switch",
};

let samples, book, now, view, notes = {}, turn = 0;

const esc = (v) => String(v ?? "").replace(/[&<>"']/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" })[c]);
const num = (v) => Number(v).toLocaleString("en-US", { maximumFractionDigits: 1 });
const num2 = (v) => Number(v).toLocaleString("en-US", { minimumFractionDigits: 2, maximumFractionDigits: 4 });
const plural = (n, one, many) => `${num(n)} ${n === 1 ? one : many ?? one + "s"}`;
const tally = (count) => `Of ${view.queue.length} approvals, ${count("stop")} ${count("stop") === 1 ? "is" : "are"} void, ` +
  `${count("retest")} ${count("retest") === 1 ? "needs" : "need"} tests, ${count("holds")} still ${count("holds") === 1 ? "holds" : "hold"}.`;
const DATA_NAMES = { public: "public facts", internal: "internal data", contact: "contact details", purchases: "purchase history", candidate: "applicant data" };
const hours = (n) => plural(n, "hour");

function fresh() {
  const states = {};
  for (const [id, s] of Object.entries(samples)) states[id] = { approved: s.approved, now: s.now, note: s.note, team: s.now, teamNote: s.note, results: [] };
  return { tab: "systems", id: Object.keys(samples)[0], limits: { ...book.limits }, states };
}

function save() {
  try { localStorage.setItem(KEY, JSON.stringify(now)); } catch { /* private window: the page still works until it is closed */ }
}

function restore() {
  try {
    const old = JSON.parse(localStorage.getItem(KEY));
    if (old && samples[old.id] && Object.keys(samples).every((k) => typeof old.states[k].now === "string")) return old;
  } catch { /* unreadable: start from the samples */ }
  return fresh();
}

async function post(path, body) {
  let r;
  try {
    r = await fetch(`api/${path}`, { method: "POST", headers: { "content-type": "application/json" }, body: JSON.stringify(body) });
  } catch {
    throw new Error("The server did not answer. Check the connection and press again.");
  }
  const data = await r.json().catch(() => ({ error: `The server answered with an error (${r.status}).` }));
  if (!r.ok && !data.reasons) throw new Error(data.error || `The server answered with an error (${r.status}).`);
  return data;
}

function fail(e) {
  $("error").textContent = e ? e.message : "";
  $("error").hidden = !e;
}

// The address names the open system or tab, so the browser's back button stays on this page.
const place = () => (now.tab === "standards" ? "#standards" : `#${now.id}`);
const visit = () => { if (location.hash !== place()) history.pushState(null, "", place()); };

const ask = () => {
  const s = now.states[now.id];
  return { approved: s.approved, now: s.now, results: s.results, limits: now.limits };
};

async function refresh(extra, change, id = now.id) {
  // Only the newest question may paint: a slow older answer is dropped. Another system opens only once its answer is here.
  const mine = ++turn;
  const trial = change ? { ...now.states[id], ...change } : now.states[id];
  try {
    const checked = await post("check", { limits: now.limits, ...extra, approved: trial.approved, now: trial.now, results: trial.results });
    if (mine !== turn) return false;
    const next = { ...now.states, [id]: { ...trial, now: checked.now } };
    const states = Object.fromEntries(Object.entries(next).map(([k, s]) => [k, { approved: s.approved, now: s.now, results: s.results }]));
    const queue = await post("queue", { limits: now.limits, states });
    if (mine !== turn) return false;
    now.states = next;
    now.id = id;
    view = { ...checked, queue: queue.systems };
    save();
    fail();
    paint();
    readNote(id);
    return true;
  } catch (e) {
    if (mine === turn) fail(e);
    return false;
  }
}

async function readNote(id) {
  const s = now.states[id];
  const key = JSON.stringify([s.approved, s.now, s.note]);
  if (!s.note || notes[id]?.key === key) return;
  try {
    const r = await post("note", { approved: s.approved, now: s.now, note: s.note });
    notes[id] = { key, ...r };
    if (now.id === id && now.states[id].note === s.note) $("changed")?.replaceWith(html(changesBox()));
  } catch { /* the list of changes stands without the note */ }
}

function html(text) {
  const t = document.createElement("template");
  t.innerHTML = text;
  return t.content.firstElementChild;
}

function paint() {
  document.querySelectorAll("[data-tab]").forEach((b) => b.setAttribute("aria-current", b.dataset.tab === now.tab));
  $("systems").hidden = now.tab !== "systems";
  $("standards").hidden = now.tab !== "standards";
  const count = (v) => view.queue.filter((s) => s.verdict === v).length;
  $("summary").innerHTML = `<b>${tally(count)}</b> Pick a system to see which change broke it and the cheapest way out.`;
  $("queue").innerHTML = queueBox();
  $("detail").innerHTML = [verdictBox(), changesBox(), findingsBox(), optionsBox(), testsBox(), approveBox(), filesBox()].join("");
  $("standards").innerHTML = standardsPage();
}

function queueBox() {
  const rows = view.queue.map((s) => {
    const why = [s.broken && `${plural(s.broken, "standard")} broken`, s.open_tests && `${plural(s.open_tests, "test")} to run`].filter(Boolean).join(", ");
    const signed = now.states[s.id].record && !s.changes;
    return `<button type="button" class="row" data-pick="${s.id}" aria-current="${s.id === now.id}">
      <b>${esc(s.system)}</b><span class="tag ${s.verdict}">${VERDICT[s.verdict]}</span>
      <small>${esc(s.owner)} · ${signed ? "approved by you" : plural(s.changes, "change")}${why ? ` · ${why}` : ""}</small></button>`;
  });
  const total = view.queue.reduce((a, s) => [a[0] + s.test_hours.repeat, a[1] + s.test_hours.all], [0, 0]);
  return `<div class="list">${rows.join("")}</div>
    <p class="hint" style="margin-top:8px">Tests to run: ${num(total[0])} of ${hours(total[1])}. The other results still count.</p>`;
}

function verdictBox() {
  const f = view.findings.length, t = view.tests.filter((x) => x.state !== "ok").length;
  const together = Math.min(view.findings.filter((x) => x.causes.length > 1).length, f);
  const say = {
    stop: `${plural(f, "standard is", "standards are")} broken in the version the team has now.${together ? ` For ${together === f ? (f === 1 ? "it" : "each") : together === 1 ? "one of them" : `${together} of them`}, no single change is at fault: changes that are harmless alone break it together.` : ""}`,
    retest: `No standard is broken. ${plural(t, "test needs", "tests need")} a new result, about ${hours(view.test_hours.repeat)} of work.`,
    holds: view.changes.length === 0 ? "This is the approved version."
      : now.states[now.id].results.length ? "No standard is broken and each test has a passing result. You can approve this version."
        : "No standard is broken, and no test measures what changed. Under these standards it needs no new review.",
  }[view.verdict];
  return `<div class="verdict ${view.verdict}"><p class="who">${esc(view.system)}${view.owner ? ` · ${esc(view.owner)}` : ""}</p>
    <h2>${VERDICT[view.verdict]}</h2><p>${say}</p></div>`;
}

function changesBox() {
  const s = now.states[now.id], n = notes[now.id];
  const fits = n && n.key === JSON.stringify([s.approved, s.now, s.note]);
  const found = new Map(fits ? n.matches.map((m) => [m.change, m.quote]) : []);
  let note = esc(s.note);
  for (const q of new Set(found.values())) note = note.replace(esc(q), (x) => `<mark>${x}</mark>`);
  const items = view.changes.map((c) => `<li><span>${esc(c.text)}</span>${!fits ? "" : found.has(c.id)
    ? '<span class="tag holds">in the team\'s note</span>' : '<span class="tag stop">not in the note</span>'}</li>`).join("");
  const by = !fits ? "" : n.by === "model"
    ? `Note read by a model (${esc(n.label)}).${n.refused ? ` ${plural(n.refused, "answer")} refused: the quote is not in the note, or the change does not exist.` : ""}`
    : `Note read by word rules, without a model. ${esc(n.why)}.`;
  return `<section class="box" id="changed"><h3>What changed since the approval</h3>
    ${s.note ? `<p class="hint">The team's note:</p><blockquote>${note}</blockquote>` : ""}
    ${view.changes.length ? `<ul class="changes">${items}</ul>` : "<p>Nothing.</p>"}
    ${by ? `<p class="hint">${by} The verdict comes from the design files, not from the note.</p>` : ""}</section>`;
}

function findingsBox() {
  if (!view.findings.length) return "";
  const text = new Map(view.changes.map((c) => [c.id, c.text]));
  const parts = view.findings.map((f) => {
    const touched = new Set(f.causes.flatMap((c) => c.replace(/^[+-]/, "").split(".")[0].split(">")));
    const paths = f.paths.map((p) => `<div class="path"><small>${esc(p.carries)}</small>${p.steps
      .map((s) => `<span class="${touched.has(s.id) ? "new" : ""}">${esc(s.name)}</span>`).join("→")}</div>`).join("");
    const names = f.causes.map((c) => `<b>${esc(text.get(c))}</b>`);
    const cause = f.already ? "The approved version breaks this too, under the standards as they are set now. The team did not cause it."
      : names.length === 1 ? `Caused by one change: ${names[0]}.`
        : `Caused by ${names.length} changes together: ${names.join(" and ")}. ${names.length === 2 ? "Neither breaks it alone." : "With one fewer, the rest of them do not break it."}`;
    return `<div class="finding"><h4>${esc(f.title)}</h4><p>${esc(f.why)}</p>${paths}<p class="cause">${cause}</p></div>`;
  });
  return `<section class="box"><h3>Why the approval fell</h3>${parts.join("")}</section>`;
}

function optionsBox() {
  if (!view.findings.length) return "";
  let best = true;
  const cards = view.options.map((o, i) => {
    const h = o.hours, repair = o.kind === "repair";
    const head = repair ? (best ? "Keep all changes, cheapest repair" : "Keep all changes, next best") : o.all_held ? "Stay on the approved version" : "Release without part of it";
    const items = repair ? o.patches.map((p) => `<li>${esc(p.text)} <small>(${hours(p.build)}${p.people ? ` + ${hours(p.people)} of a person's time` : ""})</small></li>`)
      : o.held.map((t) => `<li>Hold back: ${esc(t.replace(/^New part: /, ""))}</li>`);
    const sum = [repair && `${hours(h.build)} to build`, h.people && `${hours(h.people)} of approvals in ${plural(now.limits.weeks, "week")}`, h.tests ? `${hours(h.tests)} of tests` : "no test to repeat"].filter(Boolean).join(" + ");
    const card = `<div class="option ${repair && best ? "best" : ""}"><h4>${head}</h4><p class="total">${hours(h.total)}</p><p class="sum">${sum}</p>
      <ul>${items.join("")}</ul>${o.others ? `<p class="sum">${plural(o.others, "other choice")} of the same size would also do.</p>` : ""}
      <button type="button" class="${repair && best ? "main" : ""}" data-option="${i}">${repair ? "Use this repair" : "Hold these back"}</button></div>`;
    if (repair) best = false;
    return card;
  });
  const none = view.options.some((o) => o.kind === "repair") ? "" : "<p>None of the known repair patterns clears this design. It needs a new design, or the change has to wait.</p>";
  const exact = view.exact || none ? "" : '<p class="hint">This design has too many faults to try each combination. The repair clears it, but a cheaper one may exist.</p>';
  const volumes = view.volumes.map((v) => `<label>${esc(v.name)}, runs a week<input type="number" min="0" max="100000000" step="any" data-volume="${esc(v.part)}" value="${v.per_week}"></label>`).join("");
  return `<section class="box"><h3>Ways out</h3><p class="hint">Each one was tried on the design and checked against the whole rule book.</p>
    ${none}${exact}<div class="options">${cards.join("")}</div>
    ${volumes ? `<form id="volumes"><div class="line">${volumes}<button>Work out again</button></div>
    <p class="hint">A person who approves each run costs little at low volume and a lot at high volume.</p></form>` : ""}</section>`;
}

function testsBox() {
  if (!view.tests.length) return '<section class="box"><h3>Tests</h3><p>The design has no model, so no test is needed.</p></section>';
  const state = { ok: ["holds", "still counts"], stale: ["retest", "repeat"], never: ["retest", "never run"], failed: ["stop", "too low"] };
  const open = view.tests.filter((t) => t.state !== "ok");
  const rows = view.tests.map((t) => `<tr><td><b>${esc(t.name)}</b><br><small>${esc(t.measures)}</small></td>
    <td><span class="tag ${state[t.state][0]}">${state[t.state][1]}</span></td>
    <td>${t.because.length ? t.because.map(esc).join("<br>") : t.state === "never" ? "The design needs this test now." : t.state === "failed" ? `The recorded result, ${num2(t.score)}, is below the pass mark.` : t.fresh ? "Result recorded for this version." : "Nothing it measures has changed."}</td>
    <td class="n" data-h="Pass mark">${t.pass.toFixed(2)}</td><td class="n" data-h="Work">${t.hours} h</td>
    <td data-h="Result">${t.state === "ok" ? num2(t.score) : `<input type="number" name="${t.kind}" min="0" max="1" step="0.01" placeholder="0.00" aria-label="${esc(t.name)} result">`}</td></tr>`).join("");
  return `<section class="box"><h3>Tests</h3>${open.length && view.findings.length ? '<p class="hint">Choose a way out first. A repair changes what the tests measure.</p>' : ""}
    <form id="tests" novalidate><div class="scroll"><table class="stack"><thead><tr><th>Test</th><th>State</th><th>Why</th><th class="n">Pass mark</th><th class="n">Work</th><th>Result</th></tr></thead>
    <tbody>${rows}</tbody></table></div>${open.length ? "<button>Record results</button>" : ""}</form></section>`;
}

function approveBox() {
  const record = now.states[now.id].record;
  const nothing = !view.changes.length;
  const facts = record ? Object.entries(record.covers) : [];
  const given = record ? `<p><b>Approved ${esc(record.approved_at)}</b>, fingerprint <code>${esc(record.fingerprint)}</code>.
      Later versions are compared with this one.</p>
      <details><summary>The ${facts.length} facts this approval rests on</summary><p>${facts.map(([k, v]) => `<code>${esc(k)}: ${esc(v)}</code>`).join("<br>")}</p></details>
      ${nothing && record.repaired ? `<p><button type="button" id="again">Check the team's first version again</button></p>` : ""}` : "";
  const text = nothing ? "" : `<p>An approval covers the facts that a standard or a test reads. When one of them changes, this page shows what it breaks.</p>
      <p><button type="button" class="main" id="approve">Approve this version</button></p><div id="refused" role="status"></div>`;
  return `<section class="box"><h3>Approval</h3>${given}${text || (record ? "" : "<p>Nothing to approve: this is the approved version.</p>")}</section>`;
}

function filesBox() {
  const s = now.states[now.id];
  return `<section class="box"><h3>Design files</h3><details id="files"><summary>Edit the design, or paste your own</summary>
    <p class="hint">Parts are <code>text</code>, <code>data</code>, <code>model</code>, <code>rule</code>, <code>action</code> or <code>copy</code>. A flow is <code>a > b</code>, with its controls behind it:
    <code>masked</code>, <code>consent</code>, <code>fixed_fields</code>, <code>person_approves</code>. Do not paste secrets.</p>
    <form id="design"><div class="files"><label>Approved version<textarea name="approved" spellcheck="false">${esc(s.approved)}</textarea></label>
    <label>Version now<textarea name="now" spellcheck="false">${esc(s.now)}</textarea></label></div>
    <label class="hint" style="display:block">The team's note<input name="note" maxlength="2000" style="display:block;width:100%" value="${esc(s.note)}"></label>
    <p style="margin-top:10px"><button>Check this version</button></p></form></details></section>`;
}

function standardsPage() {
  const count = (v) => view.queue.filter((s) => s.verdict === v).length;
  const hit = view.queue.filter((s) => s.verdict === "stop").map((s) => esc(s.system)).join(", ");
  const table = (heads, rows) => `<div class="scroll"><table class="stack"><thead><tr>${heads.map((h) => `<th>${h}</th>`).join("")}</tr></thead><tbody>${rows
    .map((cells) => `<tr>${cells.map((c, i) => (i ? `<td data-h="${heads[i]}">${c}</td>` : `<td><b>${c}</b></td>`)).join("")}</tr>`).join("")}</tbody></table></div>`;
  const patterns = Object.entries(book.patterns).map(([k, p]) => [PATTERN_NAMES[k], hours(p.build), p.minutes ? `${p.minutes} minutes` : "none"]);
  return `<section class="box"><h3>Try a stricter or looser standard</h3>
      <form id="limits"><div class="line">
      <label>Refund without a person, up to $<input type="number" name="refund" min="0" max="1000000" step="any" required value="${now.limits.refund}"></label>
      <label>Days a copy may keep personal data<input type="number" name="keep_days" min="0" max="3650" step="1" required value="${now.limits.keep_days}"></label>
      <label>Weeks of approvals to count<input type="number" name="weeks" min="1" max="104" step="1" required value="${now.limits.weeks}"></label>
      <button class="main">Apply to all systems</button></div></form>
      <p role="status"><b>${tally(count)}</b>${hit ? ` Void: ${hit}.` : ""}</p></section>
    <section class="box"><h3>Architecture standards</h3>${table(["Standard", "Related outside reference"], Object.values(book.standards).map((s) => [esc(s.title), esc(s.reading)]))}
      <p class="hint">The references are this demo's own reading, not legal advice.</p></section>
    <section class="box"><h3>Tests</h3>${table(["Test", "Measures", "Pass mark", "Work"], Object.values(book.tests).map((t) => [esc(t.name), esc(t.measures), t.pass.toFixed(2), hours(t.hours)]))}</section>
    <section class="box"><h3>Repair patterns and what they cost</h3>${table(["Pattern", "To build", "A person's time per run"], patterns)}</section>
    <section class="box"><h3>Vendor register</h3>${table(["Vendor", "Data its contract allows"], Object.values(book.vendors).map((v) => [esc(v.name), esc(["public", ...v.allows].map((x) => DATA_NAMES[x]).join(", "))]))}</section>`;
}

const toTop = () => $("detail").scrollIntoView({ block: "start", behavior: "smooth" });

document.addEventListener("click", async (e) => {
  const b = e.target.closest("button");
  if (!b || !view) return;
  if (b.dataset.tab) {
    now.tab = b.dataset.tab;
    save();
    fail();
    paint();
    visit();
  } else if (b.dataset.pick) {
    if (await refresh({}, null, b.dataset.pick)) {
      visit();
      if (matchMedia("(max-width: 900px)").matches) toTop();
    }
  } else if (b.dataset.option) {
    b.disabled = true;
    if (await refresh({}, { now: view.options[b.dataset.option].design })) toTop();
    else b.disabled = false;
  } else if (b.id === "approve") {
    await approve(b);
  } else if (b.id === "again") {
    if (await refresh({}, { now: now.states[now.id].team, note: now.states[now.id].teamNote, results: [] })) toTop();
  } else if (b.id === "reset") {
    const before = now;
    now = fresh();
    notes = {};
    if (await refresh()) {
      visit();
      scrollTo({ top: 0 });
    } else now = before;
  }
});

function byAddress() {
  const want = location.hash.slice(1);
  if (want === "standards") now.tab = "standards";
  else if (Object.hasOwn(samples, want)) {
    now.tab = "systems";
    return want;
  }
  return now.id;
}

addEventListener("popstate", () => { if (view) refresh({}, null, byAddress()); });

async function approve(b) {
  b.disabled = true;
  const id = now.id, s = now.states[id], repaired = s.now !== s.team;
  try {
    const r = await post("approve", ask());
    if (now.id !== id) return;
    if (r.reasons) {
      $("refused").innerHTML = `<div class="refused"><b>Not approved.</b><ul>${r.reasons.map((x) => `<li>${esc(x)}</li>`).join("")}</ul></div>`;
    } else if (await refresh({}, { approved: r.design, now: r.design, note: "", results: [], record: { ...r, repaired } })) {
      $("approve")?.focus();
    }
  } catch (err) {
    fail(err);
  }
  b.disabled = false;
}

document.addEventListener("submit", async (e) => {
  e.preventDefault();
  const form = e.target;
  if (form.id === "volumes") {
    const volumes = {};
    for (const i of form.querySelectorAll("[data-volume]")) if (i.value !== "") volumes[i.dataset.volume] = Number(i.value);
    await refresh({ volumes });
  } else if (form.id === "tests") {
    const given = [];
    for (const t of view.tests) {
      const raw = form.elements[t.kind]?.value;
      if (raw === undefined || raw === "") continue;
      if (!(Number(raw) >= 0 && Number(raw) <= 1)) return fail(new Error(`${t.name}: write a share between 0 and 1, such as 0.95.`));
      given.push({ kind: t.kind, score: Number(raw), facts: t.facts });
    }
    if (!given.length) return fail(new Error("Write at least one test result first."));
    const kinds = new Set(given.map((g) => g.kind));
    await refresh({}, { results: [...now.states[now.id].results.filter((r) => !kinds.has(r.kind)), ...given] });
  } else if (form.id === "design") {
    const f = new FormData(form), s = now.states[now.id];
    if (await refresh({}, { approved: f.get("approved"), now: f.get("now"), note: f.get("note"),
      team: f.get("now"), teamNote: f.get("note"), record: f.get("approved") === s.approved ? s.record : undefined })) toTop();
  } else if (form.id === "limits") {
    const f = new FormData(form), before = now.limits;
    now.limits = { refund: Number(f.get("refund")), keep_days: Number(f.get("keep_days")), weeks: Number(f.get("weeks")) };
    if (!await refresh()) now.limits = before;
  }
});

try {
  const r = await fetch("api/start");
  ({ samples, book } = await r.json());
  now = restore();
  now.id = byAddress();
  if (!await refresh()) {
    now = fresh();
    if (!await refresh()) throw new Error("no first answer");
  }
  history.replaceState(null, "", place());
} catch {
  fail(new Error("The page could not load its data. Reload to try again."));
}
