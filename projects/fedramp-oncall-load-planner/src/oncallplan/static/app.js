"use strict";
const $ = (id) => document.getElementById(id);
let data = null; // the log, roster and rota settings in use
let view = null; // the last analysis
const NO_CHOICES = JSON.stringify({ changes: {}, signer: "", signed: {}, clear_name: "", clear_from: null });
let choices = JSON.parse(NO_CHOICES);
let open = new Set();
let sequence = 0;

function el(tag, props = {}, ...children) {
  const node = document.createElement(tag);
  for (const [key, value] of Object.entries(props)) node[key] = value;
  node.append(...children.filter((c) => c !== null && c !== false && c !== ""));
  return node;
}

const day = (iso) => new Date(iso + "T00:00:00Z").toLocaleDateString("en-US", { day: "numeric", month: "short", timeZone: "UTC" });
const pretty = (text) => text.replace(/\d{4}-\d{2}-\d{2}/g, day);
const plural = (n, thing) => `${n} ${thing}${n === 1 ? "" : "s"}`;
const request = () => ({ ...data, ...choices, limit: Number($("limit").value) });

async function post(path, body) {
  let response;
  try {
    response = await fetch(path, { method: "POST", headers: { "content-type": "application/json" }, body: JSON.stringify(body), signal: AbortSignal.timeout(45000) });
  } catch {
    throw new Error("The server did not answer. Your choices are kept. Try again in a moment.");
  }
  const json = await response.json().catch(() => ({}));
  if (!response.ok) {
    throw new Error((json.errors || [json.detail]).filter(Boolean).join("\n") || "The server could not answer. Try again in a moment.");
  }
  return json;
}

function fail(message) {
  $("error").textContent = message;
  $("error").hidden = !message;
}

// Only the newest answer is drawn, and a refused request leaves the last good state on screen.
async function analyse(change = () => {}) {
  if (!data) return reset();
  const before = JSON.stringify({ choices, data });
  change();
  const mine = ++sequence;
  try {
    const result = await post("/api/analyse", request());
    if (mine !== sequence) return true;
    view = { ...result, signer: choices.signer };
    fail("");
    $("dataErrors").replaceChildren();
    $("noteBox").hidden = true;
    draw();
    return true;
  } catch (error) {
    if (mine !== sequence) return false;
    ({ choices, data } = JSON.parse(before));
    if (view) {
      $("limit").value = view.limit;
      draw();
    }
    fail(error.message);
    $("error").scrollIntoView({ block: "nearest" });
    return false;
  }
}

function draw() {
  drawHeadline();
  drawRules();
  drawGrid();
  drawRota();
  $("terraform").textContent = view.terraform;
  $("download").disabled = !view.terraform;
  $("handoff").textContent = view.terraform ? "The Terraform holds only the changes that are ready to ship."
    : "No change is ready to ship, so there is no Terraform yet.";
}

function stat(value, label, detail, over) {
  return el("div", { className: "stat" + (over ? " over" : "") }, el("b", { textContent: value }), label, el("br"), el("span", { textContent: detail }));
}

// Only a finished solve proves that nobody can take a slot.
const EMPTY = () => (view.rota.proven ? "nobody can take" : "left empty");

function drawHeadline() {
  const cards = [];
  for (const [name, load] of Object.entries(view.load).sort().reverse()) {
    const label = name === "fedramp" ? "FedRAMP" : "Commercial";
    const detail = load.before === load.after ? `limit ${view.limit}, page log of ${view.log_span}`
      : `was ${load.before}, limit ${view.limit}`;
    cards.push(stat(`${load.after}`, `${label}: nights woken per week`, detail, load.after > view.limit));
  }
  const gaps = view.rota.unfilled;
  cards.push(stat(`${gaps.length}`, `${gaps.length === 1 ? "slot" : "slots"} in the next schedule ${EMPTY()}`,
    gaps.length ? `week of ${[...new Set(gaps.map((g) => day(g.week)))].join(", ")}` : `${plural(view.rota.weeks.length, "week")} covered`, gaps.length));
  $("headline").replaceChildren(...cards);
  $("decisions").replaceChildren(...view.decisions.map((d) => el("li", {},
    el("strong", { className: d.level, textContent: pretty(d.title) + "." }), " ", pretty(d.do), el("div", { textContent: pretty(d.why) }))));
}

// On a phone each row is a card, and the label stands in for the column heading.
function labelled(label, text, className = "") {
  const cell = el("td", { className, textContent: text });
  cell.dataset.label = label;
  return cell;
}

const PRESETS = [
  ["leave as it is", {}], ["page only after 5 min", { hold: 5 }], ["page only after 10 min", { hold: 10 }],
  ["page only after 15 min", { hold: 15 }], ["page only after 30 min", { hold: 30 }],
  ["group repeats within 30 min", { group: 30 }], ["group repeats within 60 min", { group: 60 }],
  ["group repeats within 240 min", { group: 240 }], ["ticket, not page", { ticket: true }], ["mute", { mute: true }],
];
const full = (c) => ({ hold: 0, group: 0, ticket: false, mute: false, ...c });
const same = (a, b) => JSON.stringify(full(a)) === JSON.stringify(full(b));

function picker(rule) {
  const options = [...PRESETS];
  for (const [text, change] of [[rule.recommended_text, rule.recommended], [rule.chosen_text, rule.chosen]]) {
    if (change && !options.some(([, c]) => same(c, change))) options.push([text, change]);
  }
  const select = el("select", { ariaLabel: `Change for ${rule.alert}` });
  options.forEach(([text, change], i) => {
    const suggested = rule.recommended && same(change, rule.recommended) ? "✓ " : "";
    select.append(el("option", { value: i, textContent: suggested + text, selected: same(change, rule.chosen) }));
  });
  select.onchange = () => analyse(() => { choices.changes[rule.key] = full(options[select.value][1]); });
  return select;
}

function outcome(rule) {
  const untouched = same(rule.chosen, {});
  if (untouched) {
    if (rule.recommended) return el("span", { className: "mute-text", textContent: `not changed. Safe option: ${rule.recommended_text}` });
    if (rule.every_time_action) return el("span", { className: "mute-text", textContent: "every page needed action: automate it" });
    return el("span", { className: "mute-text", textContent: `none of the ${view.settings_tried} settings tried is safe and quieter` });
  }
  const box = el("div", {}, el("div", { textContent: `${rule.pages} pages → ${rule.after}` + (rule.tickets ? `, ${plural(rule.tickets, "ticket")}` : "") }));
  for (const problem of rule.problems) box.append(el("div", { className: "bad-text", textContent: problem }));
  if (rule.waits_signoff) box.append(el("div", { className: "wait-text", textContent: "safe, but a FedRAMP security signal: waits for a security sign-off" }));
  if (rule.ships) box.append(el("div", { className: "ok-text", textContent: "safe: goes into the Terraform" + (rule.signed ? `, signed by ${view.signer}` : "") }));
  return box;
}

function pageLog(rule) {
  const head = el("tr", {}, ...["Page", "Fired (UTC)", "Local time", "Paged", "Open min", "What came of it", "Under this change"].map((t) => el("th", { textContent: t })));
  const rows = rule.log.map((p) => el("tr", { className: p.bad ? "bad-row" : "" },
    ...[p.id, p.fired_at, p.local, p.paged, p.open_min, p.outcome.replaceAll("_", " ") + (p.incident ? ` ${p.incident}` : ""), p.fate]
      .map((t) => el("td", { textContent: t }))));
  return el("tr", { className: "log" }, el("td", { colSpan: 5 }, el("div", { className: "scroll" }, el("table", { className: "pages" }, head, ...rows))));
}

function drawRules() {
  const head = el("tr", {}, ...["Alert", "Pages (real)", "Night pages", "Change", "Replay result"].map((t) => el("th", { textContent: t })));
  const rows = [];
  for (const rule of view.rules) {
    const toggle = el("button", { className: "link", textContent: open.has(rule.key) ? "hide pages" : "show pages" });
    toggle.onclick = () => { open.has(rule.key) ? open.delete(rule.key) : open.add(rule.key); drawRules(); };
    rows.push(el("tr", {},
      el("td", {}, el("span", { className: `tag ${rule.boundary}`, textContent: rule.boundary === "fedramp" ? "FedRAMP" : "commercial" }),
        el("strong", { textContent: rule.alert }), el("div", { className: "mute-text" }, `${rule.severity}${rule.security ? ", security signal" : ""} · `, toggle)),
      labelled("Pages (real)", `${rule.pages} (${rule.real})`),
      labelled("Night pages", rule.night),
      el("td", {}, picker(rule)),
      el("td", {}, outcome(rule))));
    if (open.has(rule.key)) rows.push(pageLog(rule));
  }
  $("rules").replaceChildren(head, ...rows);

  const t = view.totals;
  const changed = view.rules.some((r) => !same(r.chosen, {}));
  const blocked = view.rules.filter((r) => r.problems.length).length;
  const waiting = view.rules.filter((r) => r.waits_signoff).length;
  const signed = view.rules.filter((r) => r.signed);
  $("signRow").hidden = !waiting && !signed.length;
  $("signState").textContent = signed.length ? `Signed by ${view.signer}: ${signed.map((r) => `${r.alert}, ${r.chosen_text}`).join("; ")}.` : "";
  $("replay").hidden = !changed;
  $("replay").className = "banner " + (blocked ? "bad" : waiting ? "wait" : "good");
  if (!changed) return;
  const harm = [];
  if (t.proposed_lost) harm.push(`${plural(t.proposed_lost, "real page")} would never be sent`);
  if (t.proposed_late) harm.push(`${plural(t.proposed_late, "real page")} would arrive too late`);
  if (t.proposed_hidden) harm.push(`${plural(t.proposed_hidden, "real page")} would be hidden behind an earlier page`);
  if (t.proposed_incidents_lost.length) harm.push(`nobody would have been paged for ${t.proposed_incidents_lost.join(", ")}`);
  const text = [`With these changes ${t.pages} pages become ${t.proposed_pages}.`,
    harm.length ? `But ${harm.join(", and ")}.` : "No real page is lost, late or hidden."];
  if (blocked) text.push(`${plural(blocked, "change")} blocked.`);
  if (waiting) text.push(`${plural(waiting, "change")} to a FedRAMP security alert ${waiting === 1 ? "waits" : "wait"} for a sign-off.`);
  if (blocked || waiting) text.push(view.terraform ? `Ready to ship now: ${t.pages} pages become ${t.can_ship_pages}.` : "Nothing is ready to ship.");
  else text.push("All of it is ready to ship.");
  $("replay").textContent = text.join(" ");
}

function drawGrid() {
  const { days, rows } = view.grid;
  const head = el("tr", {}, el("th"), ...days.map((d) => el("th", { textContent: Number(d.slice(8)), title: day(d) })), el("th", { textContent: "nights" }));
  const body = rows.map((row) => el("tr", {},
    el("td", { className: "name" }, row.name, row.cleared ? el("span", { className: "tag fedramp", textContent: "cleared" }) : null),
    ...row.cells.map((cell, i) => {
      const [state, boundary] = cell.split(":");
      const mark = state === "woken" ? (boundary === "fedramp" ? "F" : "C") : state === "spared" ? "·" : "";
      const title = `${row.name}, night of ${day(days[i])}` + (state ? `: ${state} (${boundary})` : ": quiet");
      return el("td", {}, el("span", { className: "cell" + (state ? ` ${state}-${boundary}` : ""), textContent: mark, title }));
    }),
    el("td", { textContent: row.woken === row.before ? row.woken : `${row.before} → ${row.woken}` })));
  $("grid").replaceChildren(head, ...body);
}

function drawRota() {
  const names = Object.keys(view.cleared);
  const uncleared = names.filter((n) => !view.cleared[n] || n === choices.clear_name);
  const keep = $("clearName").value;
  $("clearName").replaceChildren(el("option", { value: "", textContent: "nobody" }), ...uncleared.map((n) => el("option", { value: n, textContent: n })));
  $("clearName").value = uncleared.includes(keep) ? keep : choices.clear_name;
  const chosenWeek = $("clearFrom").value;
  const weeks = view.rota.weeks.map((w) => w.week);
  $("clearFrom").replaceChildren(...weeks.map((w) => el("option", { value: w, textContent: day(w) })));
  const gap = view.rota.unfilled[0];
  $("clearFrom").value = weeks.includes(chosenWeek) ? chosenWeek : gap ? gap.week : weeks[0];

  const slots = [["fedramp_primary", "FedRAMP primary"], ["fedramp_secondary", "FedRAMP secondary"],
    ["commercial_primary", "Commercial primary"], ["commercial_secondary", "Commercial secondary"]];
  const head = el("tr", {}, el("th", { textContent: "Week of" }), ...slots.map(([, t]) => el("th", { textContent: t })), el("th", { textContent: "On leave" }));
  const body = view.rota.weeks.map((w) => el("tr", {}, labelled("Week of", day(w.week)),
    ...slots.map(([slot, title]) => {
      const name = w.slots[slot];
      const added = name === choices.clear_name && slot.startsWith("fedramp");
      return labelled(title, name || (view.rota.proven ? "nobody can take it" : "left empty"), !name ? "empty" : added ? "new" : "");
    }),
    labelled("On leave", w.away.join(", ") || "nobody", "mute-text")));
  $("rota").replaceChildren(head, ...body);
  const shifts = Object.entries(view.rota.shifts).map(([n, v]) => `${n}: ${v}`).join(" · ");
  const repeats = view.rota.back_to_back.map((b) => `${b.name} from ${day(b.week)}`).join(", ");
  $("shifts").textContent = `Weeks on call out of ${weeks.length}: ${shifts}.` + (repeats ? ` Primary two weeks running: ${repeats}.` : " Nobody is primary two weeks running.") +
    (view.rota.proven ? "" : " The solver ran out of time: this is the best rota found, not proven to be the best possible.");
}

async function reset() {
  let sample;
  try {
    sample = await (await fetch("/api/sample", { signal: AbortSignal.timeout(45000) })).json();
  } catch {
    return fail("The sample data did not load. Press Reset sample data to try again.");
  }
  $("limit").value = sample.limit;
  data = { pages_csv: sample.pages_csv, roster_csv: sample.roster_csv, start: sample.start, weeks: sample.weeks };
  choices = JSON.parse(NO_CHOICES);
  open = new Set();
  $("signer").value = "";
  $("clearName").replaceChildren();
  $("clearFrom").replaceChildren();
  $("pagesCsv").value = data.pages_csv;
  $("rosterCsv").value = data.roster_csv;
  $("start").value = data.start;
  $("weeks").value = data.weeks;
  $("pagesFile").value = "";
  $("rosterFile").value = "";
  await analyse();
}

$("reset").onclick = reset;
$("limit").onchange = () => {
  const value = $("limit").value;
  if (value !== "" && Number(value) >= 0 && Number(value) <= 7) return analyse();
  if (view) $("limit").value = view.limit;
  fail("The limit must be a number of nights from 0 to 7.");
};
$("mute").onclick = () => analyse(() => {
  choices.changes = Object.fromEntries(view.noisiest.map((key) => [key, full({ mute: true })]));
});
$("safe").onclick = () => analyse(() => {
  choices.changes = Object.fromEntries(view.rules.filter((r) => r.recommended).map((r) => [r.key, r.recommended]));
});
$("clear").onclick = () => analyse(() => { choices.changes = {}; });
// A sign-off covers the changes on screen now. A later, different change needs its own.
$("sign").onclick = () => {
  const name = $("signer").value.trim();
  if (!name) return fail("Type the name of the person who signs off, then press Record sign-off.");
  if (!/^[\p{L}\p{N}_ .'’-]+$/u.test(name)) return fail("The sign-off name may hold letters, digits, spaces and . ' - only.");
  return analyse(() => {
    choices.signer = name;
    choices.signed = Object.fromEntries(view.rules.filter((r) => r.waits_signoff || r.signed).map((r) => [r.key, r.chosen]));
  });
};
$("signer").onkeydown = (event) => { if (event.key === "Enter") $("sign").click(); };
$("rebuild").onclick = () => analyse(() => {
  choices.clear_name = $("clearName").value;
  choices.clear_from = choices.clear_name ? $("clearFrom").value : null;
});
$("note").onclick = async () => {
  $("note").disabled = true;
  $("note").textContent = "Writing the note…";
  const mine = sequence;
  try {
    const note = await post("/api/note", request());
    if (mine !== sequence) return;
    $("noteSource").textContent = note.source === "model" ? `Written by a language model (${note.label}) and checked by code against the facts.`
      : `Rule-based note. ${note.why}`;
    $("noteText").textContent = pretty(note.text);
    $("noteBox").hidden = false;
    fail("");
  } catch (error) {
    fail(error.message);
  } finally {
    $("note").disabled = false;
    $("note").textContent = "Write the Monday note";
  }
};
$("download").onclick = () => {
  const link = el("a", { href: URL.createObjectURL(new Blob([view.terraform], { type: "text/plain" })), download: "alarm_routing.tf" });
  link.click();
  URL.revokeObjectURL(link.href);
};
for (const [input, target] of [["pagesFile", "pagesCsv"], ["rosterFile", "rosterCsv"]]) {
  $(input).onchange = async () => {
    const file = $(input).files[0];
    if (!file) return;
    if (file.size > 600000) return fail("That file is larger than 600 KB.");
    $(target).value = await file.text();
  };
}
$("check").onclick = async () => {
  const weeks = Number($("weeks").value);
  $("dataErrors").replaceChildren();
  if (!$("start").value || !Number.isInteger(weeks) || weeks < 1 || weeks > 8) {
    $("dataErrors").replaceChildren(el("li", { textContent: "Give a start date and 1 to 8 whole weeks." }));
    return;
  }
  const ok = await analyse(() => {
    data = { pages_csv: $("pagesCsv").value, roster_csv: $("rosterCsv").value, start: $("start").value, weeks };
    choices = JSON.parse(NO_CHOICES);
    open = new Set();
    $("signer").value = "";
    $("clearName").replaceChildren();
    $("clearFrom").replaceChildren();
  });
  if (ok) window.scrollTo({ top: 0 });
  else $("dataErrors").replaceChildren(...$("error").textContent.split("\n").map((line) => el("li", { textContent: line })));
};

reset();
