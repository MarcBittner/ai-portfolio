"use strict";
const $ = (id) => document.getElementById(id);
const esc = (s) => String(s).replace(/[&<>"']/g, (c) => `&#${c.charCodeAt(0)};`);
const code = (s) => esc(s).replace(/`([^`]+)`/g, "<code>$1</code>");
const KEY = "network-guide-dry-run";
let shipped, state, run, turn = 0;

async function call(path, body) {
  let r;
  try {
    r = await fetch(path, body ? {method: "POST", headers: {"content-type": "application/json"}, body: JSON.stringify(body), signal: AbortSignal.timeout(30000)} : {signal: AbortSignal.timeout(30000)});
  } catch {
    throw new Error("The server did not answer. Your guide is kept in this browser. Try again in a few seconds.");
  }
  const data = await r.json().catch(() => null);
  if (!r.ok || !data) throw new Error(data?.error || "The guide could not be followed. Try again, or press Reset sample data.");
  return data;
}

const fresh = (sample) => ({sample: sample.id, original: sample.guide, guide: sample.guide, done: [],
  reader: structuredClone(shipped.reader), author: structuredClone(shipped.author)});

// The page only takes over a state the server could work with.
async function change(next) {
  const mine = ++turn;
  try {
    const r = await call("/api/run", {guide: next.guide, original: next.original, reader: next.reader, author: next.author});
    if (mine !== turn) return null;
    state = next;
    run = r;
    try { localStorage.setItem(KEY, JSON.stringify(state)); } catch { /* private mode: kept until reload */ }
    $("error").hidden = true;
    draw();
    return null;
  } catch (e) {
    if (mine !== turn) return null;
    if (run) draw();
    $("error").textContent = e.message;
    $("error").hidden = false;
    $("error").scrollIntoView({block: "nearest"});
    return e.message;
  }
}

function draw() {
  $("sample").innerHTML = shipped.samples.map((s) => `<option value="${s.id}"${s.id === state.sample ? " selected" : ""}>${esc(s.name)}</option>`).join("") +
    (state.sample === "own" ? "<option value='own' selected>Your own guide</option>" : "");
  drawVerdict(); drawLanes(); drawStop(); drawGuide(); drawChanges(); drawMachines();
}

function place(f) {
  if (!f) return "gets to the end";
  if (f.kind === "restart") return "gets through, but a restart loses settings";
  return `is ${f.kind === "lockout" ? "locked out" : "stuck"} at step ${f.step}`;
}

function drawVerdict() {
  const f = run.finding, a = run.author.finding;
  let head, text = "This page types a setup guide word for word on two model machines, the author's and a fresh one, and finds the line where a reader gets stuck." +
    (run.fixes.length ? " Press the blue button to correct the guide." : "");
  const unsure = [...run.reader.steps, ...run.author.steps].some((s) => s.state === "not judged");
  if (!run.reader.steps.length) { head = "No steps found in this guide."; text = "Write steps as numbered headings, such as \"## 1. Set the address\"."; }
  else if (!run.reader.steps.some((s) => s.commands.length)) { head = "No commands found in this guide."; text = "Put commands in a code block marked bash."; }
  else if (!f && !a) { head = unsure ? "No stop found, but not every step could be judged." : "The guide works on both machines, and survives a restart."; text = state.done.length ? `It took ${state.done.length} change${state.done.length === 1 ? "" : "s"} to the text. They are listed below the guide.` : ""; }
  else if (!f || f.kind === "restart") head = (!a || a.kind === "restart") ? unsure ? "No stop found before a restart, but not every step could be judged." : `Every step works until ${f ? "the reader's machine" : "the author's machine"} restarts.` : `The reader ${place(f)}. The author ${place(a)}.`;
  else head = `${a && a.kind !== "restart" ? `The author ${place(a)}` : "The guide works for its author"}. The reader ${place(f)}.`;
  const empty = !run.reader.steps.some((s) => s.commands.length);
  $("verdict").innerHTML = `<h1 class="${f || a || empty ? "stop" : unsure ? "note" : "ok"}">${esc(head)}</h1>${text ? `<p>${esc(text)}</p>` : ""}`;
}

// class, word, and the mark that stands for the word on a phone
const CELL = {ok: ["s-ok", "works", "✓"], stuck: ["s-stop", "stuck", "✕"], "locked out": ["s-stop", "locked out", "✕"], "not judged": ["s-note", "not judged", "?"], "not reached": ["", "not reached", "–"], lost: ["s-lost", "lost", "✕"]};
function drawLanes() {
  const steps = run.reader.steps;
  if (!steps.length) { $("lanes").innerHTML = ""; return; }
  const lane = (who, m, r) => `<tr><th class="who" scope="row">${who}<small>${esc(m.uplink)}, ${esc(m.private)}, ${m.console ? "console" : "SSH"}</small></th>` +
    [...r.steps.map((s) => s.state), r.restart].map((s) => `<td class="${CELL[s][0]}"><span class="word">${CELL[s][1]}</span><span class="mark" role="img" aria-label="${CELL[s][1]}">${CELL[s][2]}</span></td>`).join("") + "</tr>";
  $("lanes").innerHTML = `<table class="lanes"><tr><th><span class="mark">Step</span></th>${steps.map((s) => `<th scope="col">${s.number}<span class="word">. ${esc(s.title)}</span></th>`).join("")}<th scope="col"><span class="word">After a restart</span><span class="mark">Restart</span></th></tr>
    ${lane("Author", state.author, run.author)}${lane("Reader", state.reader, run.reader)}</table>`;
  const box = $("lanes"), hit = box.querySelector(".s-stop") || box.querySelector("tr:last-child .s-lost");
  if (hit) box.scrollLeft = Math.max(0, hit.offsetLeft + hit.offsetWidth - box.clientWidth + 90);
}

function drawStop() {
  const f = run.finding;
  const back = state.done.length ? `<button data-undo>Undo last change</button>` : "";
  if (!f) {
    const open = run.reader.steps.flatMap((s) => s.commands.filter((c) => c.state === "not judged").map((c) => `<li>Step ${s.number}: <code>${esc(c.typed.split("\n")[0])}</code><br>${esc(c.output)}</li>`));
    $("stop").innerHTML = run.reader.steps.some((s) => s.commands.length) ? `<div class="done${open.length ? " unsure" : ""}"><h2>${open.length ? "Check these commands yourself" : "No stop found"}</h2>${open.length ? `<ul class="lost">${open.join("")}</ul>` : ""}<p>${run.author.finding ? "The author's machine has a problem now. Compare the two rows above." : "Copy the guide, or change a machine below and see whether it still works."}</p></div>
      <div class="row"><button class="main" data-copy>Copy the guide</button>${back}</div>` : "";
    return;
  }
  const step = run.reader.steps.find((s) => s.number === f.step);
  const row = step?.commands.find((c) => c.line === f.line);
  const screen = row ? `<div class="term mono"><b># ${esc(row.typed || row.raw)}</b>${row.output ? `\n${esc(row.output)}` : ""}${f.kind === "lockout" ? `\n<i>${f.session ? "A new SSH login does not get in. The session that is open now may stay up until it is closed." : "The session stops here. A new SSH login does not get in."}</i>` : ""}</div>` : "";
  const hops = f.hops?.length > 1 ? `<h3>${f.kind === "lockout" ? "Where the reader's packet goes" : "Where the test packet goes"}</h3><ul class="hops">${f.hops.map((h) => `<li class="${h.ok ? "" : "bad"}">${esc(h.text)}</li>`).join("")}</ul>` : "";
  const fixes = run.fixes.map((x, n) => `<div class="fix"><button ${n ? "" : 'class="main"'} data-fix="${n}">${esc(x.label)}</button><p>${esc(x.about)} ${esc(x.reaches)}</p></div>`).join("");
  $("stop").innerHTML = `<p class="crumb">${step ? `Step ${step.number}: ${esc(step.title)}` : "After the last step"}</p>
    <h2 class="stop">${esc(f.title)}</h2>${screen}<p>${esc(f.why)}</p>
    ${f.lost ? `<p>Gone after a restart:</p><ul class="lost">${f.lost.map((x) => `<li>${esc(x)}</li>`).join("")}</ul>` : hops}
    <h3>${run.fixes.length ? "Change the guide" : "No repair found"}</h3>
    ${fixes || "<p>No single edit gets the reader further. Press \"Use your own guide\" to edit the text yourself.</p>"}
    ${run.tried.length ? `<h3>Tried, and no help</h3><ul class="tried">${run.tried.map((t) => `<li><strong>${esc(t.label)}.</strong> ${esc(t.result)}</li>`).join("")}</ul>` : ""}
    ${back}`;
}

function drawGuide() {
  const lines = run.guide.split("\n"), rows = new Map(), f = run.finding;
  for (const s of run.reader.steps) for (const c of s.commands) for (let n = c.line; n <= c.last; n++) rows.set(n, {...c, first: n === c.line});
  const old = new Set(state.original.split("\n"));
  let html = "", open = null;
  lines.forEach((line, n) => {
    const fresh = line.trim() && !old.has(line) ? " new" : "";
    const fence = line.match(/^\s*(?:```+|~~~+)\s*([\w-]*)\s*([\w-]*)/);
    if (fence) {
      if (open) { html += "</div>"; open = null; }
      else {
        open = /^(bash|sh|shell|console)$/.test(fence[1]) ? "bash" : "text";
        html += `<div class="code mono ${open === "text" ? "out" : ""}">${fence[2] === "app" ? '<span class="where">on the app server</span>' : ""}`;
      }
      return;
    }
    if (open) {
      const r = rows.get(n), here = f && f.line !== undefined && n >= f.line && n <= f.last;
      const cause = f && n === f.from_line;
      const mark = cause ? "!" : open === "text" || !r?.first ? "" : here ? "✕" : r.state === "ok" ? "✓" : r.state === "not judged" ? "?" : "✕";
      html += `<div class="${here ? "here" : cause ? "cause" : r?.state === "ok" ? "ran" : ""}${here || cause ? "" : fresh}"><span class="g">${mark}</span><span>${esc(line) || " "}</span></div>`;
      return;
    }
    const head = line.match(/^(#{1,4})\s+(.*)/);
    if (head) html += `<div class="${head[1].length === 1 ? "t1" : "t2"}${fresh}">${code(head[2])}</div>`;
    else if (/^\s*[-*]\s/.test(line)) html += `<div class="li${fresh}">${code(line.replace(/^\s*[-*]\s+/, ""))}</div>`;
    else if (line.trim()) html += `<p class="${fresh.trim()}">${code(line)}</p>`;
  });
  $("guide").innerHTML = html + (open ? "</div>" : "");
}

function drawChanges() {
  $("changes").hidden = !run.diff.length;
  $("changes").className = "plain";
  $("changes").innerHTML = `<h2>What changed in the guide</h2>${state.done.length ? `<ol>${state.done.map((d) => `<li>${esc(d.label)}</li>`).join("")}</ol>` : ""}
    <div class="diff mono">${run.diff.slice(2).map((l) => `<div class="${l[0] === "+" ? "a" : l[0] === "-" ? "d" : ""}">${esc(l) || " "}</div>`).join("")}</div>
    <div class="row"><button data-copy>Copy the guide</button><button data-copy-diff>Copy the changes</button><span id="copied" role="status"></span></div>`;
}

function drawMachines() {
  const r = state.reader;
  $("wire").innerHTML = `<div>Reader<small class="mono">203.0.113.50</small></div><span>internet<br>router 198.51.100.1</span>
    <div>Gateway<small class="mono">${esc(r.uplink)} 198.51.100.10</small><small class="mono">${esc(r.private)} set up by the guide</small></div><span>private<br>network</span>
    <div>App server<small class="mono">10.30.0.10</small></div>`;
  const line = (who, k, m) => `<tr><th scope="row">${who}</th>
    <td data-label="Internet interface"><input type="text" value="${esc(m.uplink)}" data-m="${k}.uplink" aria-label="${who}, name of the internet interface" maxlength="15" autocapitalize="off"></td>
    <td data-label="Private interface"><input type="text" value="${esc(m.private)}" data-m="${k}.private" aria-label="${who}, name of the private interface" maxlength="15" autocapitalize="off"></td>
    <td data-label="Private at the start"><select data-m="${k}.private_up" aria-label="${who}, private interface at the start"><option value="">switched off</option><option value="1"${m.private_up ? " selected" : ""}>switched on</option></select></td>
    <td data-label="Connected"><select data-m="${k}.console" aria-label="${who}, connected"><option value="">over SSH</option><option value="1"${m.console ? " selected" : ""}>at the console</option></select></td></tr>`;
  $("machines").innerHTML = `<table class="machines"><tr><th></th><th>Internet interface</th><th>Private interface</th><th>Private at the start</th><th>Connected</th></tr>
    ${line("Author", "author", state.author)}${line("Reader", "reader", state.reader)}</table>`;
}

async function copy(text) {
  let said = "Copied";
  try { await navigator.clipboard.writeText(text); } catch { said = "Copying is blocked in this browser. The text is open for you to select."; openEditor(text); }
  if ($("copied")) $("copied").textContent = said;
}

function openEditor(text) {
  $("text").value = text;
  $("edit-error").hidden = true;
  $("edit").showModal();
}

document.addEventListener("click", async (e) => {
  const b = e.target.closest("button");
  if (!b || !run) return;
  const d = b.dataset;
  if (d.fix) {
    if (e.detail > 1) return; // the second half of a double click would press the next repair unread
    const x = run.fixes[Number(d.fix)];
    b.disabled = true;
    await change({...state, guide: x.guide, done: [...state.done, {label: x.label, before: state.guide}]});
    if ($("verdict").getBoundingClientRect().top < 0) $("verdict").scrollIntoView({behavior: "smooth"});
  } else if ("undo" in d) {
    b.disabled = true;
    change({...state, guide: state.done.at(-1).before, done: state.done.slice(0, -1)});
  } else if ("copy" in d) { await copy(run.guide); b.textContent = "Copied"; setTimeout(() => { b.textContent = "Copy the guide"; }, 2500); }
  else if ("copyDiff" in d) copy(run.diff.join("\n"));
  else if (b.id === "own") openEditor(state.guide);
  else if (b.id === "reset") { await change(fresh(shipped.samples[0])); scrollTo({top: 0}); }
  else if (b.id === "use") {
    const text = $("text").value;
    if (text === state.guide) { $("edit").close(); return; }
    b.disabled = true;
    const wrong = text.trim() ? await change({...state, sample: "own", original: text, guide: text, done: []}) : "The guide is empty. Paste some text first.";
    b.disabled = false;
    if (wrong) { $("edit-error").textContent = wrong; $("edit-error").hidden = false; } else { $("edit").close(); scrollTo({top: 0}); }
  }
});

document.addEventListener("change", (e) => {
  if (e.target.id === "sample") {
    const s = shipped.samples.find((x) => x.id === e.target.value);
    if (s) change({...fresh(s), reader: state.reader, author: state.author});
  }
  const m = e.target.dataset.m;
  if (m) {
    const [who, key] = m.split("."), value = e.target.value.trim();
    change({...state, [who]: {...state[who], [key]: ["private_up", "console"].includes(key) ? Boolean(value) : value}});
  }
});

(async () => {
  try {
    shipped = await call("/api/samples");
    let kept = null;
    try { kept = JSON.parse(localStorage.getItem(KEY)); } catch { /* unreadable: start from the sample */ }
    const whole = kept && ["guide", "original", "sample"].every((k) => typeof kept[k] === "string") && Array.isArray(kept.done) && kept.reader && kept.author;
    if (whole && !(await change(kept))) return;
    await change(fresh(shipped.samples[0]));
  } catch (e) {
    $("verdict").innerHTML = "<h1>The guide could not be loaded</h1><p>Reload the page in a few seconds.</p>";
    $("error").textContent = e.message;
    $("error").hidden = false;
  }
})();
