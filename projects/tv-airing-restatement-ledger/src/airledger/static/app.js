const KEEP = "airing-ledger";
const $ = (s) => document.querySelector(s);
const esc = (v) => String(v).replace(/[&<>"']/g, (c) => `&#${c.charCodeAt(0)};`);
const money = (cents, sign = false) => {
  const text = (Math.abs(cents) / 100).toLocaleString("en-US", {
    style: "currency", currency: "USD", minimumFractionDigits: cents % 100 ? 2 : 0, maximumFractionDigits: 2,
  });
  return (cents < 0 ? "\u2212" : sign && cents > 0 ? "+" : "") + text;
};
const count = (n, one, many = `${one}s`) => `${n} ${n === 1 ? one : many}`;

const EXAMPLES = {
  log: { kind: "log", station: "KJT9", date: "2026-10-28", revision: 2, spots: [["07:20:10", "LARK15B"]] },
  line: { kind: "line", line: "L-302", name: "Evening", revision: 2, station: "KJT9", creative: "LARK30A", first: "2026-10-29", last: "2026-11-01", from: "17:00", to: "23:00", rate: 425, spots: 4 },
  detection: { kind: "detection", id: "d-900", station: "KJT9", at: "2026-10-28T14:20:12Z", creative: "LARK15B" },
  station: { kind: "station", station: "KJT9", revision: 2, tz: "America/Denver" },
};

let view = null;
let base = null;
let trial = null;
let note = null;
let message = null;
let open = new Set();
let busy = false;
let lost = "";

function kept() {
  try { return JSON.parse(localStorage.getItem(KEEP)) || {}; } catch { return {}; }
}
function keep() {
  try {
    localStorage.setItem(KEEP, JSON.stringify({ id: view.id, started: view.started, steps: view.history, base }));
  } catch { /* A full or closed storage only costs the rebuild after a sleep. */ }
}

async function ask(path, body) {
  let r;
  try {
    r = await fetch(path, body ? { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify(body) } : {});
  } catch {
    throw new Error("The server did not answer. Try again in a few seconds.");
  }
  const data = await r.json().catch(() => ({}));
  if (!r.ok) throw Object.assign(new Error(data.detail || `The server answered ${r.status}. Try again.`), { status: r.status });
  return data;
}

async function rebuild() {
  const { started = "sample", steps = [], base: last = null } = kept();
  try {
    view = await ask("/api/workspaces", { started, steps });
  } catch (e) {
    if (!e.status) throw e;
    view = await ask("/api/workspaces", { started: "sample", steps: [] });
    lost = "Your earlier steps could not be repeated. This is a new copy of the sample.";
  }
  base = view.reports.some((r) => r.version === last) ? last : null;
}

/* Calls the workspace. If the server slept and lost it, rebuilds it from this browser's steps and calls again. */
async function call(tail, body) {
  if (!view) await rebuild();
  const at = () => `/api/workspaces/${view.id}${tail}${base ? `?base=${base}` : ""}`;
  try {
    return await ask(at(), body);
  } catch (e) {
    if (e.status !== 404) throw e;
    await rebuild();
    return ask(at(), body);
  }
}

async function run(work, onFault) {
  if (busy) return;
  busy = true;
  document.body.classList.add("busy");
  $("#problem").hidden = true;
  try {
    await work();
  } catch (e) {
    if (onFault) onFault(e.message);
    else {
      $("#problem").textContent = e.message;
      $("#problem").hidden = false;
      $("#problem").scrollIntoView({ block: "nearest" });
    }
  }
  busy = false;
  document.body.classList.remove("busy");
  if (view) { keep(); draw(); }
  if (lost) {
    $("#problem").textContent = lost;
    $("#problem").hidden = false;
    lost = "";
  }
}

function moveText(m) {
  const [a, b] = m.spots;
  const [ra, rb] = m.rate;
  const parts = [];
  if (a !== b) parts.push(`${a} → ${count(b, "spot")}`);
  if (ra !== rb && a && b) parts.push(`rate ${money(ra)} → ${money(rb)}`);
  return `<li><b>${esc(m.line)}</b> ${parts.join(", ")} <span class="num">${money(m.cents, true)}</span></li>`;
}

function figures() {
  const b = view.base;
  const gap = b ? view.now.cents - b.cents : 0;
  const off = view.shortcut - view.now.cents;
  return `<section class="figures">
    ${b ? `<div><h2>Version ${b.version}, sent ${esc(b.sent)}</h2><p class="big">${money(b.cents)}</p><p>${count(b.spots, "spot")}. ${
      view.base_recomputed ? "Rebuilt from the message log: same amounts." : "Rebuilt from the message log: different amounts."}</p></div>`
      : `<div><h2>No report sent yet</h2><p class="big">$0</p><p>File messages, then send version 1.</p></div>`}
    <div class="now"><h2>Ledger now</h2><p class="big">${money(view.now.cents)}</p><p>${count(view.now.spots, "spot")}. ${
      b ? gap ? `${money(gap, true)} against version ${b.version}.` : `Same total as version ${b.version}.` : ""}</p></div>
    <div class="other"><h2>If the last file simply overwrote the others</h2><p class="big">${money(view.shortcut)}</p><p>${
      off ? `${money(Math.abs(off))} too ${off > 0 ? "high" : "low"}.` : "Same as the ledger so far."}</p></div>
  </section>`;
}

function verdict() {
  const n = view.reports.length + 1;
  const resting = view.holds.reduce((t, h) => t + h.cents, 0);
  let kind = "go", head = `Version ${n} may go out`, text = "<p>Each ordered station day has one agreed log, and no contradiction is open.</p>";
  if (!view.lines.length) {
    [kind, head, text] = ["wait", "Nothing to report on", "<p>File a station, an order and a log.</p>"];
  } else if (view.holds.length) {
    kind = "hold";
    head = `Hold version ${n}`;
    text = `<ul>${view.holds.slice(0, 5).map((h) => `<li>${esc(h.text)}</li>`).join("")}${
      view.holds.length > 5 ? `<li>And ${view.holds.length - 5} more.</li>` : ""}</ul>${
      resting ? `<p>${money(resting)} of the ledger is not settled.</p>` : ""}`;
  } else if (view.current) {
    [kind, head, text] = ["done", `Version ${n - 1} is current`, "<p>It matches the ledger. There is nothing new to send.</p>"];
  }
  const q = view.queue;
  const coming = q.next ? `<div class="card next"><h2>Next message in the queue</h2>
      <p><b>${esc(q.next.title)}</b></p><p>${esc(q.next.hint)}</p>
      <button data-do="next">Deliver next message</button> <span class="soft">${q.left} left</span></div>`
    : `<div class="card next"><h2>The queue is empty</h2><p>${view.started === "sample"
      ? "All sample messages are in. File one of your own below, or reset." : "File your own messages below."}</p>
      <button class="quiet" data-do="own">Go to your own messages</button></div>`;
  const last = q.place ? view.steps[view.steps.length - 1] : null;
  const effect = last ? `<p class="effect" role="status"><b>Last message:</b> ${esc(last.result)} Ledger ${money(last.cents, true)}, overwrite <span class="${
    last.shortcut === last.cents ? "" : "wrong"}">${money(last.shortcut, true)}</span>.</p>` : "";
  return `<section class="pair">
    <div class="card ${kind}"><h2>${head}</h2>${text}
      <button data-do="send"${kind === "go" ? "" : ' class="quiet"'}>Send corrected report</button>
      ${message ? `<p role="status"><b>${esc(message)}</b></p>` : ""}</div>${coming.replace(/<\/div>$/, () => `${effect}</div>`)}</section>`;
}

function bridge() {
  if (!view.base) return "";
  const rows = view.steps.map((s, i) => `<tr${i === view.steps.length - 1 ? ' class="latest"' : ""}>
      <td class="soft">${esc(s.received)}</td><td>${esc(s.title)}</td>
      <td>${esc(s.result)}${s.moves.length ? `<ul>${s.moves.map(moveText).join("")}</ul>` : ""}
        ${s.held.map((t) => `<p class="held">Hold: ${esc(t)}</p>`).join("")}
        ${s.cleared.map((t) => `<p class="cleared">Hold cleared: ${esc(t)}</p>`).join("")}</td>
      <td class="num" data-name="Ledger">${money(s.cents, true)}</td>
      <td class="num ${s.shortcut === s.cents ? "soft" : "wrong"}" data-name="Overwrite">${money(s.shortcut, true)}</td></tr>`).join("");
  const others = view.steps.reduce((t, s) => t + s.shortcut, 0);
  const pick = view.reports.length > 1 ? `<label>Compare with <select id="base">${view.reports.map((r) =>
    `<option value="${r.version}"${r.version === view.base.version ? " selected" : ""}>Version ${r.version}, ${money(r.cents)}</option>`).join("")}</select></label>` : "";
  return `<section><div class="head"><h2>What each message changed since version ${view.base.version}</h2>${pick}</div>
    ${view.steps.length ? `<div class="scroll"><table class="bridge"><thead><tr><th>Received</th><th>Message</th><th>What the ledger did</th><th class="num">Ledger</th><th class="num">Overwrite</th></tr></thead>
    <tbody>${rows}</tbody><tfoot><tr><td></td><td>All together</td><td></td><td class="num" data-name="Ledger">${money(view.now.cents - view.base.cents, true)}</td><td class="num" data-name="Overwrite">${money(others, true)}</td></tr></tfoot></table></div>
    <div class="row"><button class="quiet" data-do="note">Draft the note to the client</button></div>` : "<p>No message has come in since this version.</p>"}
    ${note ? `<div class="note" role="status"><p class="soft"><b>${note.source === "model" ? "Written by a language model." : "Written from a fixed template."}</b> ${esc(note.why)} Nothing is sent.</p><pre>${esc(note.text)}</pre></div>` : ""}
  </section>`;
}

function replayed() {
  if (!view.counts.deliveries) return "";
  let result = "";
  if (trial) {
    const theirs = trial.shortcut;
    const most = Math.max(...theirs.map((t) => t.orders));
    const right = theirs.find((t) => t.cents === view.now.cents)?.orders || 0;
    const ours = trial.ledger;
    const low = theirs[0].cents;
    const span = theirs[theirs.length - 1].cents - low || 1;
    result = `<div class="trial" role="status">
      <div><h3>This ledger</h3><p class="big">${count(ours.length, "result")}</p><p>${ours.length === 1 && ours[0].same
        ? `${money(ours[0].cents)} in all ${trial.orders} orders, with the same airings on the same order lines.` : "The orders do not agree. This is a fault in the ledger."}</p></div>
      <div class="other"><h3>Last file overwrites</h3><p class="big">${count(theirs.length, "different total")}</p>
        <p>From ${money(low)} to ${money(theirs[theirs.length - 1].cents)}. ${right} of ${trial.orders} orders gave the ledger's total.</p>
        <div class="bars" role="img" aria-label="How often each total came out">${theirs.map((t) =>
          `<i style="left:${(t.cents - low) / span * 98}%;height:${t.orders / most * 100}%" title="${money(t.cents)}: ${count(t.orders, "order")}"${t.cents === view.now.cents ? ' class="right"' : ""}></i>`).join("")}</div>
        <p class="soft">Each bar is one total. Its height is how many orders ended there. Blue is the ledger's total.</p></div></div>`;
  }
  return `<section><h2>Does the arrival order matter?</h2>
    <p>Queues repeat and reorder messages. This files the same ${count(view.counts.deliveries, "delivery", "deliveries")} again in 100 shuffled orders, one in ten of them twice.</p>
    <button data-do="replay" class="${trial ? "quiet" : ""}">Replay in 100 orders</button>${result}</section>`;
}

const PROOF = { both: "Log and detector", "log only": "Log only", "no log yet": "Detector only, log missing", "not in log": "Detector only, not in the log" };

function airingRows(rows) {
  return `<div class="scroll"><table class="inner"><thead><tr><th>Broadcast day</th><th>Time</th><th>Evidence</th><th class="num">Paid</th></tr></thead><tbody>${rows.map((a) =>
    `<tr><td>${esc(a.day)}</td><td>${esc(a.time)}${a.seen && a.seen !== a.time ? ` <span class="soft">heard ${esc(a.seen)}</span>` : ""}</td><td>${PROOF[a.proof]}</td><td class="num">${money(a.cents)}</td></tr>`).join("")
    || '<tr><td colspan="4">No airing yet.</td></tr>'}</tbody></table></div>`;
}

function lines() {
  if (!view.lines.length) return "";
  const rows = view.lines.map((l) => {
    const was = l.sent ? l.sent.cents : 0;
    const shown = open.has(l.line);
    return `<tr><td><button class="link" data-line="${esc(l.line)}" aria-expanded="${shown}">${esc(l.line)}</button> ${esc(l.name)}</td>
      <td data-name="Station">${esc(l.station)}</td><td data-name="Window">${esc(l.from)} to ${esc(l.to)}</td><td class="num" data-name="Rate">${money(l.rate)}</td><td class="num" data-name="Ordered">${l.ordered}</td>
      <td class="num" data-name="Aired">${l.spots}${l.unlogged ? ` <span class="soft">(${l.unlogged} not logged)</span>` : ""}</td><td class="num" data-name="Spend">${money(l.cents)}</td>
      <td class="num" data-name="Since sent">${view.base && l.cents !== was ? money(l.cents - was, true) : "$0"}</td></tr>
      ${shown ? `<tr class="open"><td colspan="8">${airingRows(view.airings.filter((a) => a.line === l.line))}</td></tr>` : ""}`;
  }).join("");
  return `<section><h2>Order lines</h2><p>Press a line to see its airings. 25:30 is half past one at night: a broadcast day runs from 06:00 to 30:00.</p>
    <div class="scroll"><table class="lines"><thead><tr><th>Line</th><th>Station</th><th>Window</th><th class="num">Rate</th><th class="num">Ordered</th><th class="num">Aired</th><th class="num">Spend</th><th class="num">Since sent</th></tr></thead><tbody>${rows}</tbody></table></div></section>`;
}

function leftovers() {
  const list = (items) => `<ul>${items.slice(0, 20).join("")}${items.length > 20 ? `<li>And ${items.length - 20} more.</li>` : ""}</ul>`;
  const asks = view.questions.length ? `<div><h2>To ask the stations</h2>${list(view.questions.map((q) => `<li>${esc(q)}</li>`))}</div>` : "";
  const refused = view.refused.length ? `<div><h2>Messages that could not be read</h2>${list(view.refused.map((r) =>
    `<li>${esc(r.reason)}. <span class="soft">${esc(r.received)}</span><br><code>${esc(r.text)}</code></li>`))}</div>` : "";
  return asks || refused ? `<section class="pair">${asks}${refused}</section>` : "";
}

function draw() {
  const focused = document.activeElement?.dataset;
  const where = focused?.do ? `[data-do="${focused.do}"]` : focused?.line ? `[data-line="${CSS.escape(focused.line)}"]` : null;
  $("#app").innerHTML = `<p class="campaign">${esc(view.campaign)}${view.started === "sample" ? " (invented sample)" : ""}</p>` + figures() + verdict() + bridge() + replayed() + lines() + leftovers();
  if (where) $(where)?.focus({ preventScroll: true });
}

function changed(v) {
  view = v;
  trial = note = message = null;
}

const DO = {
  next: () => run(async () => changed(await call("/next", { next: view.queue.place }))),
  send: () => run(async () => {
    const before = view.base?.version;
    if (before) base = before;
    const n = view.reports.length + 1;
    changed(await call("/reports", { seq: view.seq }));
    message = `Version ${n} is sent.`;
  }, (text) => { message = `Not sent. ${text}`; }),
  replay: () => run(async () => { trial = await call("/replay", { orders: 100 }); }),
  note: () => run(async () => { note = await call("/note", {}); }),
  own: () => $("#paste").focus(),
};

document.addEventListener("click", (e) => {
  const b = e.target.closest("button");
  if (!b) return;
  if (b.dataset.do) DO[b.dataset.do]();
  if (b.dataset.line) {
    open.has(b.dataset.line) ? open.delete(b.dataset.line) : open.add(b.dataset.line);
    draw();
  }
  if (b.dataset.example) {
    const box = $("#paste");
    box.value = `${box.value.trimEnd()}${box.value.trim() ? "\n" : ""}${JSON.stringify(EXAMPLES[b.dataset.example])}`;
    box.focus();
  }
});
document.addEventListener("change", (e) => {
  if (e.target.id !== "base") return;
  base = Number(e.target.value);
  run(async () => changed(await call("")));
});

const restart = (started) => run(async () => {
  const fresh = await ask("/api/workspaces", { started, steps: [] });
  base = null;
  open = new Set();
  changed(fresh);
  $("#outcome").textContent = "";
});
$("#reset").onclick = () => { $("#paste").value = ""; restart("sample"); };
$("#empty").onclick = () => restart("empty").then(() => {
  if (view.started === "empty") $("#outcome").innerHTML = "<p>The sample is gone. File a station, an order and a log to start.</p>";
});
$("#file").onclick = () => {
  const show = (html) => { $("#outcome").innerHTML = html; };
  if (!$("#paste").value.trim()) return show("<p>Paste at least one message, or add an example.</p>");
  return run(async () => {
    const { outcome, view: next } = await call("/messages", { paste: $("#paste").value });
    changed(next);
    show(`<p><b>${count(outcome.filed, "message")} filed.</b> The ledger now says ${money(next.now.cents)}. ${
      next.holds.length ? esc(next.holds[0].text) : "Nothing is on hold."}</p>${outcome.refused.length
      ? `<p>${count(outcome.refused.length, "line")} could not be read:</p><ul>${outcome.refused.slice(0, 20).map((r) => `<li>Line ${r.row}: ${esc(r.reason)}</li>`).join("")}</ul>` : ""}`);
  }, (text) => show(`<p class="problem">${esc(text)}</p>`));
};
$("#query").addEventListener("toggle", async () => {
  if (!$("#query").open) return;
  try {
    const r = await fetch("/api/query");
    if (!r.ok) throw new Error();
    $("#sql").textContent = await r.text();
  } catch { $("#sql").textContent = "The server did not answer. Close and open this again."; }
});

run(async () => {
  const old = kept();
  base = old.base || null;
  if (old.id) {
    view = { id: old.id };
    view = await call("");
  } else await rebuild();
}, (text) => {
  view = null;
  $("#app").innerHTML = `<p class="problem">${esc(text)}</p><button onclick="location.reload()">Try again</button>`;
});
