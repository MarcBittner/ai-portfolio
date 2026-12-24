"use strict";
const $ = (id) => document.getElementById(id);
let data = null; // the log, roster and rota settings in use
let view = null; // the last analysis
let choices = { changes: {}, signer: "", clear_name: "", clear_from: null };
let open = new Set();
let sequence = 0;

function el(tag, props = {}, ...children) {
  const node = document.createElement(tag);
  for (const [key, value] of Object.entries(props)) node[key] = value;
  node.append(...children.filter((c) => c !== null && c !== false && c !== ""));
  return node;
}

const day = (iso) => new Date(iso + "T00:00:00Z").toLocaleDateString("en-GB", { day: "numeric", month: "short", timeZone: "UTC" });
const request = () => ({ ...data, ...choices, limit: Number($("limit").value) });

async function post(path, body) {
  const response = await fetch(path, { method: "POST", headers: { "content-type": "application/json" }, body: JSON.stringify(body) });
  const json = await response.json().catch(() => ({}));
  if (!response.ok) {
    throw new Error((json.errors || [json.detail]).filter(Boolean).join("\n") || `the server answered ${response.status}`);
  }
  return json;
}

function fail(message) {
  $("error").textContent = message;
  $("error").hidden = !message;
}

// Only the newest answer is drawn, and a refused request leaves the last good state on screen.
async function analyse(change = () => {}) {
  const before = JSON.stringify({ choices, data });
  change();
  const mine = ++sequence;
  try {
    const result = await post("/api/analyse", request());
    if (mine !== sequence) return true;
    view = result;
    fail("");
    $("dataErrors").replaceChildren();
    $("noteBox").hidden = true;
    draw();
    return true;
  } catch (error) {
    if (mine !== sequence) return false;
    ({ choices, data } = JSON.parse(before));
    fail(error.message);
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
}

function stat(value, label, detail, over) {
  return el("div", { className: "stat" + (over ? " over" : "") }, el("b", { textContent: value }), label, el("br"), el("span", { textContent: detail }));
}

function drawHeadline() {
  const cards = [];
  for (const [name, load] of Object.entries(view.load).sort().reverse()) {
    const label = name === "fedramp" ? "FedRAMP" : "Commercial";
    const detail = load.before === load.after ? `limit ${view.limit}, from the last ${view.log_weeks} weeks`
      : `was ${load.before}, limit ${view.limit}`;
    cards.push(stat(`${load.after}`, `${label}: nights woken per on-call week`, detail, load.after > view.limit));
  }
  const gaps = view.rota.unfilled;
  cards.push(stat(`${gaps.length}`, gaps.length === 1 ? "rota slot nobody can take" : "rota slots nobody can take",
    gaps.length ? `week of ${[...new Set(gaps.map((g) => day(g.week)))].join(", ")}` : `next ${view.rota.weeks.length} weeks covered`, gaps.length));
  $("headline").replaceChildren(...cards);
  $("decisions").replaceChildren(...view.decisions.map((d) => el("li", {},
    el("strong", { className: d.level, textContent: d.title }), " ", d.do, el("div", { textContent: d.why }))));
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
    return el("span", { className: "mute-text", textContent: "no change is both safe and quieter" });
  }
  const box = el("div", {}, el("div", { textContent: `${rule.pages} pages → ${rule.after}` + (rule.tickets ? `, ${rule.tickets} tickets` : "") }));
  for (const problem of rule.problems) box.append(el("div", { className: "bad-text", textContent: problem }));
  if (rule.ships) box.append(el("div", { className: "ok-text", textContent: "safe: goes into the Terraform" }));
  return box;
}

function pageLog(rule) {
  const head = el("tr", {}, ...["Page", "Fired (UTC)", "Local", "Paged", "Open min", "What came of it", "Under this change"].map((t) => el("th", { textContent: t })));
  const rows = rule.log.map((p) => el("tr", { className: p.bad ? "bad-row" : "" },
    ...[p.id, p.fired_at, p.local, p.paged, p.open_min, p.outcome.replace("_", " ") + (p.incident ? ` ${p.incident}` : ""), p.fate]
      .map((t) => el("td", { textContent: t }))));
  return el("tr", {}, el("td", { colSpan: 5 }, el("div", { className: "scroll" }, el("table", { className: "pages" }, head, ...rows))));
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
      el("td", { textContent: `${rule.pages} (${rule.real})` }),
      el("td", { textContent: rule.night }),
      el("td", {}, picker(rule)),
      el("td", {}, outcome(rule))));
    if (open.has(rule.key)) rows.push(pageLog(rule));
  }
  $("rules").replaceChildren(head, ...rows);

  const t = view.totals;
  const changed = view.rules.some((r) => !same(r.chosen, {}));
  const bad = view.rules.filter((r) => r.problems.length).length;
  $("replay").hidden = !changed;
  const harmful = t.proposed_lost + t.proposed_late + t.proposed_hidden > 0;
  $("replay").className = "banner " + (harmful ? "bad" : "good");
  if (!changed) return;
  const harm = [];
  if (t.proposed_lost) harm.push(`${t.proposed_lost} real pages would never be sent`);
  if (t.proposed_late) harm.push(`${t.proposed_late} would arrive too late`);
  if (t.proposed_hidden) harm.push(`${t.proposed_hidden} would hide inside a noise page`);
  if (t.proposed_incidents_lost.length) harm.push(`incident ${t.proposed_incidents_lost.join(", ")} would have paged nobody`);
  let text = `As proposed: ${t.pages} pages become ${t.proposed_pages}. `;
  text += harm.length ? harm.join("; ") + ". " : "No real page is lost, late or hidden. ";
  if (bad) text += `${bad} change(s) may not ship. `;
  text += `May ship today: ${t.pages} pages become ${t.can_ship_pages}.`;
  $("replay").textContent = text;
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
  const body = view.rota.weeks.map((w) => el("tr", {}, el("td", { textContent: day(w.week) }),
    ...slots.map(([slot]) => {
      const name = w.slots[slot];
      const added = name === choices.clear_name && slot.startsWith("fedramp");
      return el("td", { className: !name ? "empty" : added ? "new" : "", textContent: name || "nobody can take it" });
    }),
    el("td", { className: "mute-text", textContent: w.away.join(", ") })));
  $("rota").replaceChildren(head, ...body);
  const shifts = Object.entries(view.rota.shifts).map(([n, v]) => `${n}: ${v}`).join(" · ");
  const repeats = view.rota.back_to_back.map((b) => `${b.name} from ${day(b.week)}`).join(", ");
  $("shifts").textContent = `Weeks on call out of ${weeks.length}: ${shifts}.` + (repeats ? ` Primary two weeks running: ${repeats}.` : " Nobody is primary two weeks running.") +
    (view.rota.proven ? "" : " The solver ran out of time: this is the best rota found, not proven to be the best possible.");
}

async function reset() {
  const sample = await (await fetch("/api/sample")).json();
  $("limit").value = sample.limit;
  data = { pages_csv: sample.pages_csv, roster_csv: sample.roster_csv, start: sample.start, weeks: sample.weeks };
  choices = { changes: {}, signer: "", clear_name: "", clear_from: null };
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
$("limit").onchange = () => analyse();
$("mute").onclick = () => analyse(() => {
  choices.changes = Object.fromEntries(view.noisiest.map((key) => [key, full({ mute: true })]));
});
$("safe").onclick = () => analyse(() => {
  choices.changes = Object.fromEntries(view.rules.filter((r) => r.recommended).map((r) => [r.key, r.recommended]));
});
$("clear").onclick = () => analyse(() => { choices.changes = {}; });
$("sign").onclick = () => analyse(() => { choices.signer = $("signer").value.trim(); });
$("rebuild").onclick = () => analyse(() => {
  choices.clear_name = $("clearName").value;
  choices.clear_from = choices.clear_name ? $("clearFrom").value : null;
});
$("note").onclick = async () => {
  $("note").disabled = true;
  const mine = sequence;
  try {
    const note = await post("/api/note", request());
    if (mine !== sequence) return;
    $("noteSource").textContent = note.source === "model" ? `Written by a language model (${note.label}) and checked by code against the facts.`
      : `Rule-based note. ${note.why}`;
    $("noteText").textContent = note.text;
    $("noteBox").hidden = false;
    fail("");
  } catch (error) {
    fail(error.message);
  } finally {
    $("note").disabled = false;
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
  const ok = await analyse(() => {
    data = { pages_csv: $("pagesCsv").value, roster_csv: $("rosterCsv").value, start: $("start").value, weeks: Number($("weeks").value) };
    choices = { changes: {}, signer: "", clear_name: "", clear_from: null };
    open = new Set();
    $("signer").value = "";
    $("clearName").replaceChildren();
    $("clearFrom").replaceChildren();
  });
  if (ok) window.scrollTo({ top: 0 });
  else $("dataErrors").replaceChildren(...$("error").textContent.split("\n").map((line) => el("li", { textContent: line })));
};

reset().catch((error) => fail(`Could not load the sample: ${error.message}`));
