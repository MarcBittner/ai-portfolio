const KEY = "hr-sync-lockout-check-2";
const MATCH = { email: "Work email", number: "Employee number", number_email: "Employee number, then work email" };
const UNKNOWN = { suspend: "Close it", leave: "Leave it open" };
const HARM = { lockout: "Locked out", mixed: "Second or wrong account", open: "Stays open", stops: "Something stops" };
const ACTION = { close: "Close", number: "Write employee number", reopen: "Reopen", create: "New account" };
const STATUS = { waiting: "Not sent", unknown: "Sent, no answer", done: "Done, read back", found: "Found done, not sent again", refused: "Refused" };
const DECIDED = { link: "Same person", contractor: "Contractor", service: "Kept, has an owner", left: "Close", hold: "Held", address: "New address", handover: "Handed over", row: "Active row used" };
const SAYS = { same_person: "the same person under a new name", contractor: "a contractor who still works here", service: "a shared or system account", left: "somebody who has left", nothing: "nothing" };
const ASK = new Set(["unproven", "two_people", "end_date", "not_in_hr", "service"]);
const SUBMIT = { contractor: "Add to contractor list", service: "Keep it open", address: "Use this address", handover: "Handed over" };
const SHOWN = 200;

const main = document.getElementById("main");
const errorBox = document.getElementById("error");
let state = null, result = null, busy = 0;
let open = null, answers = {}, limit = {}, kept = true;

function h(tag, props = {}, ...kids) {
  const e = document.createElement(tag);
  for (const [k, v] of Object.entries(props)) {
    if (v === undefined || v === null || v === false) continue;
    if (k === "on") for (const [n, f] of Object.entries(v)) e.addEventListener(n, f);
    else if (k === "class") e.className = v;
    else if (k in e && k !== "list") e[k] = v;
    else e.setAttribute(k, v);
  }
  e.append(...kids.flat(3).filter((x) => x !== null && x !== undefined && x !== false && x !== ""));
  return e;
}
const button = (text, act, kind = "") => h("button", { type: "button", class: kind, on: { click: act } }, text);
const count = (n, one, many = one + "s") => `${n} ${n === 1 ? one : many}`;
/** A table that a phone shows as one block per row, each cell under its own label. */
function grid(heads, rows, kind = "") {
  rows.forEach((x) => [...x.cells].forEach((c, i) => { c.dataset.label = heads[i]; }));
  return h("table", { class: kind }, h("thead", {}, h("tr", {}, heads.map((x, i) => h("th", { class: rows[0] ? rows[0].cells[i].className : "" }, x)))), h("tbody", {}, rows));
}
const nextDay = (d) => new Date(Date.parse(d + "T00:00:00Z") + 864e5).toISOString().slice(0, 10);
const longDay = (d) => { const t = new Date(d + "T00:00:00Z"); return isNaN(t) ? d : t.toLocaleDateString("en-US", { weekday: "long", month: "long", day: "numeric", year: "numeric", timeZone: "UTC" }); };

function fail(text) {
  errorBox.textContent = text;
  errorBox.hidden = !text;
  if (text) errorBox.scrollIntoView({ block: "nearest" });
}

async function send(path, body) {
  let r;
  try {
    r = await fetch(path, body === undefined ? {} : { method: "POST", headers: { "content-type": "application/json" }, body: JSON.stringify(body), signal: AbortSignal.timeout(30000) });
  } catch {
    throw Object.assign(new Error("The server did not answer. Your work is kept in this tab. Try again in a few seconds."), { silent: true });
  }
  if (r.ok) return r;
  let text = "";
  try { text = (await r.json()).error; } catch { /* not JSON */ }
  throw new Error(text || `The server refused the request (${r.status}). Try again.`);
}
const post = async (path, body) => (await send(path, body)).json();

/** Runs one action at a time; a second press while it works does nothing. */
async function act(work) {
  if (busy) return;
  busy = 1;
  main.querySelectorAll("button").forEach((b) => { b.disabled = true; });
  fail("");
  try { await work(); } catch (e) { fail(e.message); }
  busy = 0;
  draw();
}

const kase = () => ({ hr: state.hr, directory: state.directory, day: state.day, rules: state.rules, decisions: state.decisions });
function save() {
  try { sessionStorage.setItem(KEY, JSON.stringify(state)); kept = true; } catch { sessionStorage.removeItem(KEY); kept = false; }
}

/** Tries a changed state on the server and keeps the old one if it is refused. */
const change = (patch) => act(async () => {
  const before = state;
  state = { ...state, run: null, night: null, ...patch };
  try { result = await post("/api/check", kase()); save(); } catch (e) { state = before; throw e; }
});
const decideAll = (list) => {
  const slot = (d) => d.target + (d.kind === "handover" ? "|h" : "");
  const fresh = new Set(list.map(slot));
  return change({ decisions: [...state.decisions.filter((d) => !fresh.has(slot(d))), ...list] });
};

async function fresh() {
  const s = await post("/api/sample");
  return { ...s, rules: { match: "email", unknown: "suspend" }, decisions: [], brake: 3, silent: false, run: null, night: null, own: false };
}

/* Step 1 */
function headline() {
  const c = result.counts;
  if (!c.wrong) return ["go", state.decisions.length || result.held.length ? "Ready for the first sync." : "Ready. Nobody would be locked out."];
  const what = c.lockout ? `lock out ${count(c.lockout, "account")} still in use` : c.open ? `leave ${count(c.open, "account")} open that nobody will close`
    : c.mixed ? `make ${count(c.mixed, "second or mixed-up account")}` : `stop ${count(c.stops, "thing")} that still ${c.stops === 1 ? "runs" : "run"}`;
  return ["bad", `Do not switch it on yet. The first sync would ${what}.`];
}

function names(list) {
  return list.length > 6 ? `${list.slice(0, 5).join(", ")} and ${list.length - 5} more` : list.join(", ");
}

function advice() {
  const a = result.advice;
  if (a) {
    return [
      h("p", {}, h("b", {}, "Start with the rule. "), `Match by ${MATCH[a.match].toLowerCase()}. ${a.unknown === "leave" ? "Leave accounts with no HR row open" : "Close accounts with no HR row"}. Then ${a.wrong} go wrong instead of ${result.counts.wrong}.`),
      h("p", { class: "small" }, a.fixes.length ? `Fixes ${names(a.fixes)}.` : "", a.adds.length ? ` New trouble with ${names(a.adds)}.` : " No new trouble."),
      h("div", { class: "row" }, button("Use these rules", () => change({ rules: { match: a.match, unknown: a.unknown } }))),
    ];
  }
  if (result.counts.wrong) {
    return [h("p", {}, "No other rule does better. What is left has to be decided account by account, below. Or hold them: the sync skips held accounts until you decide."),
      h("div", { class: "row" }, button("Hold all that are left", holdRest, "quiet"))];
  }
  const closes = result.changes.filter((c) => c.action === "close").length;
  return [h("p", {}, `It closes ${count(closes, "account")}. ${result.held.length ? `${result.held.length} held. ${heldText()}` : "Nothing is held back."}`),
    h("div", { class: "row" }, h("button", { type: "button", on: { click: () => { location.hash = "run"; } } }, "Go to the first sync"))];
}
/** What holding costs: open doors, and new people who cannot start. */
function heldText() {
  const stay = result.held.filter((x) => x.open).length, hires = result.held.filter((x) => x.target.startsWith("new:")).map((x) => x.name);
  return [stay && `${count(stay, "account")} ${stay === 1 ? "stays" : "stay"} open until you decide.`,
    hires.length && `${names(hires)} ${hires.length === 1 ? "works" : "work"} here and ${hires.length === 1 ? "gets" : "get"} no account until you decide.`].filter(Boolean).join(" ");
}
const holdRest = () => decideAll(result.findings.map((f) => ({ kind: "hold", target: f.target })));

function tiles() {
  const c = result.counts;
  const t = (n, text) => h("div", { class: n ? "tile hot" : "tile" }, h("b", {}, String(n)), h("span", {}, text));
  return h("div", { class: "tiles" }, t(c.lockout, "in use, but the sync closes it"), t(c.mixed, "get a second or a wrong account"),
    t(c.open, "stay open, nobody will close them"), t(c.stops, "leaver, but something runs on it"));
}

function rules() {
  const pick = (key, title, all) => h("fieldset", {}, h("legend", {}, title), Object.entries(all).map(([v, text]) =>
    h("label", {}, h("input", { type: "radio", name: key, value: v, checked: state.rules[key] === v, on: { change: () => change({ rules: { ...state.rules, [key]: v } }) } }), text)));
  const row = (c) => h("tr", { class: c.current ? "current" : "" },
    h("td", {}, MATCH[c.match]), h("td", {}, UNKNOWN[c.unknown]), h("td", { class: "num" }, h("b", {}, String(c.wrong))),
    ["lockout", "mixed", "open", "stops"].map((k) => h("td", { class: "num" }, String(c[k]))));
  return h("section", {}, h("h2", {}, "The rules of the sync"), h("div", { class: "panel rules" },
    h("div", {}, pick("match", "Match an HR row to an account by", MATCH), pick("unknown", "Account with no HR row", UNKNOWN)),
    h("div", {}, h("p", { class: "small" }, "All six rule sets on these files, with your decisions so far. One account can go wrong in two ways."),
      h("div", { class: "scroll" }, grid(["Match by", "No HR row", "Accounts that go wrong", "Locked out", "Second or wrong", "Stays open", "Something stops"],
        result.compare.map(row), "compare")))));
}

function facts(title, list) {
  return h("div", { class: "side" }, h("h3", {}, title), list.length ? list.map((o) => h("dl", {}, Object.entries(o).filter(([, v]) => v !== "")
    .map(([k, v]) => [h("dt", {}, k), h("dd", {}, String(v))]))) : h("p", {}, title === "HR says" ? "No row for this account." : "No account yet."));
}

function choice(f, o, hint) {
  const main = f.options.indexOf(o) === 0 ? "" : "quiet";
  const decide = (extra = {}) => decideAll([{ kind: o.kind, target: f.target, ...(o.worker ? { worker: o.worker } : {}), ...extra }]);
  if (!["contractor", "service", "handover", "address"].includes(o.kind)) return button(o.label, () => decide(), o.kind === "hold" || main ? "quiet" : "");
  const form = h("form", { class: "row end", on: { submit: (e) => {
    e.preventDefault();
    const d = Object.fromEntries(new FormData(form));
    decide(d);
  } } });
  if (o.kind === "address") {
    form.append(h("label", { class: "field" }, "New address", h("input", { type: "email", name: "email", required: true, maxLength: 200, placeholder: "name@company.example" })));
  } else {
    const byName = result.workers.find((w) => hint && w.name === hint.by);
    form.append(h("label", { class: "field" }, "Owner", h("select", { name: "owner", required: true }, h("option", { value: "" }, "Choose who answers for it"),
      result.workers.map((w) => h("option", { value: w.number, selected: byName === w }, `${w.name}${w.department ? ", " + w.department : ""}`)))));
    if (o.kind === "contractor") form.append(h("label", { class: "field" }, "End date", h("input", { type: "date", name: "until", required: true, min: nextDay(state.day), value: (hint && hint.until) || "" })));
  }
  form.append(h("button", { type: "submit", class: main }, SUBMIT[o.kind]));
  return form;
}

function ticket(f) {
  const a = answers[f.target];
  if (!a) return h("div", { class: "row" }, button("What do the tickets say?", () => act(async () => {
    answers[f.target] = await post("/api/tickets", { ...kase(), target: f.target, tickets: state.tickets || "" });
  }), "quiet"));
  const who = a.source === "model" ? "Read by a language model. The quote was checked against the ticket." :
    a.dropped ? `Read by fixed rules. The model was not used: ${a.dropped}.` : "Read by fixed rules, no language model.";
  return h("div", { class: "ticket" }, a.says === "nothing" ? h("p", {}, a.read ? `${count(a.read, "ticket")} on this name, but none says what the account is. Ask the manager, or hold it.` : "No ticket names this account. Ask the manager, or hold it.")
    : [h("p", {}, `“${a.quote}”`), h("p", { class: "small" }, `${a.ticket}, ${a.date}, from ${a.by}`),
      h("p", {}, "Reads as ", h("b", {}, SAYS[a.says]), a.until ? `, until ${a.until}. Date and sender are filled in below. You decide.` : ". You decide.")],
  h("p", { class: "small" }, who));
}

function card(f) {
  const shown = open === f.target;
  const box = h("div", { class: shown ? "card open" : "card" }, h("button", { type: "button", "aria-expanded": String(shown), on: { click: () => { open = shown ? null : f.target; draw(); } } },
    h("b", {}, f.name), h("span", { class: "title" }, f.title), f.harms.map((x) => h("span", { class: `tag ${x}` }, HARM[x]))));
  if (!shown) return box;
  const forms = f.options.filter((o) => !["contractor", "service", "handover", "address"].includes(o.kind));
  const long = f.options.filter((o) => !forms.includes(o));
  const fields = long.map((o) => [h("p", { class: "small" }, o.label), choice(f, o, answers[f.target])]);
  const buttons = h("div", { class: "row" }, forms.map((o) => choice(f, o)));
  box.append(h("div", { class: "body" }, h("p", {}, f.why),
    h("div", { class: "sides" }, facts("Directory says", f.facts.account ? [f.facts.account] : []), facts("HR says", f.facts.hr)),
    ASK.has(f.cause) ? ticket(f) : null,
    forms[0] === f.options[0] ? [buttons, fields] : [fields, buttons]));
  return box;
}

function more(key, list, draw1) {
  const n = limit[key] || (key === "cards" ? 40 : SHOWN);
  const rest = list.length - n;
  return [list.slice(0, n).map(draw1), rest > 0 ? { rest, act: () => { limit[key] = n * 3; draw(); } } : null];
}

function problems() {
  if (!result.findings.length) return null;
  const [cards, rest] = more("cards", result.findings, card);
  const sure = result.findings.filter((f) => f.cause === "no_match");
  return h("section", {}, h("h2", {}, `Decide these ${result.findings.length}`),
    h("p", { class: "small" }, "Each one shows both files side by side and why the sync gets it wrong."),
    sure.length > 1 ? h("div", { class: "row" }, button(`Tie all ${sure.length} that number or address and name already prove`, () => decideAll(sure.map((f) => ({ kind: "link", target: f.target, worker: f.options[0].worker }))), "quiet")) : null,
    cards, rest ? button(`Show more (${rest} left)`, rest.act, "link") : null);
}

function decided() {
  if (!state.decisions.length) return null;
  const owner = (n) => (result.workers.find((w) => w.number === n) || { name: n }).name;
  const [rows, rest] = more("decided", state.decisions, (d) => h("tr", {}, h("td", {}, d.target.replace(/^new:/, "New hire ")), h("td", {}, DECIDED[d.kind]),
    h("td", {}, [d.worker && `HR number ${d.worker}`, d.email, d.owner && `${owner(d.owner)} answers for it`, d.until && `until ${d.until}`].filter(Boolean).join(", ")),
    h("td", {}, button("Take back", () => change({ decisions: state.decisions.filter((x) => x !== d) }), "link"))));
  return h("section", {}, h("h2", {}, `Decided (${state.decisions.length})`), h("div", { class: "panel scroll" }, grid(["Account", "Decision", "Details", ""], rows)),
  rest ? button(`Show more (${rest} left)`, rest.act, "link") : null,
  result.hr_corrections.length ? h("p", { class: "small" }, `HR has to correct ${count(result.hr_corrections.length, "work email", "work emails")}. The list is in the record below.`) : null);
}

function plan() {
  const [rows, rest] = more("plan", result.changes, (c) => h("tr", {}, h("td", {}, ACTION[c.action]), h("td", {}, h("b", {}, c.name), h("br"), c.account), h("td", {}, c.why)));
  return h("section", {}, h("h2", {}, "Everything the first sync would change"), h("div", { class: "panel" },
    h("details", { open: limit.planOpen, on: { toggle: (e) => { limit.planOpen = e.target.open; } } }, h("summary", {}, `${count(result.changes.length, "change")} on ${count(result.accounts, "account")}`),
      result.changes.length ? h("div", { class: "scroll" }, grid(["Change", "Account", "Because"], rows)) : null,
      rest ? button(`Show more (${rest.rest} left)`, rest.act, "link") : null),
    h("div", { class: "row" }, button("Download the record (CSV)", record, "quiet"))));
}

const record = () => act(async () => {
  const blob = await (await send("/api/record", kase())).blob();
  const a = h("a", { href: URL.createObjectURL(blob), download: "sync-dry-run.csv" });
  a.click();
  setTimeout(() => URL.revokeObjectURL(a.href), 5000);
});

function dry() {
  const [kind, text] = headline();
  return [h("section", { class: `verdict ${kind}` }, h("strong", {}, text),
    h("p", {}, `${state.own ? "Your files" : "A sample company"}: ${count(result.open_accounts, "open account")} and ${count(result.hr_rows, "HR row")}, on ${longDay(state.day)}. ${result.counts.wrong ? `${count(result.counts.wrong, "account goes", "accounts go")} wrong.` : ""}`),
    advice()), tiles(), problems(), decided(), rules(), plan()];
}

/* Step 2 */
function steps(list) {
  const mark = { done: "good", found: "good", refused: "lockout", unknown: "" };
  const [rows, rest] = more("steps", list, (s) => h("tr", {}, h("td", {}, ACTION[s.action]), h("td", {}, h("b", {}, s.name), s.name ? h("br") : null, s.account),
    h("td", {}, h("span", { class: `tag ${mark[s.status] ?? "plain"}` }, STATUS[s.status])), h("td", { class: "small" }, s.call ? `${s.call} ${s.answer}` : "")));
  return [h("div", { class: "panel scroll" }, grid(["Change", "Account", "State", "SCIM call"], rows)),
    rest ? button(`Show more (${rest.rest} left)`, rest.act, "link") : null];
}

function first() {
  if (!result.ready) {
    return h("section", { class: "verdict bad" }, h("strong", {}, `Not yet: ${count(result.counts.wrong, "account goes", "accounts go")} wrong.`),
      h("p", {}, "The sync starts when each of them is decided or held. Held accounts are skipped, so the rest can go today."),
      h("div", { class: "row" }, button("Hold all that are left", holdRest), h("button", { type: "button", class: "quiet", on: { click: () => { location.hash = "dry"; } } }, "Back to the list")));
  }
  const r = state.run;
  if (!r) {
    const n = (a) => result.changes.filter((c) => c.action === a).length;
    if (!result.changes.length) return h("section", { class: "verdict go" }, h("strong", {}, "Nothing to change."), h("p", {}, "The directory already matches HR under these rules."));
    return h("section", { class: "verdict go" }, h("strong", {}, `Ready: ${count(result.changes.length, "change")}.`),
      h("p", {}, `${[[n("close"), "to close"], [n("number"), "to get an employee number"], [n("reopen"), "to reopen"], [n("create"), "new"]].filter(([x]) => x).map(([x, t]) => `${x} ${t}`).join(", ")}. ${result.held.length ? `${result.held.length} held and skipped.` : ""}`),
      h("p", { class: "small" }, "Leavers who signed in last are closed first. Each change is read back before it counts as done. The directory is a small SCIM server inside this app. No real account is touched."),
      h("p", {}, h("label", {}, h("input", { type: "checkbox", checked: state.silent, on: { change: (e) => { state.silent = e.target.checked; save(); } } }), "Let the directory go silent after 3 changes")),
      h("div", { class: "row" }, button("Run first sync", () => act(async () => {
        state.run = await post("/api/run", { ...kase(), stop_after: state.silent ? 3 : null });
        state.night = null;
        save();
      }))));
  }
  const n = (...s) => r.steps.filter((x) => s.includes(x.status)).length;
  if (r.status === "stopped") {
    return [h("section", { class: "verdict stop" }, h("strong", {}, `The directory stopped answering. ${n("done", "found")} of ${r.steps.length} changes are proven.`),
      h("p", {}, `${n("unknown")} was sent and got no answer: it may or may not have happened. ${n("waiting")} were not sent. Sending everything again would be a guess, so the next run reads each account first.`),
      h("div", { class: "row" }, button("Read back and resume", () => act(async () => {
        const again = await post("/api/resume", { directory: r.directory, day: state.day, steps: r.steps });
        state.run = { ...again, sentBefore: r.sent };
        save();
      })))), steps(r.steps)];
  }
  const found = n("found");
  return [h("section", { class: r.status === "done" ? "verdict go" : "verdict bad" }, h("strong", {}, r.status === "done" ? `First sync is done. All ${r.steps.length} changes were read back.` : `${n("refused")} of ${r.steps.length} changes were refused.`),
    h("p", {}, `${found ? `${found} had already happened before the silence, so ${found === 1 ? "it was" : "they were"} not sent again. ` : ""}${result.held.length ? `${result.held.length} still held. ${heldText()}` : ""}`),
    h("div", { class: "row" }, h("button", { type: "button", on: { click: () => { location.hash = "nights"; } } }, "Go to the nights after"),
      button("Start over from the dry run", () => { state.run = state.night = null; save(); location.hash = "dry"; draw(); }, "quiet"))), steps(r.steps)];
}

/* Step 3 */
const nightCase = (hr, mode) => ({ ...kase(), hr, yesterday: state.hr, directory: state.run.directory, day: nextDay(state.day), brake: state.brake, mode });
const runNight = (hr, mode = "check") => async () => {
  const before = state.night;
  const r = await post("/api/night", nightCase(hr, mode));
  look = true;
  state.night = { ...r, hr, mode, undone: null, kept: mode === "left_only" && before ? before.closures.filter((c) => c.reason === "missing").length : 0 };
  save();
};

function nights() {
  if (!state.run || state.run.status === "stopped") {
    return h("section", { class: "verdict stop" }, h("strong", {}, "The first sync comes first."), h("p", {}, "The nights start from the directory as the first sync leaves it."),
      h("div", { class: "row" }, h("button", { type: "button", on: { click: () => { location.hash = "run"; } } }, "Go to the first sync")));
  }
  const made = (kind) => act(async () => {
    const { hr } = await post("/api/tomorrow", { yesterday: state.hr, directory: state.run.directory, day: nextDay(state.day), kind });
    await runNight(hr)();
  });
  const brake = h("input", { type: "number", min: 0, max: 5000, step: 1, value: state.brake, id: "brake", on: { change: (e) => {
    const v = Number(e.target.value);
    if (e.target.value === "" || !Number.isInteger(v) || v < 0 || v > 5000) { e.target.value = state.brake; fail("The brake is a whole number from 0 to 5000."); return; }
    fail(""); state.brake = v; state.night = null; save(); draw();
  } } });
  const file = h("input", { type: "file", accept: ".csv,text/csv,.txt", hidden: true, on: { change: (e) => { const f = e.target.files[0]; if (f) act(async () => { await runNight(await readFile(f))(); }); } } });
  return [h("section", { class: "panel" }, h("h3", {}, "From now on it runs every night, and nobody looks at it"),
    h("p", {}, "The brake is what stands between a broken HR file and a locked-out department."),
    h("div", { class: "row end" }, h("label", { class: "field" }, "Stop when more than this many accounts would close", brake)),
    h("p", { class: "small" }, `The busiest day in the HR file in the last year had ${count(result.busiest_day, "leaver")}. A lower brake stops normal nights, a higher one lets more damage through. Each night below starts from the directory after the first sync.`),
    h("div", { class: "row" }, button("HR file arrives cut off", () => made("short")), button("Normal night, two leavers", () => made("normal"), "quiet"),
      button("Load tomorrow's HR file", () => file.click(), "quiet"), file)), state.night ? nightResult(state.night) : null];
}

function nightResult(n) {
  const missing = n.closures.filter((c) => c.reason === "missing"), left = n.closures.filter((c) => c.reason === "left");
  const file = h("p", { class: "small" }, `HR rows yesterday: ${n.rows_before}. Tonight: ${n.rows}.`);
  const table = n.closures.length ? h("div", { class: "panel scroll" }, grid(["Would close", "Because"],
    n.closures.slice(0, SHOWN).map((c) => h("tr", {}, h("td", {}, h("b", {}, c.name), h("br"), c.account), h("td", {}, c.reason === "missing" ? "The row is gone from the HR file" : c.why)))),
  n.closures.length > SHOWN ? h("p", { class: "small" }, `And ${n.closures.length - SHOWN} more.`) : null) : null;
  const held = n.asks.filter((x) => x.held), noted = n.asks.filter((x) => !x.held);
  const list = (title, all) => all.length ? h("section", { class: "panel" }, h("h3", {}, title), all.slice(0, SHOWN).map((x) => h("p", {}, h("b", {}, x.name), ". ", x.why)),
    all.length > SHOWN ? h("p", { class: "small" }, `And ${all.length - SHOWN} more.`) : null) : null;
  const asks = [list(`Left alone tonight, ${held.length} to decide. This is what the sync would do without you:`, held), list("Also look at", noted)];
  if (n.status === "stopped" && !n.steps.length) {
    return [h("section", { class: "verdict stop" }, h("strong", {}, `The brake held. ${n.closures.length} accounts would close, the limit is ${n.brake}. Nothing was changed.`), file,
      missing.length ? h("p", {}, `${missing.length} would close only because their row is gone. ${n.shared}`) : h("p", {}, "HR marks all of them as left. The brake is too low for a night like this."),
      h("div", { class: "row" }, missing.length && left.length ? button("Close only those HR marks as left", () => act(runNight(n.hr, "left_only"))) : null,
        button(`Let all ${n.closures.length} through`, () => act(runNight(n.hr, "anyway")), "danger"))), asks, table];
  }
  if (n.undone) return [h("section", { class: "verdict go" }, h("strong", {}, `${count(n.undone.steps.length, "account")} reopened and read back.`), h("p", {}, left.length ? `${names(left.map((c) => c.name))} ${left.length === 1 ? "stays" : "stay"} closed, because HR says so. ` : "", n.mode === "check" ? "Now lower the brake." : "Now ask HR for a complete file.")), steps(n.undone.steps)];
  if (n.status === "refused") return [h("section", { class: "verdict bad" }, h("strong", {}, `${n.steps.filter((s) => s.status === "refused").length} of ${n.steps.length} changes were refused.`), file), asks, steps(n.steps)];
  if (missing.length && n.mode !== "left_only") {
    return [h("section", { class: "verdict bad" }, h("strong", {}, `${count(missing.length, "person", "people")} without a row in tonight's file ${missing.length === 1 ? "is" : "are"} locked out.`), file,
      h("p", {}, `${n.mode === "check" ? `The brake of ${n.brake} let it through. ` : ""}${n.shared}`),
      h("div", { class: "row" }, button(`Reopen the ${missing.length} without a row`, () => act(async () => { state.night = { ...n, undone: await post("/api/undo", { directory: n.directory, accounts: missing.map((c) => c.account) }) }; look = true; save(); })))), asks, steps(n.steps)];
  }
  const open1 = n.missing_left_open;
  return [h("section", { class: open1 ? "verdict stop" : "verdict go" }, h("strong", {}, left.length ? `${count(left.length, "leaver")} closed, nobody locked out.` : "Nobody closed tonight."), file,
    n.kept ? h("p", {}, `${count(n.kept, "account")} without a row ${n.kept === 1 ? "was" : "were"} left alone. Ask HR for a complete file before the next night.`) : null,
    open1 ? h("p", {}, `${open1} more ${open1 === 1 ? "person has" : "people have"} no row any more. Your rule leaves them open. If one of them has really left, nothing here will tell you.`) : null), asks, n.steps.length ? steps(n.steps) : null];
}

/* Files */
async function readFile(f) {
  if (f.size > 2_000_000) throw new Error(`${f.name} is larger than 2 MB.`);
  return f.text();
}

function files() {
  const area = (key, title, note) => {
    const t = h("textarea", { spellcheck: false, value: state[key] || "", id: `text-${key}`, "aria-label": title });
    const pick = h("input", { type: "file", accept: ".csv,text/csv,.txt", hidden: true, on: { change: async (e) => { const f = e.target.files[0]; if (!f) return; try { t.value = await readFile(f); fail(""); } catch (x) { fail(x.message); } } } });
    return [t, h("section", { class: "panel" }, h("h3", {}, title), h("p", { class: "small" }, note), t, h("div", { class: "row" }, button("Load a CSV file", () => pick.click(), "quiet"), pick))];
  };
  const [hr, a] = area("hr", "HR export", "Needs: Employee ID, First Name, Last Name, Work Email, Worker Status. Better with: Worker Type, Start Date, Last Day, Department, Location, Manager.");
  const [dir, b] = area("directory", "Directory export", "Needs: Email, First Name, Last Name, State. Better with: Employee ID, Last Sign-in, Created, Aliases, Department, Used By.");
  const [tix, c] = area("tickets", "Help desk tickets (optional)", "Needs: Ticket, Text. Better with: Date, From. When a language model is connected, tickets about the account you ask for, and that account's facts, are sent to it.");
  const day = h("input", { type: "date", value: state.day, required: true });
  return [h("section", {}, h("p", {}, "Paste, edit or load your own exports. Up to 5,000 rows each. The server reads them for one answer and keeps nothing. This tab remembers them until you close it.")),
    h("div", { class: "row end" }, h("label", { class: "field" }, "Day of the first sync", day), button("Check these files", () => act(async () => {
      const before = state;
      state = { ...state, hr: hr.value, directory: dir.value, tickets: tix.value, day: day.value, decisions: [], run: null, night: null, own: true };
      try { result = await post("/api/check", kase()); } catch (e) { state = before; keep = [hr.value, dir.value, tix.value, day.value]; throw e; }
      answers = {}; open = null; limit = {}; keep = null; save(); location.hash = "dry";
    }))), h("p", { class: "small" }, "Decisions start empty for new files."), a, b, c];
}
let keep = null, look = false;

function draw() {
  if (!state || !result) return;
  const page = ({ "#run": "run", "#nights": "nights", "#files": "files" })[location.hash] || "dry";
  document.querySelectorAll("nav a").forEach((a) => { if (a.hash === `#${page}`) a.setAttribute("aria-current", "page"); else a.removeAttribute("aria-current"); });
  const view = { dry, run: first, nights, files }[page]();
  main.replaceChildren(...[view].flat(4).filter(Boolean));
  if (page === "files" && keep) {
    ["hr", "directory", "tickets"].forEach((k, i) => { document.getElementById(`text-${k}`).value = keep[i]; });
    main.querySelector("input[type=date]").value = keep[3];
  }
  if (look) { look = false; const v = main.querySelector(".verdict"); if (v) v.scrollIntoView({ block: "nearest" }); }
  document.getElementById("foot").textContent = `${state.own ? "Your files." : "The sample company, its people and tickets are invented."} Nothing here connects to a real HR system or directory.${kept ? "" : " These files are too large for this tab to keep over a reload."}`;
}

window.addEventListener("hashchange", () => { fail(""); keep = null; draw(); window.scrollTo(0, 0); });
document.getElementById("reset").addEventListener("click", () => act(async () => {
  const s = await fresh();
  const before = state;
  state = s;
  try { result = await post("/api/check", kase()); } catch (e) { state = before; throw e; }
  answers = {}; open = null; limit = {}; keep = null; save(); location.hash = "dry";
}));

(async () => {
  try {
    const old = JSON.parse(sessionStorage.getItem(KEY) || "null");
    if (old && old.hr) { state = old; result = await post("/api/check", kase()); }
  } catch (e) {
    state = null;
    // No answer is no reason to put the sample over the reader's work.
    if (e.silent) { fail(e.message); main.replaceChildren(button("Try again", () => location.reload())); return; }
  }
  try {
    if (!result) { state = await fresh(); result = await post("/api/check", kase()); }
    draw();
  } catch (e) {
    fail(e.message);
    main.replaceChildren(button("Try again", () => location.reload()));
  }
})();
