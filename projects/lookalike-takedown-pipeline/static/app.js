const $ = id => document.getElementById(id);
const money = cents => "$" + (cents / 100).toFixed(2);
let state, open;

function el(tag, text, cls) {
  const e = document.createElement(tag);
  if (text !== undefined) e.textContent = text;
  if (cls) e.className = cls;
  return e;
}
function row(cells) {
  const tr = el("tr");
  for (const c of cells) {
    const td = el("td");
    td.append(c instanceof Node ? c : String(c));
    tr.append(td);
  }
  return tr;
}
function button(text, onClick, cls) {
  const b = el("button", text, cls);
  b.onclick = onClick;
  return b;
}
function breaker(s) {
  const verb = s.down ? "Restore" : "Break";
  const b = button(verb, () => call(`/api/sources/${s.id}/outage`, { down: !s.down }));
  b.setAttribute("aria-label", `${verb} ${s.name}`);
  return b;
}
const tone = s => s === "healthy" || s === "takedown drafted" ? "ok" : s === "needs approval" || s === "failing" || s.startsWith("paused") ? "bad" : s === "dismissed" ? "" : "warn";
const badge = s => el("span", s, "tag " + tone(s));

async function call(path, body) {
  $("error").textContent = "";
  try {
    const res = await fetch(path, body === undefined ? undefined : { method: "POST", body: JSON.stringify(body) });
    const data = await res.json();
    if (!res.ok) throw new Error(data.error);
    state = data;
    render();
  } catch (e) {
    $("error").textContent = "Could not do that: " + e.message;
  }
}

function render() {
  $("brand").textContent = state.brand;
  if (document.activeElement !== $("budget")) $("budget").value = (state.budgetCents / 100).toFixed(2);
  const waiting = state.cases.filter(c => c.state === "needs approval").length;
  $("summary").textContent = `Cycle ${state.cycle} · ${waiting} waiting for approval · ${state.ignored} harmless records filtered out`;
  $("sources").replaceChildren(...state.sources.map(s => row([
    s.name, badge(s.status), s.waiting, s.checkpoint, `${s.calls} / ${s.errors}`, money(s.spentCents), s.threats,
    s.threats ? money(s.spentCents / s.threats) : "none yet",
    breaker(s),
  ])));
  $("cases").replaceChildren(...state.cases.map(c => {
    const name = el("span");
    name.append(button(c.key, () => { open = c.key; render(); $("detail").scrollIntoView({ block: "nearest" }); }));
    if (/[^\x00-\x7f]/.test(c.key)) name.append(" ", el("span", "non-Latin letters", "tag warn"));
    const tr = row([name, c.kind, c.score, badge(c.state), c.sightings.map(s => s.source).join(", ")]);
    tr.className = "pick" + (c.key === open ? " on" : "");
    return tr;
  }));
  $("log").replaceChildren(...(state.log.length ? state.log : ["Nothing unusual yet."]).map(t => el("li", t)));
  $("rejected").replaceChildren(...state.rejected.map(r => row([r.source, r.seq, r.target || "(empty)", r.reason])));
  detail();
}

function detail() {
  const c = state.cases.find(x => x.key === open);
  const box = $("detail");
  box.hidden = !c;
  if (!c) return;
  const why = el("ul");
  why.append(...c.signals.map(s => el("li", `${s.text} (+${s.points})`)));
  const seen = el("ul");
  seen.append(...c.sightings.map(s => el("li", `${s.source}, record ${s.seq}, seen as ${s.seenAs}`, "key")));
  box.replaceChildren(el("h2", `${c.key}: risk ${c.score} of 100`, "key"), why, el("p", "Where it was seen:", "muted"), seen);
  if (c.state.startsWith("needs")) {
    const actions = el("div", undefined, "row");
    actions.append(
      button("Approve takedown", () => call("/api/cases/decision", { key: c.key, action: "approve" }), "primary"),
      button("Not a threat", () => call("/api/cases/decision", { key: c.key, action: "dismiss" })));
    box.append(actions);
  }
  if (c.report) box.append(el("p", "Draft takedown report (nothing is sent):", "muted"), el("pre", c.report));
}

$("run").onclick = () => call("/api/cycle", {});
$("reset").onclick = () => { open = undefined; call("/api/reset", {}); };
$("setBudget").onclick = () => call("/api/budget", { cents: Math.round(Number($("budget").value) * 100) });
call("/api/state");
