const $ = (s) => document.querySelector(s);
const esc = (v) => String(v).replace(/[&<>"]/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;" }[c]));
const money = (c) => (c / 100).toLocaleString("en-US", { style: "currency", currency: "USD" });
const clock = (m) => `${String(Math.floor(m / 60)).padStart(2, "0")}:${String(m % 60).padStart(2, "0")}`;
const table = (head, rows) =>
  `<thead><tr>${head.map((h) => `<th>${h}</th>`).join("")}</tr></thead><tbody>${rows.map((r) => `<tr>${r.map((c) => `<td>${c}</td>`).join("")}</tr>`).join("")}</tbody>`;

async function api(path, opts) {
  $("#msg").textContent = "";
  try {
    const res = await fetch(path, opts);
    const body = await res.json();
    if (!res.ok) throw new Error(typeof body.detail === "string" ? body.detail : "Check the values entered.");
    return body;
  } catch (e) {
    $("#msg").textContent = e instanceof SyntaxError ? "The service is not ready. Try again in a moment." : e.message;
    return null;
  }
}

function draw(s) {
  if (!s) return;
  const gate = $("#gate");
  gate.textContent = !s.loaded ? "Not loaded yet" : s.released ? "Partner report released" : "Partner report held";
  gate.className = `pill ${!s.loaded ? "" : s.released ? "ok" : "held"}`;
  $("#run").textContent = s.loaded ? "Run the load again" : "Run the load";
  const gap = (v, text) => (s.loaded ? `<span class="${v ? "bad" : "good"}">${v ? (v > 0 ? "+" : "") + text : "matches"}</span>` : "waiting");
  $("#feeds").innerHTML = table(
    ["Feed", "Source rows", "Warehouse rows", "Held", "Row gap", "Source value", "Value gap"],
    s.feeds.map((f) => [
      `${esc(f.name)}<small>${esc(f.system)}</small>`, f.source_rows, f.warehouse_rows, f.held_rows,
      gap(f.row_gap, f.row_gap), money(f.source_cents), gap(f.cent_gap, money(f.cent_gap)),
    ]),
  );
  $("#checks").innerHTML = s.checks.map((c) => {
    const state = c.status === "fail" ? `<span class="bad">${c.count} found</span>` : c.status === "pass" ? '<span class="good">passes</span>' : "not run";
    let body = "";
    if (c.status === "fail") {
      const keys = Object.keys(c.rows[0]);
      body = `<p>${esc(c.cause)}</p><button data-fix="${c.key}">${esc(c.fix)}</button>
        <details><summary>Show rows</summary><div class="scroll"><table>${table(keys.map((k) => k.replace(/_/g, " ")), c.rows.map((r) => keys.map((k) => esc(r[k]))))}</table></div></details>
        <details><summary>Show fix SQL</summary><pre>${esc(c.fix_sql)}</pre></details>`;
    }
    return `<div class="check ${c.status}" data-check="${c.key}"><strong>${esc(c.title)}</strong>: ${state}${body}
      <details><summary>Show check SQL</summary><pre>${esc(c.sql)}</pre></details></div>`;
  }).join("");
  $("#history").innerHTML = s.history.map((h) => `<li>${esc(h)}</li>`).join("");
}

async function drawReport() {
  const r = await api("/api/report");
  if (!r) return;
  if (!r.released) {
    $("#reportBody").innerHTML = '<p><span class="pill held">Held</span></p><p>No figures are shown until every load check passes on the first tab.</p>';
    return;
  }
  $("#reportBody").innerHTML = `<p><span class="pill ok">Released</span></p>
    <div class="scroll"><table>${table(["Property", "Transactions", "Players", "Deposits", "Play funding", "Withdrawals"],
      r.rows.map((x) => [esc(x.property), x.transactions, x.players, money(x.deposit_cents), money(x.play_cents), money(x.withdrawal_cents)]))}</table></div>
    <p>${r.held_rows} transactions worth ${money(r.held_cents)} are held for review and are not in these totals.</p>
    <p><a href="/api/report.csv">Download CSV</a></p>
    <details><summary>Show report SQL</summary><pre>${esc(r.sql)}</pre></details>`;
}

async function drill() {
  const [h, m] = ($("#when").value || "14:40").split(":").map(Number);
  const intervals = {};
  document.querySelectorAll("[data-interval]").forEach((i) => { intervals[i.dataset.interval] = Math.round(Number(i.value)); });
  const rows = await api("/api/drill", { method: "POST", headers: { "content-type": "application/json" }, body: JSON.stringify({ minute: h * 60 + m, intervals }) });
  if (!rows) return;
  const mark = (ok) => (ok ? '<span class="good">meets</span>' : '<span class="bad">misses</span>');
  $("#drillTable").innerHTML = table(
    ["Database", "Copy every (min)", "Recover to", "Lost this time", "Worst case / target", "Restore / target"],
    rows.map((d) => [
      `${esc(d.name)}<small>${esc(d.system)}: ${esc(d.method)}</small>`,
      `<input type="number" min="1" max="1440" value="${d.interval}" data-interval="${d.key}" aria-label="${esc(d.name)} copy interval in minutes">`,
      clock(d.recover_to), `${d.lost} min`,
      `${d.worst_lost} / ${d.rpo} min ${mark(d.rpo_met)}`, `${d.restore} / ${d.rto} min ${mark(d.rto_met)}`,
    ]),
  );
}

document.querySelectorAll("nav button").forEach((b) => b.addEventListener("click", () => {
  document.querySelectorAll("nav button").forEach((x) => x.classList.toggle("on", x === b));
  document.querySelectorAll("main section").forEach((s) => { s.hidden = s.id !== b.dataset.tab; });
  $("#msg").textContent = "";
  if (b.dataset.tab === "report") drawReport();
  if (b.dataset.tab === "recovery" && !$("#drillTable").innerHTML) drill();
}));
$("#run").addEventListener("click", async () => draw(await api("/api/load", { method: "POST" })));
$("#reset").addEventListener("click", async () => draw(await api("/api/reset", { method: "POST" })));
$("#checks").addEventListener("click", async (e) => {
  const key = e.target.dataset.fix;
  if (key) draw(await api(`/api/fix/${key}`, { method: "POST" }));
});
$("#drill").addEventListener("click", drill);
api("/api/state").then(draw);
