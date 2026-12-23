const $ = (id) => document.getElementById(id);
const esc = (s) => String(s).replace(/[&<>"']/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" })[c]);
const money = (n) => "$" + Math.round(n).toLocaleString("en-US");
let accounts = [], view = null;

async function call(path, body) {
  const opts = body === undefined ? {} : { method: "POST", headers: { "content-type": "application/json" }, body: JSON.stringify(body) };
  $("error").textContent = "";
  const r = await fetch(path, opts);
  const data = await r.json().catch(() => ({}));
  if (!r.ok) {
    const msg = typeof data.detail === "string" ? data.detail : "That request was not accepted. Check the values.";
    $("error").textContent = msg;
    throw new Error(msg);
  }
  return data;
}

function tab(name) {
  for (const s of document.querySelectorAll("main > section")) s.hidden = s.id !== name;
  for (const b of document.querySelectorAll("nav button")) b.classList.toggle("on", b.dataset.tab === name);
  if (name === "needs") loadNeeds();
}

async function loadTerritory() {
  const d = await call("/api/territory");
  const q = d.quarter;
  accounts = d.accounts;
  $("tiles").innerHTML = [
    [money(q.quarter_target), `${q.quarter} target`],
    [money(q.won), "Deployed this quarter"],
    [money(q.forecast), "Stage weighted forecast"],
    [q.coverage === null ? "Target met" : q.coverage + "x", `Open pipeline over gap, goal ${q.coverage_goal}x`],
    [money(q.new_pipeline_needed), "New pipeline to create"],
  ].map(([v, l]) => `<div class="tile"><b>${v}</b><span>${l}</span></div>`).join("");
  $("accounts").innerHTML = "<tr><th>Tier</th><th>Account</th><th>Score</th><th>Industry</th><th>Credits a month</th><th>Data loaded</th><th>Sponsor</th><th>Current play</th><th>Stage</th><th>Annual value</th></tr>" +
    accounts.map((a) => {
      const o = a.opportunity;
      return `<tr><td class="tier">${a.tier}</td><td><button data-account="${a.id}">${esc(a.name)}</button></td><td>${a.score}</td><td>${esc(a.industry)}</td><td>${a.monthly_credits.toLocaleString("en-US")}</td><td>${a.data_in_platform}%</td><td>${a.sponsor ? esc(a.sponsor_title) : "<span class=block>None named</span>"}</td><td>${o ? esc(o.play) : "Not started"}</td><td>${o ? o.stage + " (" + o.quarter + ")" : ""}</td><td>${o ? money(o.annual_value) : ""}</td></tr>`;
    }).join("");
  $("stages").innerHTML = "<tr><th>Quarter</th><th>Stage</th><th>Deals</th><th>Value</th><th>Weighted</th></tr>" +
    q.stages.map((s) => `<tr><td>${s.quarter}</td><td>${s.stage}</td><td>${s.deals}</td><td>${money(s.value)}</td><td>${money(s.weighted)}</td></tr>`).join("");
  $("sql").innerHTML = Object.entries(d.sql).map(([k, v]) => `<h3>${esc(k)}</h3><pre>${esc(v)}</pre>`).join("");
  const options = accounts.map((a) => `<option value="${a.id}">${esc(a.name)}</option>`).join("");
  for (const id of ["account", "noteaccount"]) {
    const keep = $(id).value;
    $(id).innerHTML = options;
    if (keep) $(id).value = keep;
  }
}

async function openAccount(id, playId) {
  view = await call(`/api/accounts/${id}`);
  $("account").value = id;
  $("playpick").innerHTML = view.plays.map((p) => `<option value="${p.id}">${esc(p.name)} (${p.fit}% fit)</option>`).join("");
  const current = view.plays.find((p) => p.id === playId) || view.plays.find((p) => p.deal) || view.plays[0];
  $("playpick").value = current.id;
  showPlay();
}

const current = () => view.plays.find((p) => p.id === $("playpick").value);
const base = () => `/api/accounts/${view.account.id}/plays/${current().id}`;
const sizing = () => ({ units: Number($("units").value), price_per_credit: Number($("price").value) });

async function showPlay() {
  const p = current();
  $("playname").textContent = p.name;
  $("why").textContent = p.because.length ? `Fits because this account has: ${p.because.join(", ")}.` : "No signal for this play at this account.";
  $("point").textContent = p.talking_point;
  $("questions").innerHTML = p.questions.map((q) => `<li>${esc(q)}</li>`).join("");
  $("proof").textContent = p.proof;
  $("unit").textContent = p.unit[0].toUpperCase() + p.unit.slice(1);
  $("units").value = p.deal ? p.deal.units : p.default_units;
  $("briefbox").hidden = true;
  showDeal(p.deal);
  await estimate();
}

async function estimate() {
  const e = await call(`${base()}/size`, sizing());
  $("estimate").textContent = money(e.annual_value) + " a year";
  $("breakdown").textContent = `${e.credits_per_month.toLocaleString("en-US")} credits a month: ${e.model_credits.toLocaleString("en-US")} model, ${e.other_credits.toLocaleString("en-US")} compute and search.`;
}

function showDeal(d) {
  if (!d) {
    $("deal").innerHTML = "<p>No deal yet. Press <b>Put estimate in pipeline</b> to open one at Discovery.</p>";
    return;
  }
  $("deal").innerHTML = `<p><b>${d.stage}</b>, ${d.quarter}, ${money(d.annual_value)} a year</p>` +
    d.checks.map((c) => `<label><input type="checkbox" data-check="${c.key}" ${c.done ? "checked" : ""}> ${esc(c.label)}</label>`).join("") +
    (d.next_stage
      ? `<p class="${d.blockers.length ? "block" : "hint"}">${d.blockers.length ? "Before " + d.next_stage + ": " + esc(d.blockers.join("; ")) : "Ready for " + d.next_stage}</p><button id="advance">Move to ${d.next_stage}</button>`
      : "<p>Deployed.</p>");
}

async function updateDeal(path, body) {
  const d = await call(`${base()}/${path}`, body);
  current().deal = d;
  showDeal(d);
  await loadTerritory();
}

function showNeeds(d) {
  $("themes").innerHTML = d.themes.map((t) => `<div class="theme"><h3>${esc(t.theme)}</h3><p>${t.accounts} account(s), ${money(t.pipeline)} open pipeline, <span class="block">${money(t.blocked_pipeline)} blocked</span></p><ul>${t.quotes.map((q) => `<li>${esc(q.account)}: "${esc(q.sentence)}" ${q.blocking ? "<span class=block>blocker</span>" : ""}</li>`).join("")}</ul></div>`).join("");
  $("unsorted").textContent = d.unsorted.length ? "Not sorted, read these yourself: " + d.unsorted.map((u) => `${u.account}: "${u.sentence}"`).join(" ") : "";
}

const loadNeeds = async () => showNeeds(await call("/api/needs"));

document.addEventListener("click", async (ev) => {
  const t = ev.target;
  if (t.dataset.tab) {
    tab(t.dataset.tab);
    if (t.dataset.tab === "play") await openAccount($("account").value, view && view.account.id === $("account").value ? $("playpick").value : "");
  } else if (t.dataset.account) {
    tab("play");
    await openAccount(t.dataset.account);
  } else if (t.id === "save") {
    await updateDeal("deal", sizing());
  } else if (t.id === "advance") {
    await updateDeal("advance", {});
  } else if (t.id === "draft") {
    $("briefbox").hidden = false;
    $("brief").textContent = "Drafting. A free model can take up to a minute...";
    $("briefsource").textContent = "";
    const b = await call(`${base()}/brief`, sizing());
    $("brief").textContent = b.text;
    $("briefsource").textContent = `${b.source}. ${b.checked}.`;
  } else if (t.id === "addnote") {
    const d = await call("/api/needs", { account_id: $("noteaccount").value, text: $("note").value });
    $("read").innerHTML = d.read.map((r) => `<li>"${esc(r.sentence)}" → ${r.categories.length ? esc(r.categories.join(", ")) : "not sorted"}${r.blocking ? " <span class=block>blocker</span>" : ""}</li>`).join("");
    showNeeds(d);
  } else if (t.id === "reset") {
    await call("/api/reset", {});
    view = null;
    $("read").innerHTML = "";
    await loadTerritory();
    tab("territory");
  }
});
document.addEventListener("change", async (ev) => {
  const t = ev.target;
  if (t.id === "account") await openAccount(t.value);
  else if (t.id === "playpick") await showPlay();
  else if (t.id === "units" || t.id === "price") await estimate();
  else if (t.dataset.check) await updateDeal("check", { key: t.dataset.check, done: t.checked });
});

loadTerritory();
// call() has already put the message on screen.
window.addEventListener("unhandledrejection", (ev) => ev.preventDefault());
