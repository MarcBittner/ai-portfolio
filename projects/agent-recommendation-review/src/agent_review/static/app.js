"use strict";
const $ = (s, el = document) => el.querySelector(s);
const esc = (v) => String(v).replace(/[&<>"']/g, (c) => `&#${c.charCodeAt(0)};`);
let S, current = "R1", chats = {};

async function api(path, body) {
  const opts = body === undefined ? {} : { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify(body) };
  const res = await fetch(path, opts);
  const data = await res.json();
  if (!res.ok) throw Object.assign(new Error(data.error), { field: data.field });
  return data;
}

const rec = () => S.recs.find((r) => r.id === current);
const decided = (id) => S.log.find((d) => d.id === id);
const badge = (sev) => `<span class="badge ${sev}">${sev[0].toUpperCase() + sev.slice(1)}</span>`;
const PAST = { accept: "Accepted", change: "Changed", reject: "Rejected" };

async function refresh() {
  S = await api("/api/state");
  drawQueue(); drawDetail(); drawDash();
}

function drawQueue() {
  const rank = { high: 0, medium: 1, low: 2 };
  $("#queue").innerHTML = [...S.recs].sort((a, b) => rank[a.severity] - rank[b.severity]).map((r) => {
    const d = decided(r.id);
    return `<li><button type="button" data-rec="${r.id}" aria-current="${r.id === current}">
      ${badge(r.severity)} <strong>${esc(r.asset)}</strong><br>${esc(r.title)}<br>
      <span class="muted">${d ? PAST[d.decision] : `Waiting · act within ${esc(r.act_within)}`}</span></button></li>`;
  }).join("");
}

function chart(s) {
  const W = 320, H = 110, all = [...s.values, s.lo, s.hi];
  const min = Math.min(...all), max = Math.max(...all), span = max - min || 1;
  const x = (i) => 34 + (i * (W - 38)) / (s.values.length - 1);
  const y = (v) => 8 + ((max - v) * (H - 28)) / span;
  const dots = s.values.map((v, i) => (v < s.lo || v > s.hi ? `<circle cx="${x(i)}" cy="${y(v)}" r="2.2" fill="#a4161a"/>` : "")).join("");
  return `<svg viewBox="0 0 ${W} ${H}" role="img" aria-label="${esc(s.name)} over the last 48 hours, normal ${s.lo} to ${s.hi} ${esc(s.unit)}, latest ${s.values.at(-1)}">
    <rect x="34" y="${y(s.hi)}" width="${W - 38}" height="${y(s.lo) - y(s.hi)}" fill="#dcefdc"/>
    <polyline fill="none" stroke="#0b5cab" stroke-width="1.6" points="${s.values.map((v, i) => `${x(i)},${y(v)}`).join(" ")}"/>${dots}
    <g font-size="10" fill="#4f5d6b"><text x="0" y="12">${+max.toFixed(1)}</text><text x="0" y="${H - 20}">${+min.toFixed(1)}</text>
    <text x="34" y="${H - 4}">48 h ago</text><text x="${W - 4}" y="${H - 4}" text-anchor="end">now</text></g></svg>`;
}

function drawDetail() {
  const r = rec(), d = decided(r.id), opened = S.opened[r.id] || [];
  const evidence = r.signals.map((s) => `<details data-ev="${s.id}" ${openNow.has(r.id + s.id) ? "open" : ""}>
    <summary><strong>${s.id}</strong> ${esc(s.name)}: ${s.values.at(-1)} ${esc(s.unit)} ${opened.includes(s.id) ? '<span class="muted">· read</span>' : ""}</summary>
    ${chart(s)}<p class="muted">${esc(s.note)} Green band: normal ${s.lo} to ${s.hi} ${esc(s.unit)}. Red dots: outside it.</p></details>`).join("");
  const form = d ? `<div class="card" id="decision"><h3>${PAST[d.decision]}</h3>
      <p>${esc(d.action || d.reason)}${d.note ? ` · ${esc(d.note)}` : ""}</p>
      <p class="muted">Evidence read before deciding: ${d.opened} of ${d.of}.</p>
      <button type="button" data-act="reopen">Reopen</button></div>`
    : `<form id="decision" novalidate><h3>Your decision</h3>
      <label>Action if you change it<textarea name="action" rows="3">${esc(r.action)}</textarea></label>
      <label>Why, if you reject it<select name="reason"><option value="">Choose a reason</option>${S.reasons.map((x) => `<option>${esc(x)}</option>`).join("")}</select></label>
      <label>Note<input name="note" maxlength="400" autocomplete="off"></label>
      <div class="row"><button class="primary" value="accept">Accept</button><button value="change">Save change</button><button value="reject">Reject</button></div>
      <p class="error" id="form-error" role="alert"></p></form>`;
  $("#detail").innerHTML = `${badge(r.severity)} <span class="muted">${esc(r.asset)} · act within ${esc(r.act_within)}</span>
    <h2>${esc(r.title)}</h2><p><strong>Do this:</strong> ${esc(r.action)}</p><p><strong>If you wait:</strong> ${esc(r.if_wait)}</p>
    <div id="why"><p>Confidence ${r.confidence} of 100${r.confidence < S.check_below ? " · low, read the evidence first" : ""}</p>
    <div class="meter"><i style="width:${r.confidence}%"></i></div>
    <h3>Why the agent says this</h3><p>${esc(r.why)}</p>${evidence}
    <h3>What weakens it</h3><p>${esc(r.against)}</p><p>${esc(r.other)}</p></div>
    ${form}
    <div id="ask"><h3>Ask about this recommendation</h3>
    <p class="muted">Answers come from fixed rules over this record, not from a language model.</p>
    <div class="row">${["Why this?", "How sure are you?", "What else could it be?", "How do I check it?"].map((q) => `<button type="button" data-q="${q}">${q}</button>`).join("")}</div>
    <div class="chat" aria-live="polite">${(chats[r.id] || []).map((m) => m.you ? `<p class="you">${esc(m.you)}</p>`
      : `<p>${esc(m.text)}${m.cites.map((c) => `<button type="button" class="cite" data-cite="${c}">${c}</button>`).join("")}</p>`).join("")}</div>
    <form id="ask-form" class="row"><label style="flex:1">Your question<input name="question" maxlength="400" autocomplete="off"></label><button>Ask</button></form></div>`;
}

const openNow = new Set();

function drawDash() {
  const s = S.summary;
  const kpi = (n, label) => `<div class="card"><b>${n}</b>${label}</div>`;
  $("#dash").innerHTML = `<div class="kpis">${kpi(s.waiting, "waiting")}${kpi(s.accept, "accepted")}${kpi(s.change, "changed")}${kpi(s.reject, "rejected")}${kpi(s.unread, "decided without reading evidence")}</div>
    <h3>Your session, as a usability log</h3><p class="muted">What a researcher would watch: what you read and how long you took.</p>
    <div class="card scroll">${S.log.length ? `<table><thead><tr><th>Machine</th><th>Decision</th><th>Read</th><th>Seconds</th><th>Reason or note</th></tr></thead><tbody>${S.log.map((d) =>
      `<tr><td>${esc(d.asset)}</td><td>${PAST[d.decision]}</td><td>${d.opened}/${d.of}</td><td>${d.seconds}</td><td>${esc([d.reason, d.note].filter(Boolean).join(": "))}</td></tr>`).join("")}</tbody></table>`
      : "No decisions yet. Decide one on the Review screen."}</div>
    <div class="row"><button type="button" data-act="reset">Start over</button></div>`;
}

function contrast(a, b) {
  const lum = (hex) => [1, 3, 5].map((i) => parseInt(hex.slice(i, i + 2), 16) / 255)
    .map((c) => (c <= 0.03928 ? c / 12.92 : ((c + 0.055) / 1.055) ** 2.4))
    .reduce((t, c, i) => t + c * [0.2126, 0.7152, 0.0722][i], 0);
  const [x, y] = [lum(a), lum(b)].sort((m, n) => n - m);
  return ((x + 0.05) / (y + 0.05)).toFixed(1);
}

function drawSystem() {
  const full = (v) => (v.length === 4 ? "#" + [...v.slice(1)].map((c) => c + c).join("") : v);
  const token = (n) => full(getComputedStyle(document.documentElement).getPropertyValue(n).trim());
  const colours = [["--ink", "Text"], ["--muted", "Secondary text"], ["--accent", "Actions"], ["--high", "High severity"], ["--medium", "Medium severity"], ["--low", "Low severity"]];
  $("#system").innerHTML = `<h3>Colour</h3><p class="muted">Contrast against white is computed here from the live tokens. Severity always has a word, never colour alone.</p>
    <div class="kpis">${colours.map(([n, use]) => `<div class="card"><div class="swatch" style="background:var(${n})"></div><code>${n}</code><br>${use}<br><span class="muted">${contrast(token(n), "#ffffff")} : 1</span></div>`).join("")}</div>
    <h3>Severity</h3><div class="card row">${badge("high")}${badge("medium")}${badge("low")}</div>
    <h3>Buttons</h3><div class="card row"><button type="button" class="primary">Main action</button><button type="button">Other action</button><button type="button" aria-pressed="true">Selected</button><button type="button" disabled>Not available</button></div>
    <h3>Field with an error</h3><div class="card"><label>Why, if you reject it<select aria-invalid="true"><option>Choose a reason</option></select></label><p class="error">Pick why you reject it.</p></div>
    <h3>States</h3><div class="card"><p>Loading…</p><p>No decisions yet. Decide one on the Review screen.</p><p class="error">Could not reach the server. Try again.</p></div>
    <h3>Rules</h3><div class="card"><ul><li>Show the action first, then why, then what weakens it.</li><li>An answer about the readings cites them. A question the record cannot answer is declined.</li><li>A low-confidence item cannot be accepted unread.</li><li>Every decision can be reopened.</li><li>Touch targets for actions are at least 44 pixels high.</li></ul></div>`;
}

function show(view) {
  for (const id of ["review", "dash", "system"]) $("#" + id).hidden = id !== view;
  document.querySelectorAll("nav button").forEach((b) => b.setAttribute("aria-current", b.dataset.view === view));
}

async function pick(id) {
  current = id;
  await api(`/api/rec/${id}/look`, {});
  drawQueue(); drawDetail();
}

async function ask(question) {
  const id = current, log = (chats[id] ||= []);
  const reply = await api(`/api/rec/${id}/ask`, { question });
  log.push({ you: question }, reply);
  drawDetail();
  $("#ask .chat").lastElementChild.scrollIntoView({ block: "nearest" });
}

const TOUR = [
  ["review", "#queue", "1 of 6. Four recommendations from an agent. Tap one to open it."],
  ["review", "#why", "2 of 6. Why the agent says it. Open E1 to see the readings against their normal band."],
  ["review", "#decision", "3 of 6. Accept, change or reject. A rejection needs a reason, so the agent's makers learn why."],
  ["review", "#ask", "4 of 6. Ask a question. Answers about the readings cite them, and say so when the record cannot answer."],
  ["dash", "#dash", "5 of 6. The dashboard shows what was decided, and whether anyone read the evidence first."],
  ["system", "#system", "6 of 6. The design system every screen here is built from. The tour ends here."],
];
let step = 0;

function tour(i) {
  document.querySelectorAll(".spot").forEach((e) => e.classList.remove("spot"));
  const box = $("#tour");
  if (i < 0 || i >= TOUR.length) { box.hidden = true; show("review"); return; }
  step = i;
  const [view, target, words] = TOUR[i];
  show(view);
  box.hidden = false;
  $("#tour-text").textContent = words.replace(/^\d of \d\. /, "");
  $("#tour-step").textContent = `${i + 1} of ${TOUR.length}`;
  $("#tour-next").textContent = i === TOUR.length - 1 ? "Finish" : "Next";
  const el = $(target);
  el.classList.add("spot");
  el.scrollIntoView({ block: "start" });
}

document.addEventListener("click", async (e) => {
  const t = e.target.closest("button");
  if (!t) return;
  const d = t.dataset;
  if (t.id === "tour-start") tour(0);
  else if (t.id === "tour-next") tour(step + 1);
  else if (t.id === "tour-end") tour(-1);
  else if (d.view) show(d.view);
  else if (d.rec) { await pick(d.rec); if (innerWidth <= 760) $("#detail").scrollIntoView(); }
  else if (d.q) await ask(d.q);
  else if (d.cite) {
    const el = $(`details[data-ev="${d.cite}"]`);
    el.open = true; el.classList.add("cited"); el.scrollIntoView({ block: "center" });
  } else if (d.act === "reopen") { await api(`/api/rec/${current}/reopen`, {}); await api(`/api/rec/${current}/look`, {}); await refresh(); }
  else if (d.act === "reset") { await api("/api/reset", {}); chats = {}; openNow.clear(); await refresh(); }
});

document.addEventListener("toggle", async (e) => {
  const el = e.target;
  if (!el.dataset.ev) return;
  const key = current + el.dataset.ev;
  if (!el.open) { openNow.delete(key); return; }
  openNow.add(key);
  const seen = (S.opened[current] ||= []);
  if (seen.includes(el.dataset.ev)) return;
  seen.push(el.dataset.ev);
  $("summary", el).insertAdjacentHTML("beforeend", ' <span class="muted">· read</span>');
  await api(`/api/rec/${current}/open`, { evidence: el.dataset.ev });
}, true);

document.addEventListener("submit", async (e) => {
  e.preventDefault();
  const f = e.target, data = Object.fromEntries(new FormData(f));
  if (f.id === "ask-form") { if (data.question.trim()) await ask(data.question.trim()); return; }
  data.decision = e.submitter?.value || "accept";
  f.querySelectorAll("[aria-invalid]").forEach((x) => x.removeAttribute("aria-invalid"));
  try {
    await api(`/api/rec/${current}/decide`, data);
    await refresh();
  } catch (err) {
    $("#form-error").textContent = err.message;
    f.elements[err.field]?.setAttribute("aria-invalid", "true");
    f.elements[err.field]?.focus();
  }
});

(async () => {
  try {
    await refresh();
    await pick(current);
    drawSystem();
    show("review");
  } catch {
    $("#detail").innerHTML = '<p class="error">Could not reach the server. Try again.</p>';
  }
})();
