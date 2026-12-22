const $ = (id) => document.getElementById(id);
const money = (v) => (v < 0 ? "-$" : "$") + Math.abs(Math.round(v)).toLocaleString("en-US");
const pct = (v) => (v == null ? "n/a" : (v * 100).toFixed(1) + "%");
const esc = (s) => String(s).replace(/[&<>"]/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;" })[c]);
const num = (v) => `<td class="${v < 0 ? "neg" : ""}">${money(v)}</td>`;
const table = (heads, rows) =>
  `<table><thead><tr>${heads.map((h) => `<th>${h}</th>`).join("")}</tr></thead><tbody>${rows.join("")}</tbody></table>`;
const actions = { duplicate_batch: "Exclude batch", unknown_code: "Map to", manual_accrual: "Load accrual" };
let open = null;

async function call(url, body) {
  const res = await fetch(url, body === undefined ? {} : { method: "POST", headers: { "content-type": "application/json" }, body: JSON.stringify(body) });
  if (!res.ok) throw new Error((await res.json()).detail);
  return res.json();
}

function showClose(close) {
  $("close").hidden = !close;
  if (!close) return;
  const off = close.reconciliation.filter((r) => Number(r.difference) !== 0);
  const open_ = close.exceptions;
  const status = $("status");
  status.className = off.length ? "bad" : "good";
  status.textContent = off.length
    ? `Does not tie: ${off.length} month and account lines differ from the ledger, ${money(off.reduce((s, r) => s + Math.abs(r.difference), 0))} in total.` +
      (open_.length ? "" : " All corrections are saved. Press Refresh model.")
    : "Ties to the ledger: every month and account matches.";
  $("exceptions").innerHTML = open_
    .map((e, i) => `<div class="exception"><span>${esc(e.finding)} <strong>${money(e.amount)}</strong></span>
      <button data-i="${i}">${actions[e.kind]}${e.target ? " " + esc(e.target) : ""}</button></div>`)
    .join("");
  $("exceptions").querySelectorAll("button").forEach((b) => (b.onclick = () => run(() => call("/api/fix", open_[b.dataset.i]))));
  $("last").textContent = `Last refresh ${new Date(close.refresh.finished_at).toLocaleTimeString()}: ${close.refresh.fact_rows} fact rows, ${close.refresh.unmatched_rows} source lines dropped.`;
  $("recon").querySelector("div").innerHTML = table(["Month", "Account", "Report", "Ledger", "Difference"],
    close.reconciliation.map((r) => `<tr><td>${r.month}</td><td>${r.category}</td>${num(r.report_amount)}${num(r.ledger_amount)}
      <td class="${Number(r.difference) ? "neg" : ""}">${money(r.difference)}</td></tr>`));
}

function showProjects(rows) {
  const sum = (k) => rows.reduce((s, r) => s + Number(r[k]), 0);
  $("totals").textContent = `${rows.length} projects · revenue ${money(sum("revenue"))} · cost ${money(sum("total_cost"))} · margin ${money(sum("margin"))} (${pct(sum("margin") / sum("revenue"))})`;
  $("projects").innerHTML = table(["Project", "Revenue", "Cost", "Margin", "Margin %", "Budget used", "Complete", "Cost at completion", "Forecast margin"],
    rows.map((r) => `<tr><td><a data-code="${r.project_code}">${esc(r.project_name)}</a><small>${r.project_code} · ${r.practice}</small></td>
      ${num(r.revenue)}${num(r.total_cost)}${num(r.margin)}<td>${pct(r.margin_pct)}</td><td>${pct(r.budget_used_pct)}</td>
      <td>${pct(r.percent_complete)}</td>${num(r.estimate_at_completion)}${num(r.forecast_margin)}</tr>`));
  $("projects").querySelectorAll("a").forEach((a) => (a.onclick = () => { open = a.dataset.code; run(); }));
}

async function showDetail() {
  if (!open) return ($("detail").innerHTML = "");
  const rows = await call(`/api/projects/${open}?practice=${$("practice").value}`);
  $("detail").innerHTML = `<h2>${open} by month</h2><div class="scroll">${table(["Month", "Account", "Amount", "Hours"],
    rows.map((r) => `<tr><td>${r.month_label}</td><td>${r.category}</td>${num(r.amount)}<td>${Number(r.hours) || ""}</td></tr>`))}</div>`;
}

async function run(action) {
  try {
    if (action) await action();
    const data = await call(`/api/report?practice=${$("practice").value}`);
    showClose(data.close);
    showProjects(data.projects);
    if (!data.projects.some((p) => p.project_code === open)) open = null;
    await showDetail();
  } catch (err) {
    alert(err.message);
  }
}

$("practice").onchange = () => run();
$("refresh").onclick = () => run(() => call("/api/refresh", {}));
$("reset").onclick = () => { open = null; $("practice").value = "All"; run(() => call("/api/reset", {})); };
call("/api/measures").then((m) => ($("measures").innerHTML = table(["Measure", "DAX"],
  m.map((x) => `<tr><td>${esc(x.name)}</td><td style="text-align:left"><code>${esc(x.dax)}</code></td></tr>`))));
run();
