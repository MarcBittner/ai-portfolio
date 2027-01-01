const $ = (id) => document.getElementById(id);
const money = (x) => (x < 0 ? "-$" : "$") + Math.abs(Math.round(x)).toLocaleString("en-US");
const about = (x) => money(Math.round(x / 100) * 100);
const count = (x) => Math.round(x).toLocaleString("en-US");
const esc = (s) => String(s).replace(/[&<>"]/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;" }[c]));
const NAMES = { spent: "money spent", claimed: "new customers the platform claims", added: "new customers really added", cost: "cost for each", payback: "months to pay back" };
const STEPS = [
  "Step 1 of 4: press \"Check the numbers and show the plan\".",
  "Step 2 of 4: look at the orders counted twice, then press \"Count each order once\".",
  "Step 3 of 4: drag the \"Dollars moved\" slider and watch profit and cash.",
  "Step 4 of 4: press any figure in the table to see where it comes from.",
];

let plan = null, settled = false, move = null, step = 0, asked = 0;

async function get(path) {
  const res = await fetch(path);
  const body = await res.json();
  if (!res.ok) throw new Error(typeof body.detail === "string" ? body.detail : "That request was not accepted.");
  return body;
}

function fail(error) {
  $("error").textContent = "Something went wrong: " + error.message + " Press the button again.";
  $("error").hidden = false;
}

function tour(n) {
  if (n < step) return;
  step = n;
  $("tour-text").textContent = STEPS[n];
}

async function check() {
  $("error").hidden = true;
  $("check").disabled = true;
  try {
    plan = await get(`/api/plan?settled=${settled}`);
    const d = plan.default_move;
    fillPickers(d.frm, d.to);
    $("dollars").value = d.dollars;
    drawPlan();
    $("result").hidden = false;
    await moved(d.dollars);
    $("check").textContent = "The plan is below";
    tour(1);
    $("finding").scrollIntoView({ behavior: "smooth", block: "start" });
  } catch (error) {
    $("check").disabled = false;
    fail(error);
  }
}

function drawPlan() {
  drawFinding();
  const rows = plan.rows.map((r) => {
    const fig = (name, html) => `<button type="button" class="fig" data-row="${r.key}" data-figure="${name}">${html}</button>`;
    const claimed = r.claimed !== r.claimed_corrected
      ? `<s>${count(r.claimed)}</s> <b>${count(r.claimed_corrected)}</b><small>counted twice, corrected</small>` : count(r.claimed);
    let added, cost, payback;
    if (!r.tested) {
      added = `not counted<small>${esc(r.why_untested)}</small>`;
      cost = `${money(r.cost_claimed)} claimed<small>no added cost without a test</small>`;
      payback = "no figure without a test";
    } else {
      const range = `${count(r.added.low)} to ${count(r.added.high)}`;
      added = r.shown ? `<b>${count(r.added.point)}</b><small>${range}</small>` : `not shown to add anything<small>range ${range}</small>`;
      cost = `${money(r.cost_claimed)} claimed<br>` + (r.shown ? `<b>${money(r.cost_added)} added</b>` : "<small>no added cost can be given</small>");
      payback = r.shown ? esc(r.payback) : "not shown to pay back";
    }
    return `<tr><td><b>${r.brand}</b><br>${r.channel}</td><td data-label="Spent">${fig("spent", money(r.spent))}</td>
      <td data-label="Platform claims">${fig("claimed", claimed)}</td><td data-label="Ads really added">${fig("added", added)}</td>
      <td data-label="Cost for each">${fig("cost", cost)}</td><td data-label="Paid back in">${fig("payback", payback)}</td></tr>`;
  });
  document.querySelector("#plan tbody").innerHTML = rows.join("");
  const weeks = plan.rows.find((r) => r.tested).weeks;
  $("weeks-off").textContent = weeks.off;
  $("weeks-more").textContent = weeks.more;
  const w = plan.weeks, c = plan.coverage;
  $("count").textContent = `On ${w.weeks} made-up weeks, ${w.planted} with a planted fault, these checks caught and named ${w.caught}, missed ${w.missed} and raised ${w.false_alarms} false alarms. In ${c.tried} made-up region tests the 95% range held the true answer ${c.held} times.`;
  const words = (k) => (k ? k.replaceAll("_", " ") : "nothing");
  $("count-table").innerHTML = "<table><tr><th>Week</th><th>Planted</th><th>Found</th><th>Outcome</th></tr>" +
    w.table.map((t) => `<tr><td>${t.week}</td><td>${words(t.planted)}</td><td>${t.found.map(words).join(", ") || "nothing"}</td><td>${t.outcome}</td></tr>`).join("") + "</table>";
}

function drawFinding() {
  const f = plan.finding, box = $("finding");
  box.hidden = !f;
  if (!f) return;
  box.classList.toggle("open", !settled);
  const examples = f.examples.map((e) => `<div class="example"><b>Order ${esc(e.order)}</b>` +
    e.copies.map((c) => `<div><b>${c.source === "browser" ? "Browser copy" : "Server copy"}</b>, ${esc(c.time)}<br>event name: ${esc(c.event_name)}<br>event id: <span class="${c.event_id === "missing" ? "warn" : ""}">${esc(c.event_id)}</span></div>`).join("") + "</div>").join("");
  box.innerHTML = `<h2>${settled ? "Settled: each order counted once" : "Hold the report: orders counted twice"}</h2>
    <p>The ad platform for <b>${esc(f.name)}</b> counted <b>${count(f.orders)} orders twice</b>, starting <b>${esc(f.began_words)}</b>.
    Each purchase reaches it from the shopper's browser and again from the shop's server. It merges the two only when the event name and the event id match, and from that day the browser copy has no id.</p>
    <div class="examples">${examples}</div>
    ${settled ? "<p class=\"note\">The table keeps the platform's own number, struck through. The shop release still needs its id put back.</p>"
      : "<button type=\"button\" id=\"settle\" class=\"primary\">Count each order once</button>"}`;
  if (!settled) $("settle").onclick = async () => {
    try {
      settled = true;
      plan = await get("/api/plan?settled=true");
      drawPlan();
      await moved(+$("dollars").value);
      tour(2);
      $("say").scrollIntoView({ behavior: "smooth", block: "start" });
    } catch (error) {
      settled = false;
      fail(error);
    }
  };
}

function fillPickers(from, to) {
  for (const [id, chosen] of [["from", from], ["to", to]]) {
    $(id).innerHTML = plan.rows.map((r) =>
      `<option value="${r.key}" ${r.tested ? "" : "disabled"}>${r.brand}, ${r.channel.toLowerCase()}${r.tested ? "" : " (no test: keeps its money)"}</option>`).join("");
    $(id).value = chosen;
  }
}

async function moved(dollars) {
  const ticket = ++asked;
  for (const [id, other] of [["from", "to"], ["to", "from"]]) {
    for (const option of $(id).options) option.disabled = option.value === $(other).value || !plan.rows.find((r) => r.key === option.value).tested;
  }
  const query = new URLSearchParams({ frm: $("from").value, to: $("to").value, dollars, settled });
  let next;
  try {
    next = await get(`/api/move?${query}`);
  } catch (error) {
    if (ticket !== asked) return;
    move = null;
    $("limit").textContent = error.message;
    $("dollars").disabled = true;
    for (const id of ["year", "year-range", "gap", "gap-when", "chart", "chart-table", "dollars-out"]) $(id).textContent = "";
    $("sentence").textContent = "This move has no forecast: " + error.message;
    return;
  }
  if (ticket !== asked) return;
  move = next;
  $("dollars").disabled = false;
  $("dollars").max = Math.floor(move.limit);
  $("dollars").step = move.limit % 1000 ? 500 : 1000;
  $("dollars").value = move.dollars;
  $("dollars-out").textContent = money(move.dollars);
  $("limit").textContent = move.limit_reason;
  $("year").textContent = about(move.year.point);
  $("year-range").textContent = move.dollars ? move.year_words : "no money is moved yet";
  $("gap").textContent = move.cash_gap < 0 ? about(-move.cash_gap) : "none";
  $("gap-when").textContent = move.cash_gap < 0 ? `at its worst, in month ${move.cash_gap_month}` : (move.dollars ? "the move is ahead from month 1" : "no money is moved yet");
  $("sentence").textContent = move.sentence || "Not ready to send: settle the orders counted twice first.";
  $("sentence").classList.toggle("warn", !move.sentence);
  drawChart();
}

function drawChart() {
  if (!move) return;
  const box = $("chart"), width = Math.max(box.clientWidth, 260), height = 250;
  const left = 58, right = 10, top = 10, bottom = 28, n = move.now.length;
  const all = [...move.now, ...move.after, ...move.after_low, ...move.after_high, 0];
  const min = Math.min(...all), max = Math.max(...all), span = max - min || 1;
  const x = (i) => left + (i * (width - left - right)) / (n - 1);
  const y = (v) => top + ((max - v) * (height - top - bottom)) / span;
  const path = (values) => values.map((v, i) => `${i ? "L" : "M"}${x(i).toFixed(1)} ${y(v).toFixed(1)}`).join("");
  const band = path(move.after_high) + move.after_low.map((v, i) => [i, v]).reverse().map(([i, v]) => `L${x(i).toFixed(1)} ${y(v).toFixed(1)}`).join("") + "Z";
  const raw = span / 4, unit = 10 ** Math.floor(Math.log10(raw));
  const tick = [1, 2, 5, 10].map((m) => m * unit).find((t) => t >= raw);
  let grid = "";
  for (let v = Math.ceil(min / tick) * tick; v <= max; v += tick) {
    grid += `<line x1="${left}" x2="${width - right}" y1="${y(v)}" y2="${y(v)}" stroke="${v === 0 ? "#52514e" : "#e1e0d9"}"/><text x="${left - 6}" y="${y(v) + 4}" text-anchor="end">${v < 0 ? "-" : ""}$${Math.abs(v / 1000)}k</text>`;
  }
  const months = move.now.map((_, i) => (i % 2 === 0 || width > 520 ? `<text x="${x(i)}" y="${height - 12}" text-anchor="middle">${i + 1}</text>` : "")).join("");
  box.innerHTML = `<svg viewBox="0 0 ${width} ${height}" role="img" aria-label="Profit by month, as now and after the move">${grid}${months}
    <text x="${width - right}" y="${height}" text-anchor="end">month</text>
    <path d="${band}" fill="rgba(42,120,214,.18)"/>
    <path d="${path(move.now)}" fill="none" stroke="#898781" stroke-width="2"/>
    <path d="${path(move.after)}" fill="none" stroke="#2a78d6" stroke-width="2"/>
    <line id="cross" y1="${top}" y2="${height - bottom}" stroke="#898781" visibility="hidden"/></svg><div id="tip" hidden></div>`;
  const svg = box.querySelector("svg"), tip = $("tip"), cross = box.querySelector("#cross");
  svg.onpointermove = (event) => {
    const at = ((event.clientX - svg.getBoundingClientRect().left) * width) / svg.getBoundingClientRect().width;
    const i = Math.max(0, Math.min(n - 1, Math.round(((at - left) / (width - left - right)) * (n - 1))));
    cross.setAttribute("x1", x(i)); cross.setAttribute("x2", x(i)); cross.setAttribute("visibility", "visible");
    tip.hidden = false;
    tip.innerHTML = `Month ${i + 1}<br>As now: ${about(move.now[i])}<br>After: ${about(move.after[i])}<br>Range: ${about(move.after_low[i])} to ${about(move.after_high[i])}`;
    tip.style.left = `${x(i) > width / 2 ? x(i) - tip.offsetWidth - 8 : x(i) + 8}px`;
  };
  svg.onpointerleave = () => { tip.hidden = true; cross.setAttribute("visibility", "hidden"); };
  $("chart-table").innerHTML = "<table><tr><th>Month</th><th>As now</th><th>After the move</th><th>Range after</th></tr>" +
    move.now.map((v, i) => `<tr><td>${i + 1}</td><td>${about(v)}</td><td>${about(move.after[i])}</td><td>${about(move.after_low[i])} to ${about(move.after_high[i])}</td></tr>`).join("") + "</table>";
}

async function openFigure(button) {
  const { row, figure } = button.dataset;
  try {
    const data = await get(`/api/figure?${new URLSearchParams({ row, figure })}`);
    const r = plan.rows.find((x) => x.key === row);
    $("figure-body").innerHTML = `<h2>${r.brand}, ${r.channel.toLowerCase()}: ${NAMES[figure]}</h2>` +
      (data.why_empty ? `<p class="warn">${esc(data.why_empty)}</p>` : "") +
      data.blocks.map((b) => `<pre>${esc(b.sql)}</pre><p class="note">${b.total === 0 ? "No rows." : b.total > b.rows.length ? `First ${b.rows.length} of ${count(b.total)} rows` : `${b.total} ${b.total === 1 ? "row" : "rows"}`}</p>` +
        (b.rows.length ? `<div class="scroll"><table><tr>${b.columns.map((c) => `<th>${esc(c)}</th>`).join("")}</tr>${b.rows.map((cells) => `<tr>${cells.map((c) => `<td>${esc(c)}</td>`).join("")}</tr>`).join("")}</table></div>` : "")).join("");
    $("figure").showModal();
    if (step === 3) $("tour-close").hidden = false;
  } catch (error) {
    fail(error);
  }
}

$("check").onclick = check;
$("reset").onclick = () => { window.scrollTo(0, 0); location.reload(); };
$("tour-close").onclick = () => { $("tour").hidden = true; };
$("dollars").oninput = () => { tour(3); moved(+$("dollars").value); };
for (const id of ["from", "to"]) $(id).onchange = () => moved(move ? move.dollars : plan.default_move.dollars);
document.querySelector("#plan tbody").onclick = (event) => {
  const button = event.target.closest("button.fig");
  if (button) openFigure(button);
};
window.onresize = drawChart;
$("check").disabled = false;
$("dollars").value = 0;
tour(0);
