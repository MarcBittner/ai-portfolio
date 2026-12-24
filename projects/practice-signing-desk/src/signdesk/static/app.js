"use strict";
const KEY = "signing-desk";
const main = document.getElementById("main"), visitor = Math.random().toString(36).slice(2);
let practice = null, hasModel = false, past = [], advice = null, other = null, note = null, error = "", busy = false, turn = 0, open = false;
const TAG = {sign: ["sign", "ok"], signed: ["signed", "ok"], hold: ["hold", "warn"], reprice: ["ask for more", "bad"]};

function h(tag, props, ...kids) {
  const el = document.createElement(tag);
  for (const [k, v] of Object.entries(props || {})) {
    if (k.startsWith("on")) el.addEventListener(k.slice(2), v);
    else if (v === true) el.setAttribute(k, "");
    else if (v !== false && v != null) el.setAttribute(k, v);
  }
  el.append(...kids.flat(3).filter(x => x != null && x !== false && x !== ""));
  return el;
}
const money = n => (n < 0 ? "-$" : "$") + Math.abs(Math.round(n)).toLocaleString("en-US");
const list = a => a.length < 2 ? a.join("") : a.slice(0, -1).join(", ") + " and " + a[a.length - 1];
const copy = x => JSON.parse(JSON.stringify(x));

async function call(path, body) {
  let r;
  try { r = await fetch(path, body ? {method: "POST", headers: {"content-type": "application/json", "x-visitor": visitor}, body: JSON.stringify(body)} : undefined); }
  catch { throw new Error("The server did not answer. Your numbers are kept. Try again in a few seconds."); }
  const d = await r.json().catch(() => null);
  if (!r.ok || !d) throw new Error((d && d.error) || "The server could not work this out. Try again.");
  return d;
}
function save() { try { sessionStorage.setItem(KEY, JSON.stringify({practice, past})); } catch { /* the page works without it */ } }

/* A change is kept only when the server accepts the numbers, so a typing mistake never replaces a good plan. */
async function change(edit, top) {
  const next = copy(practice);
  if (edit) edit(next);
  const mine = ++turn;
  busy = true; error = ""; draw();
  try {
    const got = await call("/api/advise", next);
    if (mine !== turn) return;
    if (edit) past = [...past.slice(-19), practice];
    practice = next; advice = got; other = null; note = null; save();
  } catch (e) { if (mine === turn) error = e.message; }
  if (mine !== turn) return;
  busy = false; draw();
  if (top) scrollTo({top: 0, behavior: "smooth"});
  if (!error && advice.fits) {
    try { const o = await call("/api/alternatives", practice); if (mine === turn) { other = o; draw(); } } catch { if (mine === turn) { other = {anyway: {}, hires: [], failed: true}; draw(); } }
  }
}
async function undo() {
  if (!past.length) return;
  const before = past[past.length - 1], rest = past.slice(0, -1);
  await change(p => { for (const k of Object.keys(p)) delete p[k]; Object.assign(p, copy(before)); }, true);
  if (!error) { past = rest; save(); draw(); }
}

function draw() {
  if (!advice) { main.replaceChildren(h("div", {class: "card"}, error ? [h("p", {class: "error"}, error), h("button", {onclick: start}, "Try again")] : "Working out the plan...")); return; }
  const at = document.activeElement && document.activeElement.id;
  main.replaceChildren(...[error && h("p", {class: "error", role: "alert"}, error), verdict(), events(), deals(), hours(), hires(), noteCard(), numbers()].filter(Boolean));
  if (at && document.getElementById(at)) document.getElementById(at).focus();
}
function verdict() {
  const a = advice, go = a.deals.filter(d => d.decision === "sign"), signed = a.deals.filter(d => d.decision === "signed");
  if (!a.fits) {
    return h("section", {class: "card verdict"}, h("strong", {class: "big"}, signed.length ? "Work you have signed no longer fits" : "The running projects need more people than you have"),
      h("ul", {}, a.short.map(s => h("li", {}, `${s.role}: up to ${s.hours} hours a week missing, ${s.from === s.to ? `in week ${s.from}` : `from week ${s.from} to ${s.to}`}, after the contractors you count on.`))),
      a.repairs.length ? h("p", {}, "Ways out, the cheapest first. Nothing new should be signed before one is chosen.") : h("p", {}, "No single step repairs this. Change people, hours or project lengths under Your numbers."),
      a.repairs.map(repair));
  }
  const top = [...practice.proposals].filter(p => !p.signed).sort((x, y) => y.fee - x.fee)[0], topDeal = top && a.deals.find(d => d.name === top.name);
  const b = a.biggest_first, gap = b ? a.contribution - b.contribution : 0;
  return h("section", {class: "card verdict ok"},
    h("strong", {class: "big"}, go.length ? `Sign ${go.length} of ${practice.proposals.length - signed.length} open proposals.${topDeal && topDeal.decision !== "sign" ? " The biggest is not among them." : ""}` : signed.length ? "Sign nothing more. The people you have are sold." : "Sign none of these proposals."),
    a.contribution > 0 && h("p", {}, `${go.length ? list(go.map(d => d.name)) + (signed.length ? " with the signed work bring " : " together bring ") : "The signed work brings "}${money(a.contribution)} in 26 weeks, after ${money(a.contractor_cost)} for contractors.`, gap > 0 && ` Signing the biggest fee first, and then what still fits, brings ${money(b.contribution)}.`),
    h("p", {class: "small soft"}, "Own salaries are left out of this sum. They are paid in each plan.", a.proven ? "" : " The search stopped early. This is the best plan found, not a proven best."),
    go.length > 0 && h("button", {class: "main", disabled: busy, onclick: () => change(p => { for (const d of go) p.proposals.find(x => x.name === d.name).signed = d.start; }, true)}, go.length === 1 ? "Sign this one" : `Sign these ${go.length}`));
}
function repair(r) {
  const text = r.kind === "move" ? [h("b", {}, "Move signed starts: "), list(Object.entries(r.starts).map(([n, s]) => `${n} to week ${s}`)) + ". ", r.beyond ? `That is ${r.beyond} ${r.beyond === 1 ? "week" : "weeks"} later than the client agreed, so it needs a call.` : "The client's window allows it.", r.cost ? ` Contractors for the whole plan then cost ${money(r.cost)}.` : " No contractor cost."]
    : r.kind === "contractors" ? [h("b", {}, "Find contractors: "), list(Object.entries(r.hours_a_week).map(([n, x]) => `${x} more hours a week for the role ${n}`)) + `. That costs ${money(r.cost)}, if you can find them.`]
      : [h("b", {}, "Release one client: "), `give up ${r.name} and its fee of ${money(r.cost)}.`];
  return h("div", {class: "repair"}, h("div", {style: "flex:1 1 300px"}, text), h("button", {disabled: busy, onclick: () => change(p => {
    if (r.kind === "move") for (const [n, s] of Object.entries(r.starts)) { const d = p.proposals.find(x => x.name === n); d.signed = s; d.latest = Math.max(d.latest, s); }
    if (r.kind === "contractors") for (const [n, x] of Object.entries(r.hours_a_week)) p.roles.find(q => q.name === n).contractor_hours += x;
    if (r.kind === "release") p.proposals = p.proposals.filter(d => d.name !== r.name);
  }, true)}, "Use this repair"));
}
function events() {
  const first = practice.roles[0], late = practice.running.find(r => r.name === "Marketplace launch") || practice.running[0];
  return h("section", {class: "card"}, h("h2", {}, "What happened this week?"), h("div", {class: "row"},
    late && late.weeks_left <= 22 && h("button", {disabled: busy, onclick: () => change(p => { p.running.find(r => r.name === late.name).weeks_left += 4; }, true)}, `${late.name} ends 4 weeks later`),
    first.people > 0 && h("button", {disabled: busy, onclick: () => change(p => { p.roles[0].people -= 1; }, true)}, `One ${first.name.toLowerCase()} leaves`),
    h("button", {disabled: busy, onclick: () => change(p => { p.roles[0].people += 1; }, true)}, `One ${first.name.toLowerCase()} joins`),
    past.length > 0 && h("button", {disabled: busy, onclick: undo}, "Undo the last change")),
    h("p", {class: "small soft", style: "margin:8px 0 0"}, `Now: ${first.people} in the role ${first.name}. ${late ? `${late.name} has ${late.weeks_left} weeks left.` : ""} The plan is worked out again after each change.`));
}
function deals() {
  return h("section", {class: "card"}, h("h2", {}, "Proposal by proposal"), h("div", {class: "scroll"}, h("table", {class: "steps"},
    h("thead", {}, h("tr", {}, ["Proposal", "Advice", "Fee and margin", "Why", "If you sign it anyway"].map(t => h("th", {}, t)))),
    h("tbody", {}, [...advice.deals].sort((a, b) => (a.start || 99) - (b.start || 99)).map(d => h("tr", {}, h("td", {}, h("strong", {}, d.name)),
      h("td", {}, h("span", {class: "tag " + TAG[d.decision][1]}, TAG[d.decision][0] + (d.start ? `, week ${d.start}` : ""))),
      h("td", {class: "small", style: "white-space:nowrap"}, money(d.fee), h("br"), `${d.margin}% at full cost`), h("td", {class: "small"}, d.reason), h("td", {class: d.start ? "small" : "small anyway"}, anyway(d))))))));
}
function anyway(d) {
  if (d.start) return "";
  if (!advice.fits) return "Choose a repair first.";
  if (!other) return "Working it out...";
  if (other.failed) return "Could not be worked out. Change a number to try again.";
  const x = other.anyway[d.name];
  if (!x) return "It cannot be done with these people.";
  return `${x.change < 0 ? `${money(-x.change)} less` : x.change > 0 ? `${money(x.change)} more` : "The same sum"} in 26 weeks.` + (x.drops.length ? ` You give up ${list(x.drops)}.` : "") + (x.adds.length ? ` ${list(x.adds)} would then fit.` : "") + (x.moves.length ? ` ${list(x.moves)} would start in another week.` : "") + (d.decision === "reprice" ? " It also stays under your margin floor." : "");
}
function hours() {
  return h("section", {class: "card"}, h("h2", {}, "Hours still free in each week"), h("p", {class: "small soft"}, "After running projects and the plan above. Yellow below zero is filled by contractors. Red means people are sold twice."),
    h("div", {class: "scroll", tabindex: "0", role: "region", "aria-label": "Free hours for each week"}, h("table", {class: "grid"}, h("thead", {}, h("tr", {}, h("th", {}, "Week"), advice.left[practice.roles[0].name].map((_, i) => h("th", {}, String(i + 1))))),
      h("tbody", {}, practice.roles.map(r => h("tr", {}, h("td", {}, r.name), advice.left[r.name].map(n => h("td", {class: n < -r.contractor_hours ? "over" : n <= 0 ? "none" : ""}, String(n)))))))));
}
function hires() {
  if (!advice.fits || !other || !other.hires.length) return null;
  return h("section", {class: "card"}, h("h2", {}, "What would one more person bring?"), h("div", {class: "scroll"}, h("table", {}, h("thead", {}, h("tr", {}, ["Role", "Brings in 26 weeks", "Costs in 26 weeks", "Verdict", "What changes"].map(t => h("th", {}, t)))),
    h("tbody", {}, other.hires.map(x => h("tr", {}, h("td", {}, h("strong", {}, x.role)), h("td", {}, money(x.gain)), h("td", {}, money(x.salary)), h("td", {}, h("span", {class: "tag " + (x.worth_it ? "ok" : "")}, x.worth_it ? "worth hiring" : "not now")),
      h("td", {class: "small"}, x.signs.length || x.drops.length ? `${x.signs.length ? "You could sign " + list(x.signs) : ""}${x.drops.length ? `${x.signs.length ? " instead of " : "You would drop "}${list(x.drops)}` : ""}.` : x.gain > 0 ? "The same deals, with fewer contractors." : "Nothing. This role is not what holds you back.")))))),
    h("p", {class: "small soft", style: "margin-top:8px"}, "This counts a person who starts in week 1. It does not count the time to find one."));
}
function noteCard() {
  if (!advice.fits) return null;
  return h("section", {class: "card"}, h("h2", {}, "Note to the sales lead"), h("p", {class: "small soft"}, hasModel ? "A language model words the note. Code refuses it when a name, a start week or a number differs from the plan." : "No model address is set, so a fixed form is used."),
    h("button", {id: "note", disabled: busy, onclick: writeNote}, "Write the note"),
    note && h("div", {style: "margin-top:12px"}, h("p", {}, h("span", {class: "tag"}, note.source === "model" ? "Worded by a model, checked by code" : "Written by rules, no model"), " ", h("span", {class: "small soft"}, note.note)),
      h("p", {}, h("b", {}, "Sign: "), note.sign), h("p", {}, h("b", {}, "Not now: "), note.not_now)));
}
async function writeNote() {
  if (busy) return;
  const mine = turn;
  busy = true; note = null; error = ""; draw();
  try { const n = await call("/api/note", practice); if (mine === turn) note = n; } catch (e) { error = e.message; }
  if (mine === turn) { busy = false; draw(); }
}
function numbers() {
  const field = (get, set, extra) => h("input", {type: "number", value: get(practice), ...extra, onchange: e => {
    const v = e.target.value.trim();
    if (v === "" || !Number.isFinite(Number(v))) { error = `${extra["aria-label"]}: write a number.`; draw(); return; }
    change(p => set(p, Number(v)));
  }});
  const roles = practice.roles.map(r => r.name);
  const table = (heads, rows) => h("div", {class: "scroll"}, h("table", {class: "edit"}, h("thead", {}, h("tr", {}, heads.map(t => h("th", {}, t)))), h("tbody", {}, rows)));
  const cell = (label, get, set, extra) => h("td", {}, field(get, set, {"aria-label": label, min: 0, ...extra}));
  return h("section", {class: "card"}, h("details", {open, ontoggle: e => { open = e.target.open; }}, h("summary", {}, "Your numbers: people, running projects and proposals"),
    h("label", {style: "margin:10px 0"}, "Margin floor for each deal, in %", field(p => p.margin_floor, (p, v) => { p.margin_floor = v; }, {"aria-label": "Margin floor", min: 0, max: 90, style: "width:100px"})),
    h("h2", {}, "People"), table(["Role", "People", "Billable hours a week, each", "Own cost an hour, $", "Contractor rate an hour, $", "Contractor hours a week you can get"], practice.roles.map((r, i) => h("tr", {}, h("td", {}, r.name),
      [["people", "People"], ["hours", "Billable hours"], ["cost", "Own cost"], ["contractor_rate", "Contractor rate"], ["contractor_hours", "Contractor hours"]].map(([k, t]) => cell(`${t}, ${r.name}`, p => p.roles[i][k], (p, v) => { p.roles[i][k] = v; }))))),
    h("h2", {style: "margin-top:16px"}, "Running projects, hours a week"), table(["Project", "Weeks left", ...roles], practice.running.map((r, i) => h("tr", {}, h("td", {}, r.name), cell(`Weeks left, ${r.name}`, p => p.running[i].weeks_left, (p, v) => { p.running[i].weeks_left = v; }, {max: 26}),
      roles.map(n => cell(`${n}, ${r.name}`, p => p.running[i].hours[n] || 0, (p, v) => { p.running[i].hours[n] = v; }))))),
    h("h2", {style: "margin-top:16px"}, "Proposals, hours in all"), table(["Proposal", "Fee, $", "Weeks", "Earliest start", "Latest start", ...roles, ""], practice.proposals.map((d, i) => h("tr", {}, h("td", {}, h("input", {class: "name", value: d.name, maxlength: 80, "aria-label": `Name of proposal ${i + 1}`, onchange: e => { const v = e.target.value.trim(); change(p => { p.proposals[i].name = v; }); }})),
      [["fee", "Fee"], ["weeks", "Weeks"], ["earliest", "Earliest start"], ["latest", "Latest start"]].map(([k, t]) => cell(`${t}, ${d.name}`, p => p.proposals[i][k], (p, v) => { p.proposals[i][k] = v; })),
      roles.map(n => cell(`${n}, ${d.name}`, p => p.proposals[i].hours[n] || 0, (p, v) => { p.proposals[i].hours[n] = v; })),
      h("td", {}, h("button", {disabled: busy, onclick: () => change(p => { p.proposals.splice(i, 1); })}, "Remove"))))),
    h("button", {style: "margin-top:10px", disabled: busy || practice.proposals.length >= 9, onclick: () => change(p => { let n = 1; while (p.proposals.some(d => d.name === `New proposal ${n}`)) n++; p.proposals.push({name: `New proposal ${n}`, fee: 100000, weeks: 8, earliest: 1, latest: 12, signed: null, hours: Object.fromEntries(roles.map((r, i) => [r, i ? 160 : 80]))}); })}, "Add a proposal"),
    practice.proposals.length >= 9 && h("span", {class: "small soft"}, " Nine proposals is the limit here.")));
}
document.getElementById("reset").addEventListener("click", () => { sessionStorage.removeItem(KEY); practice = advice = other = note = null; past = []; error = ""; busy = open = false; turn++; start(); });
async function start() {
  error = ""; draw();
  try {
    const s = await call("/api/sample");
    hasModel = s.model;
    let kept = null;
    try { kept = JSON.parse(sessionStorage.getItem(KEY) || "null"); } catch { /* start from the sample */ }
    practice = kept && kept.practice || s.practice; past = kept && kept.past || [];
  } catch (e) { error = e.message; draw(); return; }
  await change(null);
}
start();
