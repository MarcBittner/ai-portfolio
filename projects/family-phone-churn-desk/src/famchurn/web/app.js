const $ = (id) => document.getElementById(id);
const esc = (v) => String(v ?? "").replace(/[&<>"]/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;" })[c]);
const pct = (v) => (v * 100).toFixed(1) + "%";
const table = (head, rows) =>
  `<table><tr>${head.map((h) => `<th${h[1] ? ' class="n"' : ""}>${h[0]}</th>`).join("")}</tr>${rows
    .map((r) => `<tr>${r.map((c, i) => `<td${head[i][1] ? ' class="n"' : ""}>${c}</td>`).join("")}</tr>`)
    .join("")}</table>`;
let state, dimension = "activation";

async function api(path, method = "GET") {
  const res = await fetch(path, { method });
  if (!res.ok) throw new Error(`${path}: ${res.status}`);
  return res.json();
}

function render() {
  $("cards").innerHTML = state.numbers
    .map((n) => `<div class="card ${n.key}"><div>${esc(n.title)}</div><div class="big">${pct(n.rate)}</div>
      <div class="muted">${n.lost} of ${n.base} · October ${pct(n.prior_rate)}</div><div class="muted">${esc(n.note)}</div>
      <button class="link" data-sql="${n.key}">Show SQL</button></div>`)
    .join("");
  $("bridge").innerHTML = table(
    [["Step"], ["Count", 1], ["Open a family"]],
    state.bridge.map((s) => [esc(s.label), s.value,
      s.examples.slice(0, 3).map((f) => `<button class="link" data-family="${esc(f)}">${esc(f.split("@")[0])}</button>`).join("")]));
  $("dims").innerHTML = Object.entries(state.dimensions)
    .map(([k, v]) => `<button data-dim="${k}" aria-pressed="${k === dimension}">${esc(v)}</button>`).join(" ");
  $("channels").innerHTML = table(
    [["Channel"], ["Signups", 1], ["Phone set up in a week", 1], ["Still a customer", 1], ["Spend per kept family", 1]],
    state.channels.map((c) => [esc(c.channel), c.signups, pct(c.set_up_in_week), pct(c.still_here), "$" + c.cost_per_kept.toFixed(0)]));
  $("cohorts").innerHTML = table(
    [["Signed up"], ["Families", 1], ...[1, 2, 3, 4, 5, 6].map((a) => [`+${a}`, 1])],
    state.cohorts.map((c) => [c.cohort, c.families, ...[0, 1, 2, 3, 4, 5].map((i) => (i < c.kept.length ? pct(c.kept[i]) : ""))]));
  const last = state.runs[0];
  $("alert").innerHTML = last.published ? "" :
    `<section class="bad">Last load was blocked. Every number on this page is still from the last good load.</section>`;
  $("pipeline").innerHTML =
    `<div class="cols"><div><h2>Checks on run ${last.run}</h2>${table([["Rule"], ["Failing rows", 1]],
      last.checks.map((c) => [`${esc(c.rule)}<div class="muted">${c.severity === "block" ? "stops publishing" : "warning"}${
        c.examples.length ? " · e.g. " + esc(c.examples.join(", ")) : ""}</div>`,
        `<span class="${c.failing ? (c.severity === "block" ? "bad" : "warn") : "ok"}">${c.failing || "pass"}</span>`]))}</div>
    <div><h2>Runs</h2>${table([["Run"], ["Source"], ["Billing rows", 1], ["Result"]],
      state.runs.map((r) => [r.run, esc(r.label), r.rows.billing_subscriptions,
        r.published ? '<span class="ok">published</span>' : '<span class="bad">blocked</span>']))}</div></div>`;
}

async function renderWhy() {
  const w = await api(`/api/why/${dimension}`);
  $("why").innerHTML = `<div class="scroll">${table(
    [["Group"], ["Families", 1], ["Lost", 1], ["October", 1], ["November", 1], ["Likely range", 1], ["Points added: size", 1], ["Points added: rate", 1]],
    w.segments.map((s) => [esc(s.segment) + (s.thin ? ' <span class="warn">(few)</span>' : ""), s.base, s.lost, pct(s.prior_rate), pct(s.rate),
      `${pct(s.low)} to ${pct(s.high)}`, (s.mix * 100).toFixed(2), (s.within * 100).toFixed(2)]))}</div>
    <div class="cols"><div><h2>What the data says</h2><ul>${w.can.map((t) => `<li>${esc(t)}</li>`).join("")}</ul></div>
    <div><h2>What it cannot tell you</h2><ul>${w.cannot.map((t) => `<li>${esc(t)}</li>`).join("")}</ul></div></div>`;
}

async function load(next) {
  state = await next;
  $("family").innerHTML = $("metricSql").innerHTML = "";
  render();
  await renderWhy();
}

document.addEventListener("click", async (e) => {
  const b = e.target.closest("button");
  if (!b) return;
  if (b.id === "runBad") return load(api("/api/run?broken=true", "POST"));
  if (b.id === "runGood") return load(api("/api/run", "POST"));
  if (b.id === "reset") return load(api("/api/reset", "POST"));
  if (b.dataset.sql) {
    $("metricSql").innerHTML = `<pre>${esc(state.numbers.find((n) => n.key === b.dataset.sql).sql)}</pre>`;
  }
  if (b.dataset.dim) {
    dimension = b.dataset.dim;
    render();
    await renderWhy();
  }
  if (b.dataset.family) {
    const rows = await api(`/api/family/${encodeURIComponent(b.dataset.family)}`);
    $("family").innerHTML = `<h2>${esc(b.dataset.family)}</h2>` + table(
      [["Subscription"], ["Plan"], ["Started"], ["Ended"], ["Billing reason"], ["Agreed outcome"]],
      rows.map((r) => [r.sub_id, r.plan, r.started_on, r.ended_on ?? "open", r.end_reason ?? "", r.outcome ?? "active"]));
  }
});

load(api("/api/state"));
