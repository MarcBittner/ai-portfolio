"use strict";
const $ = id => document.getElementById(id);
const fresh = () => ({ prepared: [], copied: false, applied: [] });
let steps = fresh(), view = null, turn = 0;

function h(tag, attrs, ...kids) {
  const el = document.createElement(tag);
  for (const [k, v] of Object.entries(attrs || {})) {
    if (k.startsWith("on")) el.addEventListener(k.slice(2), v);
    else if (v !== false && v != null) el.setAttribute(k, v === true ? "" : v);
  }
  el.append(...kids.flat().filter(k => k != null && k !== false));
  return el;
}
async function api(path, body) {
  let r;
  try {
    r = await fetch(`api/${path}`, { method: "POST", headers: { "content-type": "application/json" }, body: JSON.stringify(body) });
  } catch { throw new Error("The server did not answer. Try again in a moment."); }
  const d = await r.json().catch(() => null);
  if (!r.ok || !d) throw new Error(typeof d?.detail === "string" ? d.detail : "That did not work. Try again in a moment.");
  return d;
}
const fail = e => { $("error").textContent = e.message; $("error").hidden = false; };

async function load() {
  const mine = ++turn;
  $("error").hidden = true;
  $("start-say").hidden = true;
  try {
    const d = await api("copy", { source: $("source").value, target: $("target").value, now: $("now").value, ...steps });
    if (mine !== turn) return;
    view = d;
    render();
  } catch (e) {
    if (mine !== turn) return;
    view = null;
    $("copy").disabled = true;
    fail(e);
  }
}
const prepare = key => { steps.prepared.push(key); return load(); };
const apply = key => { steps.applied.push(key); return load(); };

const LABEL = { sessions: "Close the open sessions", backup: "Back up the target first" };
function render() {
  const v = view;
  $("before-sum").textContent = v.blocked ? `${v.blocked} of ${v.before.length} checks block the copy.` : "Every check passes.";
  $("before").replaceChildren(...v.before.map(c => h("div", { class: `find ${c.ok ? "" : "bad"}` },
    h("b", {}, `${c.ok ? "✓" : "✕"} ${c.title}`), c.text,
    c.ok || c.owner === "You" ? null : h("div", { class: "small soft" }, `Ask: ${c.owner}`),
    c.fix ? h("button", { type: "button", "data-fix": c.fix, onclick: () => prepare(c.fix) }, LABEL[c.fix]) : null)));
  $("copy").disabled = v.blocked > 0 || v.copied;
  $("copy").textContent = v.copied ? "Copied" : "Run the copy";
  $("s-after").hidden = !v.copied;
  if (v.copied) {
    const bad = v.after.filter(c => !c.ok).length;
    $("after-sum").textContent = v.ready ? "Every check passes. Ready for customer handoff." : `Not ready: ${bad} of ${v.after.length} checks fail.`;
    $("after").replaceChildren(...v.after.map(c => {
      const fix = v.fixes.find(f => f.id === c.fix);
      return h("div", { class: `find ${c.ok ? "" : "bad"}` }, h("b", {}, `${c.ok ? "✓" : "✕"} ${c.title}`), c.text,
        c.ok ? null : h("div", { class: "small soft" }, `If you cannot fix it, ask: ${c.team}`),
        fix && !c.ok ? h("button", { type: "button", "data-fix": fix.id, onclick: () => apply(fix.id) }, fix.title) : null,
        h("details", {}, h("summary", {}, "Query and fix"), h("pre", {}, c.query), fix ? h("pre", {}, fix.tsql) : null));
    }));
    $("sample").replaceChildren(h("table", {}, h("tr", {}, ["Name", "Email", "Tax number"].map(t => h("th", {}, t))),
      v.sample.map(r => h("tr", {}, h("td", {}, r.name), h("td", {}, r.email), h("td", {}, r.ssn)))));
  }
  $("note").textContent = v.note;
  const names = Object.entries(v.scripts);
  $("s-scripts").hidden = !names.length;
  $("scripts").replaceChildren(...names.map(([n, s]) => h("details", {}, h("summary", {}, n), h("pre", {}, s))));
}

function startOver() {
  steps = fresh();
  $("source").value = "Production"; $("target").value = "Test"; $("now").value = "19:10";
  return load();
}
for (const id of ["source", "target", "now"]) $(id).addEventListener("change", () => { steps = fresh(); load(); });
$("copy").addEventListener("click", () => { steps.copied = true; load(); });
$("reset").addEventListener("click", () => { endTour(); startOver(); });
$("start").addEventListener("click", () => {
  if (!view?.start) return;
  $("start-say").textContent = view.start.text;
  $("start-say").className = `find ${view.start.level === "ok" ? "good" : "bad"}`;
  $("start-say").hidden = false;
});
$("copy-note").addEventListener("click", async () => {
  try { await navigator.clipboard.writeText($("note").textContent); $("copy-note").textContent = "Copied"; }
  catch { fail(new Error("The browser did not allow copying. Select the text instead.")); }
  setTimeout(() => { $("copy-note").textContent = "Copy the note"; }, 2000);
});
$("scan").addEventListener("click", async () => {
  $("error").hidden = true;
  try {
    const d = await api("settings", { text: $("own").value });
    $("scan-out").replaceChildren(h("p", { class: "say" }, `${d.production} line(s) point at production. ${d.removed} credential(s) removed.`),
      ...d.found.map(f => h("div", { class: `find ${f.production ? "bad" : ""}` },
        h("b", {}, `Line ${f.line}: ${[f.production && "points at production", f.secret && "held a credential"].filter(Boolean).join(", ")}`), f.text)));
  } catch (e) { $("scan-out").replaceChildren(h("p", { class: "find bad" }, e.message || "Paste at least one line.")); }
});

const TOUR = [
  ["s-request", "Someone asks for a fresh copy of Production in a test environment. The ticket says UAT, but the request is set to Test.", () => startOver()],
  ["s-before", "The copy is blocked. Test runs an older SQL Server, is short of disk, is not on the ticket and has no backup."],
  ["s-request", "Next sets the target to UAT, as the ticket says.", null],
  ["s-before", "Now only open sessions and the missing backup are left. Next deals with both.", () => { steps = fresh(); $("target").value = "UAT"; return load(); }],
  ["s-before", "Every check passes. Next runs the copy.", async () => { steps.prepared = ["sessions", "backup"]; await load(); }],
  ["s-after", "The restore worked, and the copy is still dangerous: Production settings, live jobs, unsent mail and real borrower data came with it.", () => { steps.copied = true; return load(); }],
  ["s-after", "Next applies each fix and checks the copy again.", null],
  ["s-after", "All checks pass. Only now is the copy ready for the customer.", async () => { steps.applied = ["jobs", "outbox", "settings", "mask", "users"]; await load(); }],
  ["s-note", "The ticket update is written from what actually ran. The scripts below it are for SQL Server. You can also check your own settings at the bottom."],
];
let at = -1;
const unlight = () => document.querySelectorAll(".lit").forEach(e => e.classList.remove("lit"));
function endTour() { at = -1; $("tour").hidden = true; unlight(); }
async function go(i) {
  if (i >= TOUR.length) return endTour();
  at = i;
  const [id, text, act] = TOUR[i];
  $("tour-next").disabled = true;
  if (act) await act();
  if (at !== i) return;
  unlight();
  $("tour").hidden = false;
  $("tour-text").textContent = text;
  $("tour-at").textContent = `${i + 1} of ${TOUR.length}`;
  $("tour-next").textContent = i === TOUR.length - 1 ? "Done" : "Next";
  $("tour-next").disabled = false;
  $(id).classList.add("lit");
  $(id).scrollIntoView({ block: "start", behavior: "smooth" });
}
$("tour-go").addEventListener("click", () => go(0));
$("tour-next").addEventListener("click", () => go(at + 1));
$("tour-end").addEventListener("click", endTour);
load();
