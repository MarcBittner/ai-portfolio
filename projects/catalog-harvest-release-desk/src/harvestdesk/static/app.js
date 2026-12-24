const $ = (id) => document.getElementById(id);
const esc = (v) => String(v ?? "").replace(/[&<>"']/g, (c) => `&#${c.charCodeAt(0)};`);
const num = (n) => Number(n).toLocaleString("en-US");
const few = (n, word) => `${num(n)} ${word}${n === 1 ? "" : "s"}`;

const KIND = {
  takedown: ["×", "c-ask", "Access closed"], ask: ["?", "c-ask", "Needs your answer"],
  reject: ["!", "c-send", "Held for the source team"], duplicate: ["!", "c-send", "Already listed"],
  older: ["!", "c-send", "Older copy, not used"], wait: ["…", "c-hold", "Waits for a full read"],
  retire: ["×", "c-gone", "Removed"], missing: ["…", "c-hold", "Missing, stays for now"],
  rekey: ["→", "c-change", "New identifier, page stays"], update: ["~", "c-change", "Updated"],
  add: ["+", "c-add", "Added"], kept: ["=", "", "Kept by your answer"],
  unread: ["…", "c-hold", "Not read, stays"], same: ["", "", "No change"],
};
let current = "earth", plan = null, own = null, ownAnswers = {}, filter = "", turn = 0;

async function call(path, method = "GET", body) {
  const reply = await fetch(path, {
    method, headers: body ? { "Content-Type": "application/json" } : {}, body: body && JSON.stringify(body),
  });
  const data = await reply.json().catch(() => ({ error: `The server answered ${reply.status}.` }));
  if (!reply.ok) throw new Error(data.error || `The server answered ${reply.status}.`);
  return data;
}

function say(text) {
  $("message").textContent = text;
  $("message").hidden = !text;
}

async function run(work, done = "") {
  say("");
  document.body.style.cursor = "progress";
  const buttons = [...document.querySelectorAll("button:not(:disabled)")];
  buttons.forEach((b) => (b.disabled = true));
  try {
    const text = await work();
    say(typeof text === "string" ? text : done);
  } catch (error) {
    say(error.message);
    await refresh().catch(() => {});
  } finally {
    buttons.forEach((b) => (b.disabled = false));
    document.body.style.cursor = "";
  }
}

const cell = (action, title) => `<i class="cell ${KIND[action][1]}" title="${esc(title)}">${KIND[action][0]}</i>`;

function maps(p) {
  const gone = new Set(p.plain.removed_ids), changed = new Set(p.plain.updated_ids);
  const known = p.items.filter((i) => i.catalog_id).sort((a, b) => (a.key < b.key ? -1 : a.key > b.key ? 1 : 0));
  const live = known.filter((i) => !(i.action === "add"));
  const plain = live.map((i) => {
    const a = gone.has(i.catalog_id) ? "retire" : changed.has(i.catalog_id) ? "update" : "same";
    return cell(a, `${i.title}: ${KIND[a][2].toLowerCase()}`);
  }).join("") + cell("add", "Added as a new page").repeat(p.plain.added);
  const news = p.items.filter((i) => !i.catalog_id || i.action === "add");
  const desk = [...live, ...news].map((i) => cell(i.action, `${i.title}: ${KIND[i.action][2].toLowerCase()}`)).join("");
  const used = [...new Set(["retire", ...(p.plain.added ? ["add"] : []), ...p.items.map((i) => i.action)])].filter((a) => a !== "same");
  const off = (s) => `takes <span class="${s.removed ? "bad" : "good"}">${num(s.removed)}</span> off the catalog` +
    (p.id === "own" ? "" : `, breaks <span class="${s.links ? "bad" : "good"}">${num(s.links)}</span> inbound links`) +
    (s.opened ? `, and makes <span class="bad">${num(s.opened)}</span> closed ${s.opened === 1 ? "dataset" : "datasets"} public` : "");
  return `<div class="columns maps">
    <div><h3>If a plain sync ran tonight</h3><div class="map">${plain}</div><p>It ${off(p.plain)}.</p></div>
    <div><h3>What this desk lets out</h3><div class="map">${desk}</div><p>It ${off(p.desk)}.</p></div></div>
    <div class="legend"><span>One square is one dataset.</span>${used.map((a) =>
      `<span>${cell(a, "")}${KIND[a][2]}</span>`).join("")}</div>`;
}

const show = (v) => (v === undefined || v === null ? "nothing" : typeof v === "string" ? v : JSON.stringify(v));
const diff = (list) => list.map((c) => `<div><b>${esc(c.field)}</b>: ${esc(show(c.old))} <b>→</b> ${esc(show(c.new))}</div>`).join("");
const more = (list) => list?.length ? `<details><summary>${few(list.length, "field")} differ${list.length === 1 ? "s" : ""}</summary>${diff(list)}</details>` : "";

function questions(p) {
  if (!p.questions.length) return "";
  return `<h2>Questions for you</h2>` + p.questions.map((q) => {
    if (q.answer) {
      const o = q.options.find((x) => x.value === q.answer);
      return `<div class="question done"><p>${esc(q.text)}</p><b>Answered: ${esc(o?.label)}</b>${q.note ? ` (${esc(q.note)})` : ""}
        <button class="quiet" data-q="${esc(q.id)}">Change answer</button></div>`;
    }
    const note = q.needs_note ? `<label>Approved by, or ticket number <input data-note maxlength="200"></label>` : "";
    return `<div class="question"><p><b>${esc(q.text)}</b></p>${note}<div class="options ${q.kind === "match" ? "" : "inline"}">${q.options.map((o) => `
      <div class="option"><button data-q="${esc(q.id)}" data-a="${esc(o.value)}" ${o.taken ? "disabled" : ""}>${esc(o.label)}</button>
      <div>${o.title ? `${esc(o.title)}<br>` : ""}<small>${esc(o.detail)}${o.taken ? " Already taken by another answer." : ""}</small>${more(o.changes)}</div></div>`).join("")}</div></div>`;
  }).join("");
}

function table(p) {
  const rows = p.items.filter((i) => (filter ? i.action === filter : i.action !== "same"));
  const options = Object.keys(KIND).filter((a) => p.counts[a])
    .map((a) => `<option value="${a}" ${a === filter ? "selected" : ""}>${KIND[a][2]} (${p.counts[a]})</option>`).join("");
  return `<h2>Every change and its reason</h2>
    <div class="row"><label>Show <select data-filter><option value="">All but “No change”</option>${options}</select></label></div><br>
    <div class="box tall"><table><tr><th>Outcome</th><th>Dataset</th><th>Why</th></tr>${rows.map((i) => `
      <tr><td><span class="tag">${cell(i.action, "")}${KIND[i.action][2]}</span></td>
      <td>${esc(i.title)}<br><small><code>${esc(i.key)}${i.new_key ? ` → ${esc(i.new_key)}` : ""}</code></small></td>
      <td>${esc(i.why)}${more(i.changes)}</td></tr>`).join("") || `<tr><td colspan="3">Nothing here.</td></tr>`}</table></div>`;
}

const note = (p) => p.note ? `<h2>Note to the source team</h2><pre data-note-text>${esc(p.note)}</pre>
  <button class="quiet" data-copy>Copy note</button>` : "";

function drawDetail() {
  const p = plan, faults = Object.entries(p.faults);
  $("detail").innerHTML = `<p class="head">${esc(p.verdict.head)}</p><p>${esc(p.verdict.text)}</p>${maps(p)}
    <div class="row">
      <button data-publish ${p.publishable ? "" : "disabled"}>${p.publishable ? `Publish ${few(p.publishable, "change")}` : "Nothing to publish"}</button>
      <button class="quiet" data-harvest>Harvest again</button>
      <label>Break the source on purpose <select id="fault"><option value="">No fault</option>${faults.map(([v, t]) =>
        `<option value="${v}">${esc(t)}</option>`).join("")}</select></label></div>
    ${questions(p)}${table(p)}
    <div class="columns"><div><h2>How the read went</h2><pre>${esc(p.log.join("\n"))}</pre></div><div>${note(p)}</div></div>`;
}

function drawOwn() {
  $("own-result").innerHTML = own ? `<p class="head">${esc(own.verdict.head)}</p><p>${esc(own.verdict.text)}</p>
    ${maps(own)}${questions(own)}${table(own)}${note(own)}` : "";
}

function drawBoard(b) {
  $("night").textContent = `Night of ${b.night}. Which of tonight's changes may reach the public data catalog?`;
  $("sources").innerHTML = `<tr><th>Source</th><th class="n">Records read</th><th class="n">A plain sync removes</th>
    <th class="n">This desk removes</th><th class="n">Ready</th><th class="n">Questions</th><th>State</th></tr>` + b.sources.map((s) => `
    <tr aria-current="${s.id === current}"><td><button class="link" data-source="${s.id}">${esc(s.name)}</button><br><small>${esc(s.connector)}</small></td>
    <td class="n">${s.evidence.received} of ${s.evidence.declared ?? "?"}</td><td class="n ${s.plain_removes ? "bad" : ""}">${s.plain_removes}</td>
    <td class="n">${s.desk_removes}</td><td class="n">${s.ready}</td><td class="n">${s.open}</td><td>${esc(s.status)}</td></tr>`).join("");
  $("releases").innerHTML = `<tr><th>Release</th><th>What went out</th><th></th></tr>` + b.releases.map((r) => `
    <tr><td>${r.id}, ${esc(r.made_at)}<br><small>${esc(r.source)}</small></td><td>${esc(r.summary)}${r.notes ? `<br><small>${esc(r.notes)}</small>` : ""}</td>
    <td>${r.automatic ? "<small>Automatic</small>" : r.undone ? "<small>Undone</small>" : `<button class="quiet" data-undo="${r.id}">Undo</button>`}</td></tr>`).join("");
  for (const [k, v] of Object.entries(b.policy)) $("policy").elements[k].value = v;
}

async function refresh() {
  const mine = ++turn;
  const [b, d] = await Promise.all([call("/api/board"), call(`/api/sources/${current}`)]);
  if (mine !== turn) return;
  plan = d;
  if (filter && !plan.counts[filter]) filter = "";
  drawBoard(b);
  drawDetail();
}

async function checkOwn() {
  const f = $("check").elements;
  own = await call("/api/check", "POST", {
    before: f.before.value, after: f.after.value, declared: f.declared.value === "" ? null : Number(f.declared.value),
    nights: Number(f.nights.value), missed: Number(f.missed.value), limit_percent: Number(f.limit_percent.value),
    answers: ownAnswers,
  });
  filter = "";
  drawOwn();
}

async function answer(button, isOwn) {
  const id = button.dataset.q, choice = button.dataset.a ?? null;
  const text = button.closest(".question").querySelector("[data-note]")?.value ?? "";
  if (isOwn) {
    if (choice === null) delete ownAnswers[id]; else ownAnswers[id] = choice;
    return checkOwn();
  }
  await call(`/api/sources/${current}/answer`, "POST", { question_id: id, answer: choice, note: text });
  await refresh();
}

document.addEventListener("click", (event) => {
  const b = event.target.closest("button");
  if (!b) return;
  const d = b.dataset, isOwn = Boolean(b.closest("#own"));
  if (d.source) { current = d.source; filter = ""; run(refresh); }
  else if ("q" in d) run(() => answer(b, isOwn));
  else if ("publish" in d) run(async () => {
    await call(`/api/sources/${current}/publish`, "POST", { fingerprint: plan.fingerprint });
    await refresh();
    return "Published. You can undo it under Releases.";
  });
  else if ("harvest" in d) run(async () => {
    await call(`/api/sources/${current}/harvest`, "POST", { fault: $("fault").value || null });
    await refresh();
  });
  else if (d.undo) run(async () => {
    const r = await call(`/api/releases/${d.undo}/undo`, "POST", {});
    current = r.source;
    await refresh();
    return `${few(r.restored, "dataset")} put back.` + (r.skipped ? ` ${r.skipped} left alone, because they changed later.` : "");
  });
  else if ("copy" in d) {
    const text = b.previousElementSibling;
    navigator.clipboard?.writeText(text.textContent).then(() => say("Note copied."), () => {
      getSelection().selectAllChildren(text);
      say("Your browser blocked copying. The note is selected; copy it from there.");
    });
  }
});

document.addEventListener("change", (event) => {
  if (!event.target.matches("[data-filter]")) return;
  filter = event.target.value;
  event.target.closest("#own") ? drawOwn() : drawDetail();
});

$("reset").onclick = () => run(async () => {
  await call("/api/reset", "POST", {});
  current = "earth"; filter = "";
  await refresh();
}, "Sample data is back to the start.");

$("policy").onsubmit = (event) => {
  event.preventDefault();
  const f = event.target.elements;
  run(async () => {
    await call("/api/policy", "PUT", { nights: Number(f.nights.value), limit_percent: Number(f.limit_percent.value) });
    await refresh();
  }, "Rules applied to all three sources.");
};

$("resolve").onsubmit = (event) => {
  event.preventDefault();
  $("resolved").innerHTML = "";
  run(async () => {
    const r = await call(`/api/resolve?id=${encodeURIComponent(event.target.elements.id.value)}`);
    $("resolved").innerHTML = `<p><b>${esc(r.title)}</b><br>${esc(r.state)}<br><small>Permanent id <code>${esc(r.catalog_id)}</code>,
      source identifier <code>${esc(r.identifier)}</code>${r.earlier.length ? `, earlier <code>${r.earlier.map(esc).join(", ")}</code>` : ""}</small></p>`;
  });
};

$("load").onclick = () => run(async () => {
  const file = await call(`/api/sources/${$("sample").value}/live`);
  const f = $("check").elements;
  f.before.value = f.after.value = JSON.stringify(file, null, 1);
  f.declared.value = file.dataset.length;
  own = null; ownAnswers = {};
  drawOwn();
}, "Loaded. Now edit the New harvest box: delete a dataset, or change an identifier.");

$("check").onsubmit = (event) => { event.preventDefault(); ownAnswers = {}; run(checkOwn); };

for (const name of ["desk", "own"]) $(`tab-${name}`).onclick = () => {
  for (const n of ["desk", "own"]) {
    $(n).hidden = n !== name;
    $(`tab-${n}`).setAttribute("aria-pressed", n === name);
  }
  filter = "";
};

run(refresh);
