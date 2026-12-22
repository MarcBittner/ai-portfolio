const $ = (id) => document.getElementById(id);
const esc = (s) => String(s).replace(/[&<>"]/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;" })[c]);
const pct = (x) => `${Math.round(x * 100)}%`;
let reqs = [];
let chosen = null;

async function call(url, body) {
  const res = await fetch(url, body === undefined ? {} : { method: "POST", headers: { "content-type": "application/json" }, body: JSON.stringify(body) });
  const data = await res.json();
  if (!res.ok) throw new Error(typeof data.detail === "string" ? data.detail : "Check the numbers");
  return data;
}

const rows = (id, list, cells) => { $(id).innerHTML = list.map((x) => `<tr>${cells(x).map((c) => `<td>${c}</td>`).join("")}</tr>`).join(""); };
const req = () => reqs.find((r) => r.id === $("req").value);

async function search() {
  $("error").textContent = "";
  let r;
  try {
    r = await call("/api/search", { req: req().id, query: $("query").value });
  } catch (e) {
    $("error").textContent = e.message;
    return;
  }
  const hit = r.qualified === r.qualified_in_pool ? `all ${r.qualified}` : `${r.qualified} of the ${r.qualified_in_pool}`;
  $("headline").textContent = `${r.total} people match, including ${hit} who qualify. ${r.beyond_profile} of the qualified would be missed by searching profile headlines alone.`;
  $("sources").innerHTML = r.sources.map((s) => `<div class="tile"><b>${s.matches}</b><span>${esc(s.label)}</span><small>${s.qualified} qualified, ${s.only_here} found only here</small></div>`).join("");
  rows("people", r.people, (p) => [
    `<b>${esc(p.name)}</b><small>${p.years} yrs, ${esc(p.place)}</small>${p.qualified ? '<em class="ok">qualified</em>' : ""}`,
    `${esc(p.headline)}<small>${esc(p.segment)}</small>`,
    p.work.map(esc).join("<br>") || "<small>nothing public</small>",
    `<small>${p.found_in.map(esc).join("<br>")}</small>`,
    `<button data-open="${p.id}">Open</button>`,
  ]);
}

async function open(id) {
  chosen = id;
  const b = await call(`/api/brief/${req().id}/${id}`);
  $("to").textContent = b.name;
  $("pick").textContent = `${b.headline}, ${b.segment}. Role: ${b.role}.`;
  $("write").disabled = false;
  $("draft").textContent = "";
  $("checked").textContent = "";
  $("brief").innerHTML = `<p><b>${esc(b.name)}</b>, ${esc(b.headline)}, ${esc(b.segment)}, ${esc(b.place)}</p>
    <ul>${b.rows.map((r) => `<li class="${r.met ? "ok" : "gap"}"><b>${r.met ? "Shown" : "Not shown"}: ${esc(r.label)}</b>${r.evidence && r.met ? `<small>${esc(r.evidence)}</small>` : ""}</li>`).join("")}</ul>
    ${b.ask.length ? `<p>Questions for the first call:</p><ul>${b.ask.map((q) => `<li>${esc(q)}</li>`).join("")}</ul>` : ""}
    <button id="handoff" class="primary" ${b.ready ? "" : "disabled"}>Hand off to recruiter</button>
    <p id="handed" class="note">${b.ready ? "" : "Not ready: a requirement is still unproven."}</p>`;
  if (b.ready) $("handoff").onclick = () => { $("handed").textContent = `Brief for ${b.name} marked as handed off. This demo sends nothing.`; };
  show("outreach");
}

async function writeDraft() {
  $("draft").textContent = "Writing, up to 20 seconds...";
  const d = await call(`/api/outreach/${req().id}/${chosen}`, {});
  $("draft").textContent = d.text;
  $("checked").textContent = `Written by: ${d.source}. Check: ${d.checked}.`;
}

async function score() {
  const arm = (k) => ({ sent: Number($(`${k}-sent`).value), replies: Number($(`${k}-replies`).value) });
  try {
    const r = await call("/api/test", { A: arm("A"), B: arm("B") });
    for (const k of ["A", "B"]) {
      $(`${k}-rate`).textContent = pct(r[k].rate);
      $(`${k}-range`).textContent = `${pct(r[k].low)} to ${pct(r[k].high)}`;
    }
    $("verdict").textContent = r.verdict;
  } catch (e) {
    $("verdict").textContent = e.message;
  }
}

async function load() {
  const r = req();
  chosen = null;
  $("musts").textContent = `Must show: ${r.musts.join(", ")}, ${r.min_years}+ years`;
  $("query").value = r.boolean;
  $("xray").innerHTML = Object.entries(r.xray).map(([k, v]) => `<dt>${esc(k)}</dt><dd><code>${esc(v)}</code></dd>`).join("");
  $("to").textContent = "no one yet";
  $("pick").innerHTML = "Press <b>Open</b> beside a candidate on the Search tab.";
  $("brief").innerHTML = $("pick").innerHTML;
  $("write").disabled = true;
  $("draft").textContent = $("checked").textContent = "";
  const [m, f] = await Promise.all([call(`/api/map/${r.id}`), call(`/api/funnel/${r.id}`)]);
  $("advice").textContent = m.advice;
  rows("segments", m.segments, (s) => [esc(s.segment), s.qualified, s.public_work, esc(s.building)]);
  rows("changes", m.changes, (c) => [esc(c.change), c.qualified]);
  rows("stages", f.stages, (s) => [s.stage, s.count, s.rate === null ? "" : `<span class="${s.shortfall ? "gap" : "ok"}">${pct(s.rate)}</span>`, s.plan ? pct(s.plan) : ""]);
  $("hour").textContent = `Next hour: ${f.next_hour}`;
  await search();
}

function show(tab) {
  for (const s of document.querySelectorAll("main > section")) s.hidden = s.id !== tab;
  for (const b of document.querySelectorAll("nav button")) b.classList.toggle("on", b.dataset.tab === tab);
  window.scrollTo(0, 0);
}

async function start() {
  const data = await call("/api/reqs");
  reqs = data.reqs;
  $("req").innerHTML = reqs.map((r) => `<option value="${r.id}">${esc(r.title)}</option>`).join("");
  rows("arms", Object.entries(data.message_test), ([k, a]) => [
    `<b>${k}</b> ${esc(a.label)}`,
    `<input id="${k}-sent" type="number" min="1" value="${a.sent}" aria-label="${k} sent">`,
    `<input id="${k}-replies" type="number" min="0" value="${a.replies}" aria-label="${k} replies">`,
    `<span id="${k}-rate"></span>`,
    `<span id="${k}-range"></span>`,
  ]);
  $("req").onchange = load;
  $("run").onclick = search;
  $("write").onclick = writeDraft;
  $("score").onclick = score;
  $("people").onclick = (e) => { if (e.target.dataset.open) open(e.target.dataset.open); };
  for (const b of document.querySelectorAll("nav button")) b.onclick = () => show(b.dataset.tab);
  await load();
  await score();
}

start();
