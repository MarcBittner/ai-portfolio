"use strict";
const KEY = "signing-desk";
const main = document.getElementById("main"), visitor = Math.random().toString(36).slice(2);
let practice = null, hasModel = false, past = [], advice = null, other = null, note = null, error = "", busy = false, turn = 0, open = false, line = Promise.resolve(), drawing = false, pressed = false, pending = null, focused = "";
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
function change(edit, top) {
  const mine = ++turn;
  busy = true; error = ""; draw();
  /* One edit after the other, so that a quick second edit builds on the first. */
  return line = line.then(() => apply(mine, edit, top));
}
async function apply(mine, edit, top) {
  const current = () => mine === turn;
  if (!practice) return;
  const back = edit === "undo", next = copy(back ? past[past.length - 1] || practice : practice);
  if (edit && !back) edit(next);
  try {
    const from = practice, got = await call("/api/advise", next);
    if (practice !== from) return;
    if (back) past = past.slice(0, -1); else if (edit) past = [...past.slice(-19), practice];
    practice = next; advice = got; other = null; note = null; save();
  } catch (e) { error = e.message; }
  if (!current()) return;
  busy = false; draw();
  if (top) scrollTo({top: 0, behavior: "smooth"});
  if (advice && advice.fits && !other) {
    call("/api/alternatives", practice).catch(() => ({anyway: {}, hires: [], failed: true})).then(o => { if (current()) { other = o; draw(); } });
  }
}

function draw() {
  document.getElementById("reset").hidden = Boolean(advice) && !past.length;
  if (!advice) { main.replaceChildren(h("div", {class: "card"}, error ? [h("p", {class: "error"}, error), h("button", {onclick: () => start()}, "Try again")] : "Working out the plan...")); return; }
  /* The page is drawn anew after each change. Keep the place, the focus and a half-typed value. */
  const was = document.activeElement, inside = main.contains(was) && was.id;
  if (inside) focused = was.id; else if (was !== document.body) focused = "";
  const typed = inside && was.tagName === "INPUT" && was.value !== was.defaultValue && was.dataset.sent !== was.value ? was.value : null;
  const y = inside ? was.getBoundingClientRect().top : 0, slid = {};
  for (const x of main.querySelectorAll("[data-slide]")) slid[x.dataset.slide] = x.scrollLeft;
  drawing = true;
  const parts = [error && h("p", {class: "error", role: "alert"}, error), verdict(), events(), deals(), hours(), hires(), noteCard()].filter(Boolean);
  const form = document.getElementById("own"), fresh = numbers(), kept = inside && form && form.contains(was) && refresh(form, fresh, was);
  if (kept) { for (const x of [...main.children]) if (x !== form) x.remove(); form.before(...parts); } else main.replaceChildren(...parts, fresh);
  drawing = false;
  for (const x of main.querySelectorAll("[data-slide]")) x.scrollLeft = slid[x.dataset.slide] || 0;
  if (kept) { focused = was.id; scrollBy(0, was.getBoundingClientRect().top - y); return; }
  const now = focused && document.getElementById(focused);
  if (!now) return;
  if (typed !== null) now.value = typed;
  if (inside) scrollBy(0, now.getBoundingClientRect().top - y);
  now.focus({preventScroll: true});
}
/* Brings the form up to date without replacing it, so that a reader who is typing keeps the cursor. */
function refresh(form, fresh, active) {
  const old = [...form.querySelectorAll("input,button")], next = [...fresh.querySelectorAll("input,button")];
  if (old.length !== next.length) return false;
  old.forEach((x, i) => {
    const n = next[i];
    if (x.tagName === "BUTTON") { x.disabled = n.disabled; return; }
    x.id = n.id; x.setAttribute("aria-label", n.getAttribute("aria-label"));
    if (busy && x.dataset.sent !== undefined) return;
    const typing = x === active && x.value !== x.defaultValue && x.dataset.sent !== x.value;
    x.defaultValue = n.defaultValue;
    if (typing) return;
    delete x.dataset.sent;
    if (x.value !== n.defaultValue) x.value = n.defaultValue;
  });
  return true;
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
    h("strong", {class: "big"}, go.length ? `Sign ${go.length} of ${practice.proposals.length - signed.length} open proposals.${topDeal && topDeal.decision !== "sign" ? " The biggest is not among them." : ""}` : signed.length ? "Sign nothing more. No other proposal fits and pays." : "Sign none of these proposals."),
    a.contribution > 0 && h("p", {}, `${go.length ? list(go.map(d => d.name)) + (signed.length ? " with the signed work bring " : " together bring ") : "The signed work brings "}${money(a.contribution)} in 26 weeks, ${a.contractor_cost ? `after ${money(a.contractor_cost)} for contractors` : "with no contractors"}.`, gap > 0 && ` Signing the biggest fee first, and then what still fits, brings ${money(b.contribution)}.`),
    h("p", {class: "small soft"}, "The sum is fees less contractors. Own salaries are left out, because they are paid whichever proposals you sign.", a.proven ? "" : " The search stopped early. This is the best plan found, not a proven best."),
    go.length > 0 && h("button", {class: "main", disabled: busy, onclick: () => change(p => { for (const d of go) p.proposals.find(x => x.name === d.name).signed = d.start; }, true)}, go.length === 1 ? "Sign this one" : `Sign these ${go.length}`),
    go.length > 0 && h("span", {class: "small soft", style: "display:block;margin-top:6px"}, "Marks them as signed on this page only. Nothing is sent."));
}
function repair(r) {
  const text = r.kind === "move" ? [h("b", {}, "Move signed starts: "), list(Object.entries(r.starts).map(([n, s]) => `${n} to week ${s}`)) + ". ", r.beyond ? `That is ${r.beyond} ${r.beyond === 1 ? "week" : "weeks"} later than the client agreed, so it needs a call.` : "The client's window allows it.", r.cost ? ` It ${r.cost > 0 ? "adds" : "saves"} ${money(Math.abs(r.cost))} for contractors.` : " The cost stays the same."]
    : r.kind === "contractors" ? [h("b", {}, "Find contractors: "), list(Object.entries(r.hours_a_week).map(([n, x]) => `${x} more hours a week for the role ${n}`)) + `. That costs ${money(r.cost)}, if you can find them.`]
      : [h("b", {}, "Release one client: "), `give up ${r.name} and its fee of ${money(r.fee)}.`, r.cost < r.fee && ` ${money(r.fee - r.cost)} for contractors is then not needed.`];
  return h("div", {class: "repair"}, h("div", {style: "flex:1 1 260px"}, text), h("button", {disabled: busy, onclick: () => change(p => {
    if (r.kind === "move") for (const [n, s] of Object.entries(r.starts)) { const d = p.proposals.find(x => x.name === n); d.signed = s; d.latest = Math.max(d.latest, s); }
    if (r.kind === "contractors") for (const [n, x] of Object.entries(r.hours_a_week)) p.roles.find(q => q.name === n).contractor_hours += x;
    if (r.kind === "release") p.proposals = p.proposals.filter(d => d.name !== r.name);
  }, true)}, "Use this repair"));
}
function events() {
  const first = practice.roles[0], late = practice.running.find(r => r.name === "Marketplace launch") || practice.running[0];
  return h("section", {class: "card"}, h("h2", {}, "What if this happens?"), h("div", {class: "row"},
    late && late.weeks_left <= 22 && h("button", {id: "late", disabled: busy, onclick: () => change(p => { p.running.find(r => r.name === late.name).weeks_left += 4; }, true)}, `${late.name} ends 4 weeks later`),
    first.people > 0 && h("button", {id: "leaves", disabled: busy, onclick: () => change(p => { p.roles[0].people -= 1; }, true)}, `One ${first.name.toLowerCase()} leaves`),
    h("button", {id: "joins", disabled: busy, onclick: () => change(p => { p.roles[0].people += 1; }, true)}, `One ${first.name.toLowerCase()} joins`),
    past.length > 0 && h("button", {id: "undo", disabled: busy, onclick: () => change("undo", true)}, "Undo the last change")),
    h("p", {class: "small soft", style: "margin:8px 0 0"}, `Now: ${first.people} in the role ${first.name}. ${late ? `${late.name} has ${late.weeks_left} weeks left.` : ""} Press one and the plan is worked out again.`));
}
function deals() {
  return h("section", {class: "card"}, h("h2", {}, "Proposal by proposal"), h("div", {class: "scroll"}, h("table", {class: "steps"},
    h("thead", {}, h("tr", {}, ["Proposal", "Advice", "Fee and margin", "Why", "If you sign it anyway"].map(t => h("th", {}, t)))),
    h("tbody", {}, [...advice.deals].sort((a, b) => (a.start || 99) - (b.start || 99)).map(d => h("tr", {}, h("td", {}, h("strong", {}, d.name)),
      h("td", {}, h("span", {class: "tag " + TAG[d.decision][1]}, TAG[d.decision][0] + (d.start ? `, week ${d.start}` : ""))),
      h("td", {class: "small", style: "white-space:nowrap"}, money(d.fee), h("br"), `${d.margin}% at full cost`), h("td", {class: "small"}, d.reason), h("td", {class: "small", "data-t": d.start ? null : "If you sign it anyway"}, anyway(d))))))));
}
function anyway(d) {
  if (d.start) return "";
  if (!advice.fits) return "Choose a repair first.";
  if (!other) return "Working it out...";
  if (other.failed) return "Could not be worked out. Change a number to try again.";
  const x = other.anyway[d.name];
  if (!x) return "It cannot be done with these people.";
  if (!x.proven) return "Not compared. There are too many combinations to be sure.";
  return `${x.change < 0 ? `${money(-x.change)} less` : x.change > 0 ? `${money(x.change)} more` : "The same sum"} in 26 weeks.` + (x.drops.length ? ` You give up ${list(x.drops)}.` : "") + (x.adds.length ? ` ${list(x.adds)} would then fit.` : "") + (x.moves.length ? ` ${list(x.moves)} would start in another week.` : "") + (d.decision === "reprice" ? " It also stays under your margin floor." : "");
}
function hours() {
  return h("section", {class: "card"}, h("h2", {}, "Hours still free in each week"), h("p", {class: "small soft"}, "After running projects and the plan above. Yellow: nobody is free, and contractors fill what is below zero. Red: people are sold twice."), h("p", {class: "small soft wide"}, "Slide the table sideways to see all weeks."),
    h("div", {class: "scroll", "data-slide": "hours", tabindex: "0", role: "region", "aria-label": "Free hours for each week"}, h("table", {class: "grid"}, h("thead", {}, h("tr", {}, h("th", {}, "Week"), advice.left[practice.roles[0].name].map((_, i) => h("th", {}, String(i + 1))))),
      h("tbody", {}, practice.roles.map(r => h("tr", {}, h("td", {}, r.name), advice.left[r.name].map(n => h("td", {class: n < -r.contractor_hours ? "over" : n <= 0 ? "none" : ""}, String(n)))))))));
}
function hires() {
  if (!advice.fits || !other || !other.hires.length) return null;
  return h("section", {class: "card"}, h("h2", {}, "What would one more person bring?"), h("div", {class: "scroll"}, h("table", {class: "steps"}, h("thead", {}, h("tr", {}, ["Role", "Brings in 26 weeks", "Costs in 26 weeks", "Verdict", "What changes"].map(t => h("th", {}, t)))),
    h("tbody", {}, other.hires.map(x => h("tr", {}, h("td", {}, h("strong", {}, x.role)), h("td", {"data-t": "Brings in 26 weeks"}, x.proven ? money(x.gain) : "not compared"), h("td", {"data-t": "Costs in 26 weeks"}, money(x.salary)), h("td", {}, h("span", {class: "tag " + (x.proven && x.worth_it ? "ok" : "")}, !x.proven ? "not known" : x.worth_it ? "worth hiring" : "not now")),
      h("td", {class: "small"}, !x.proven ? "There are too many combinations to be sure." : x.signs.length || x.drops.length ? `${x.signs.length ? "You could sign " + list(x.signs) : ""}${x.drops.length ? `${x.signs.length ? " instead of " : "You would drop "}${list(x.drops)}` : ""}.` : x.gain > 0 ? "The same deals, with fewer contractors." : "Nothing. This role is not what holds you back.")))))),
    h("p", {class: "small soft", style: "margin-top:8px"}, "This counts a person who starts in week 1. It does not count the time to find one."));
}
function noteCard() {
  if (!advice.fits) return null;
  return h("section", {class: "card"}, h("h2", {}, "Note to the sales lead"), h("p", {class: "small soft"}, hasModel ? "A language model words the note. Code refuses it when a proposal or its start week is wrong, or when it uses a number that is not in the plan." : "No language model is connected here, so the note follows a fixed form."),
    h("button", {id: "note", disabled: busy, onclick: writeNote}, "Write the note"),
    note && h("div", {style: "margin-top:12px"}, h("p", {}, h("span", {class: "tag"}, note.source === "model" ? "Worded by a model, checked by code" : "Written by rules, no model"), " ", h("span", {class: "small soft"}, note.source === "model" ? `Model: ${note.note}.` : note.note)),
      h("p", {}, h("b", {}, "Sign: "), note.sign), h("p", {}, h("b", {}, "Not now: "), note.not_now)));
}
async function writeNote() {
  if (busy) return;
  const mine = turn;
  busy = true; note = null; error = ""; draw();
  try { const n = await call("/api/note", practice); if (mine === turn) note = n; } catch (e) { error = e.message; }
  if (mine === turn) { busy = false; draw(); }
}
/* Runs once for each typed value, on Enter or on leaving the field, also when the page was drawn anew in between. */
function once(run) {
  const go = e => {
    const x = e.target;
    if (drawing || x.value === x.defaultValue && !x.validity.badInput || x.dataset.sent === x.value) return;
    x.dataset.sent = x.value;
    /* Drawing now would take away the field or button the reader is on the way to. */
    pending = () => { pending = null; run(e); };
    if (!pressed) setTimeout(flush);
  };
  return {onchange: go, onblur: go};
}
function flush() { if (pending) pending(); }
addEventListener("pointerdown", () => { pressed = true; }, true);
for (const end of ["pointerup", "pointercancel"]) addEventListener(end, () => { pressed = false; setTimeout(flush, 50); }, true);
addEventListener("click", flush, true);
function numbers() {
  const field = (get, set, extra) => h("input", {type: "number", id: extra["aria-label"], value: get(practice), step: "any", ...extra, ...once(e => {
    const v = e.target.value.trim();
    if (v === "" || !Number.isFinite(Number(v))) { error = `${extra["aria-label"]}: write a number.`; draw(); return; }
    change(p => set(p, Number(v)));
  })});
  const roles = practice.roles.map(r => r.name);
  const table = (heads, rows) => h("div", {class: "scroll", "data-slide": heads[0]}, h("table", {class: "edit"}, h("thead", {}, h("tr", {}, heads.map(t => h("th", {}, t)))), h("tbody", {}, rows)));
  const cell = (label, get, set, extra) => h("td", {}, field(get, set, {"aria-label": label, min: 0, ...extra}));
  return h("section", {class: "card", id: "own"}, h("details", {open, ontoggle: e => { open = e.target.open; }}, h("summary", {}, "Your numbers: people, running projects and proposals"),
    h("label", {style: "margin:10px 0"}, "Margin floor for each deal, in %", field(p => p.margin_floor, (p, v) => { p.margin_floor = v; }, {"aria-label": "Margin floor", min: 0, max: 90, style: "width:100px"})),
    h("p", {class: "small soft wide"}, "Slide the tables sideways to see all columns."),
    h("h2", {}, "People"), table(["Role", "People", "Billable hours a week, each", "Own cost an hour, $", "Contractor rate an hour, $", "Contractor hours a week you can get"], practice.roles.map((r, i) => h("tr", {}, h("td", {}, r.name),
      [["people", "People"], ["hours", "Billable hours"], ["cost", "Own cost"], ["contractor_rate", "Contractor rate"], ["contractor_hours", "Contractor hours"]].map(([k, t]) => cell(`${t}, ${r.name}`, p => p.roles[i][k], (p, v) => { p.roles[i][k] = v; }))))),
    h("h2", {style: "margin-top:16px"}, "Running projects, hours a week"), table(["Project", "Weeks left", ...roles], practice.running.map((r, i) => h("tr", {}, h("td", {}, r.name), cell(`Weeks left, ${r.name}`, p => p.running[i].weeks_left, (p, v) => { p.running[i].weeks_left = v; }, {max: 26}),
      roles.map(n => cell(`${n}, ${r.name}`, p => p.running[i].hours[n] || 0, (p, v) => { p.running[i].hours[n] = v; }))))),
    h("h2", {style: "margin-top:16px"}, "Proposals, hours in all"), table(["Proposal", "Fee, $", "Weeks", "Earliest start", "Latest start", ...roles, ""], practice.proposals.map((d, i) => h("tr", {}, h("td", {}, h("input", {class: "name", value: d.name, maxlength: 80, id: `Name of proposal ${i + 1}`, "aria-label": `Name of proposal ${i + 1}`, ...once(e => { const v = e.target.value.trim(); change(p => { p.proposals[i].name = v; }); })})),
      [["fee", "Fee"], ["weeks", "Weeks"], ["earliest", "Earliest start"], ["latest", "Latest start"]].map(([k, t]) => cell(`${t}, ${d.name}`, p => p.proposals[i][k], (p, v) => { p.proposals[i][k] = v; })),
      roles.map(n => cell(`${n}, ${d.name}`, p => p.proposals[i].hours[n] || 0, (p, v) => { p.proposals[i].hours[n] = v; })),
      h("td", {}, h("button", {disabled: busy, onclick: () => change(p => { p.proposals.splice(i, 1); })}, "Remove"))))),
    h("button", {style: "margin-top:10px", disabled: busy || practice.proposals.length >= 9, onclick: () => change(p => { let n = 1; while (p.proposals.some(d => d.name === `New proposal ${n}`)) n++; p.proposals.push({name: `New proposal ${n}`, fee: 100000, weeks: 8, earliest: 1, latest: 12, signed: null, hours: Object.fromEntries(roles.map((r, i) => [r, i ? 160 : 80]))}); })}, "Add a proposal"),
    practice.proposals.length >= 9 && h("span", {class: "small soft"}, " Nine proposals is the limit here.")));
}
document.getElementById("reset").addEventListener("click", () => {
  if (practice) past = [...past.slice(-19), practice];
  practice = null; save();
  const before = past;
  advice = other = note = null; error = ""; busy = open = false; turn++; start(before);
});
document.getElementById("toOwn").addEventListener("click", () => { open = true; if (advice) draw(); });
async function start(before) {
  error = ""; draw();
  try {
    const mine = ++turn, s = await call("/api/sample");
    if (mine !== turn) return;
    hasModel = s.model;
    let kept = null;
    try { kept = JSON.parse(sessionStorage.getItem(KEY) || "null"); } catch { /* start from the sample */ }
    practice = kept && kept.practice || s.practice; past = before || kept && kept.past || [];
  } catch (e) { error = e.message; draw(); return; }
  await change(null);
}
start();
