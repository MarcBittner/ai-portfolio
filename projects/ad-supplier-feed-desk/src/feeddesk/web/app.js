const $ = (id) => document.getElementById(id);
const esc = (v) => String(v ?? "").replace(/[&<>"]/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;" })[c]);
const money = (v) => Number(v).toLocaleString("en-US", { minimumFractionDigits: 2, maximumFractionDigits: 2 });
const label = { loaded: "Loaded", held: "Held", late: "Late" };
let board;
let selected = "paid_social";

async function call(path, method = "GET") {
  const res = await fetch(path, { method });
  const body = await res.json();
  if (!res.ok) throw new Error(body.detail || res.statusText);
  return body;
}

const table = (head, rows) =>
  `<thead><tr>${head.map((h) => `<th>${esc(h)}</th>`).join("")}</tr></thead><tbody>${rows.join("")}</tbody>`;

function renderFeeds() {
  $("feeds").innerHTML = table(["Supplier", "Status", "Why", "Due", "Arrived", "Rows in file", "In warehouse"],
    board.feeds.map((f) => `<tr class="feed ${f.supplier === selected ? "on" : ""}" data-id="${f.supplier}">
      <td><button data-id="${f.supplier}">${esc(f.name)}</button></td>
      <td><span class="tag ${f.status}">${label[f.status]}</span></td><td class="wrap">${esc(f.reason)}</td>
      <td>${esc(f.due)}</td><td>${esc(f.arrived ?? "not yet")}</td><td>${f.file_rows}</td><td>${f.warehouse_rows}</td></tr>`));
  const count = (s) => board.feeds.filter((f) => f.status === s).length;
  $("summary").innerHTML = `<b>${count("loaded")} loaded, ${count("held")} held, ${count("late")} late</b> of ${board.feeds.length} feeds.`;
}

function renderDetail(message = "") {
  const f = board.feeds.find((x) => x.supplier === selected);
  const buttons = [];
  if (f.status === "late") buttons.push(`<button class="primary" data-act="receive">Receive the late file</button>`);
  if (f.suggested_fix) buttons.push(`<button class="primary" data-act="fix">Apply fix and rerun: ${esc(f.suggested_fix_label)}</button>`);
  if (f.status !== "late") buttons.push(`<button data-act="rerun">Rerun the load</button>`);
  if (f.status !== "loaded" || f.fixes.length) buttons.push(`<button data-act="note">Draft note to supplier</button>`);
  const checks = f.checks.map((c) => {
    const keys = c.rows.length ? Object.keys(c.rows[0]) : [];
    const found = c.passed ? "" : `<div class="scroll"><table>${table(keys.map((k) => k.replaceAll("_", " ")),
      c.rows.map((r) => `<tr>${keys.map((k) => `<td>${esc(r[k])}</td>`).join("")}</tr>`))}</table></div>`;
    return `<h3><span class="tag ${c.passed ? "pass" : "fail"}">${c.passed ? "Pass" : "Fail"}</span> ${esc(c.label)}</h3>
      ${found}<details><summary>Show the check</summary><pre>${esc(c.sql)}</pre></details>`;
  }).join("");
  $("detail").innerHTML = `<h2>${esc(f.name)}: <span class="tag ${f.status}">${label[f.status]}</span></h2>
    <p>${esc(f.reason)}</p>
    ${f.fixes.length ? `<p class="muted">Fix applied: ${f.fixes.map(esc).join("; ")}.</p>` : ""}
    ${f.cleaned ? `<p class="muted">${f.cleaned} campaign codes had stray spaces or lower case. The staging SQL cleaned them.</p>` : ""}
    <div class="actions">${buttons.join("")}</div><div id="output">${message}</div>${checks}`;
}

function render() {
  $("run-date").textContent = board.run_date;
  renderFeeds();
  renderDetail();
  $("clients").innerHTML = table(["Client", "Spend today", "Suppliers in today", "Spend, 14 days", "Clicks, 14 days"],
    board.clients.map((c) => `<tr><td>${esc(c.client)}</td><td>${money(c.spend_today)}</td>
      <td>${c.suppliers_today} of ${board.feeds.length}</td><td>${money(c.spend_14_days)}</td>
      <td>${Number(c.clicks_14_days).toLocaleString("en-US")}</td></tr>`));
  $("log").innerHTML = table(["Run", "Feed", "Result", "What happened"], board.log.map((l) =>
    `<tr><td>${l.run}</td><td>${esc(l.feed)}</td><td><span class="tag ${l.status}">${label[l.status]}</span></td><td class="wrap">${esc(l.message)}</td></tr>`));
}

async function act(name) {
  try {
    if (name === "note") {
      const { note } = await call(`api/feeds/${selected}/note`);
      $("output").innerHTML = `<pre class="note">${esc(note)}</pre><p class="muted">A draft. Nothing is sent.</p>`;
      return;
    }
    board = await call(`api/feeds/${selected}/${name}`, "POST");
    render();
    if (name === "rerun") $("output").innerHTML = `<p><b>Rerun done.</b> ${esc(board.log[0].message)}.</p>`;
  } catch (error) {
    $("output").innerHTML = `<p class="tag fail">${esc(error.message)}</p>`;
  }
}

async function showRunbook() {
  const r = await call("api/runbook");
  const list = (items) => `<ul>${items.map((i) => `<li>${esc(i)}</li>`).join("")}</ul>`;
  $("runbook").innerHTML = `<div class="card"><h2>Runbook</h2>
    <p class="muted">Written from the same definitions the pipeline runs, so it stays current.</p>
    <h3>Columns every supplier agrees to send</h3><p>${r.columns.map(esc).join(", ")}</p>
    <h3>Feeds</h3><div class="scroll"><table>${table(["Supplier", "Due by", "Placements"],
      r.feeds.map((f) => `<tr><td>${esc(f.name)}</td><td>${esc(f.due)}</td><td class="wrap">${f.placements.map(esc).join(", ")}</td></tr>`))}</table></div>
    <h3>Checks before anything loads</h3>${list(r.checks)}<h3>Approved fixes</h3>${list(r.fixes)}
    <h3>Warehouse table (BigQuery)</h3><pre>${esc(r.sql.schema)}</pre>
    <h3>Staging and cleaning</h3><pre>${esc(r.sql.stage)}</pre><h3>Load</h3><pre>${esc(r.sql.merge)}</pre></div>`;
}

function tab(name) {
  for (const t of ["desk", "runbook"]) {
    $(t).hidden = t !== name;
    $(`tab-${t}`).setAttribute("aria-selected", t === name);
  }
  if (name === "runbook") showRunbook();
}

$("tab-desk").onclick = () => tab("desk");
$("tab-runbook").onclick = () => tab("runbook");
$("reset").onclick = async () => { selected = "paid_social"; board = await call("api/reset", "POST"); render(); };
$("feeds").onclick = (e) => {
  const row = e.target.closest("[data-id]");
  if (row) { selected = row.dataset.id; renderFeeds(); renderDetail(); }
};
$("detail").onclick = (e) => { if (e.target.dataset.act) act(e.target.dataset.act); };
call("api/board").then((b) => { board = b; render(); });
