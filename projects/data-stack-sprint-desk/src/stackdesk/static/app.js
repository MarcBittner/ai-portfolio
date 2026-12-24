const $ = (id) => document.getElementById(id);
const usd = (v) => (v < -0.5 ? "−$" : "$") + Math.abs(Math.round(v)).toLocaleString("en-US");
const day = (iso) => new Date(`${iso}T12:00:00Z`).toLocaleDateString("en-GB", { day: "numeric", month: "long", year: "numeric", timeZone: "UTC" });
const plural = (n, word) => `${n} ${word}${n === 1 ? "" : "s"}`;
const fresh = () => ({ files: {}, choices: { priority: "trust", window_days: 45, hours: {}, answers: {}, pins: {}, stop_anyway: [] } });
const KEEP = ["unique_id", "resource_type", "name", "label", "type", "owner", "package_name", "fqn", "database", "schema", "alias",
  "identifier", "source_name", "attached_node", "meta", "depends_on"];
const FILES = {
  "manifest.json": "dbt lineage and exposures, from target/manifest.json. SQL text is removed in this browser before it is sent.",
  "query_history.csv": "What ran, on which warehouse, and whether it failed. One or two weeks.",
  "reads.csv": "Who read which table on which day. A year, so that a quarterly reader shows.",
  "connector_usage.csv": "Paid rows and sync frequency for each connector table, for one month.",
  "warehouses.csv": "Name, size and auto-suspend, from SHOW WAREHOUSES.",
  "team.yaml": "People, free hours, what they know, prices and effort. Edit it below.",
};
const EXPORT_SQL = `-- query_history.csv: no query text leaves your account
SELECT start_time, end_time, warehouse_name, user_name, execution_status,
       REGEXP_SUBSTR(query_text, '"node_id": *"([^"]+)"', 1, 1, 'e') AS node_id,
       REGEXP_SUBSTR(query_text, '(MERGE|COPY|INSERT) +INTO +([A-Za-z0-9_$".]+)', 1, 1, 'ie', 2) AS loaded_table,
       error_message
FROM snowflake.account_usage.query_history
WHERE start_time > dateadd(day, -7, current_timestamp()) AND warehouse_name IS NOT NULL;

-- reads.csv
SELECT to_date(query_start_time) AS read_day, user_name, o.value:"objectName"::string AS object_name, count(*) AS reads
FROM snowflake.account_usage.access_history, LATERAL FLATTEN(base_objects_accessed) o
WHERE query_start_time > dateadd(day, -365, current_timestamp())
GROUP BY 1, 2, 3;`;

let state = fresh(), plan = null, selected = null, turn = 0, teamText = "", sampleTeam = "";

/* A reload or the back button brings the visitor's work back. Files too large for the tab's store are left out. */
const STORE = "sprint-desk";
function remember() {
  try { sessionStorage.setItem(STORE, JSON.stringify(state)); } catch { try { sessionStorage.removeItem(STORE); } catch { /* no store */ } }
}
function recall() {
  try { return JSON.parse(sessionStorage.getItem(STORE)); } catch { return null; }
}

function h(tag, props = {}, ...kids) {
  const e = document.createElement(tag);
  for (const [k, v] of Object.entries(props)) {
    if (k.startsWith("on")) e.addEventListener(k.slice(2), v);
    else if (k === "text") e.textContent = v;
    else if (v !== false && v != null) e.setAttribute(k, v);
  }
  e.append(...kids.flat(Infinity).filter((x) => x != null && x !== ""));
  return e;
}
function s(tag, props, text) {
  const e = document.createElementNS("http://www.w3.org/2000/svg", tag);
  for (const [k, v] of Object.entries(props)) e.setAttribute(k, v);
  if (text != null) e.textContent = text;
  return e;
}
const fill = (id, ...kids) => $(id).replaceChildren(...kids.flat(Infinity).filter((x) => x != null && x !== ""));

async function post(path) {
  let r;
  try {
    r = await fetch(path, { method: "POST", headers: { "content-type": "application/json" }, body: JSON.stringify(state), signal: AbortSignal.timeout(60000) });
  } catch { throw new Error("The server did not answer. Your choices are still here; try again."); }
  const data = await r.json().catch(() => ({}));
  if (!r.ok) throw new Error(typeof data.detail === "string" ? data.detail : `The server answered ${r.status}.`);
  return data;
}
function fail(message) { $("error").hidden = !message; $("error").textContent = message || ""; }

/* Applies a change, asks for the new plan, and puts the old choices back if the server refuses them. */
async function change(edit) {
  const before = structuredClone(state), was = plan, mine = ++turn;
  edit?.(state);
  document.querySelector("main").classList.add("busy");
  try {
    const next = await post("/api/plan");
    if (mine !== turn) return true;
    plan = next;
    fail("");
    remember();
    render();
    if (edit) moved(was);
    return true;
  } catch (e) {
    if (mine === turn) { state = before; fail(e.message); if (plan) render(); else retry(); }
    return false;
  } finally { if (mine === turn) document.querySelector("main").classList.remove("busy"); }
}

function retry() {
  fill("headline", h("p", { text: "The sprint could not be worked out." }), h("button", { text: "Try again", onclick: start }));
}

/* Most buttons change rows that are off the screen, so say what moved. */
function moved(was) {
  const box = $("moved"), titles = (p) => new Map(p.items.filter((i) => i.chosen).map((i) => [i.id, i.title]));
  box.hidden = !was || plan.broken.length > 0;
  if (box.hidden) return;
  const a = titles(was), b = titles(plan), list = (from, to) => [...from].filter(([k]) => !to.has(k)).map(([, t]) => t).join("; ");
  const came = list(b, a), went = list(a, b), same = Math.round(was.bill_after) === Math.round(plan.bill_after);
  box.replaceChildren(h("p", {}, h("b", { text: same ? `The bill after this sprint stays ${usd(plan.bill_after)}.` : `The bill after this sprint: ${usd(was.bill_after)} before, ${usd(plan.bill_after)} now.` }),
    came ? ` In: ${came}.` : "", went ? ` Out: ${went}.` : "", came || went ? "" : " The work in it stays the same."),
  h("div", { class: "buttons" }, h("button", { class: "quiet", text: "Show the sprint", onclick: () => { box.hidden = true; $("sprint").scrollIntoView({ behavior: "smooth" }); } }),
    h("button", { class: "quiet", text: "Close", onclick: () => { box.hidden = true; } })));
}
/* A number field: refuses what is not a number in range and shows the old value again. */
const number = (props, what, save) => h("input", { type: "number", ...props, onchange: (e) => {
  const v = e.target.valueAsNumber;
  if (v >= props.min && v <= props.max) return save(v);
  e.target.value = props.value;
  fail(`${what}: enter a number from ${props.min} to ${props.max}.`);
} });

const money = (v, cap, bold) => h("div", { class: `num${v < -0.5 ? " up" : ""}` }, h("span", { class: "cap", text: cap }),
  v == null ? "–" : bold ? h("b", { text: usd(v) }) : usd(v));

const every = (x) => (x < 1 ? `${Math.round(x * 60)} min` : `${x} h`);
function evidence(i) {
  if (i.kind === "stop") return [i.last_read ? `Last read on ${day(i.last_read)}.` : "Nobody has read it, or anything built from it, in the reads file.",
    i.failures ? `It failed ${plural(i.failures, "time")} this week and nobody was waiting for it.` : ""].join(" ");
  if (i.kind === "anyway") return "You stopped this although it is read.";
  if (i.kind === "slow-load") return `Readers are promised data no older than ${i.promise} h. A load every ${every(i.to_hours)} leaves ${every(i.promise - i.to_hours)} for the build.`;
  if (i.kind === "slow-build") return `Every reader of these is promised ${i.promise} h or more.${i.saving_alone < -0.5 ? " Done alone it raises the bill: longer runs overlap less while other jobs keep the warehouse on." : ""}`;
  if (i.kind === "setting") return "Only pipelines use this warehouse, so no person waits while it starts again.";
  return `${i.late_for.join(", ")}: ${i.hours_late} h later than promised this week${i.late_now ? ", and late right now" : ""}. Failed ${plural(i.failures, "time")}.${i.error ? ` Error: ${i.error}` : ""}`;
}
const TAGS = { stop: "Stop", anyway: "Stop", "slow-load": "Slow", "slow-build": "Slow", setting: "Set", fix: "Fix" };
const pin = (i, v) => change((st) => { if (v == null) delete st.choices.pins[i]; else st.choices.pins[i] = v; });
function pick(id) {
  selected = selected === id ? null : id;
  render();
  if (selected) $("detail").scrollIntoView({ block: "nearest", behavior: "smooth" });
}
const title = (id, text) => h("button", { class: "name", text, "aria-expanded": String(selected === id), onclick: () => pick(id) });

function headline() {
  const fixes = plan.items.filter((i) => i.kind === "fix"), done = fixes.filter((i) => i.chosen), left = fixes.filter((i) => !i.chosen);
  const names = (list) => [...new Set(list.flatMap((i) => i.late_for))].join(" and ");
  const o = plan.other, gap = o.saving - plan.saving;
  const label = { trust: "Repairs first", money: "Savings first" };
  const lateFor = (n) => plan.items.find((i) => i.id === `fix:${n}`)?.late_for ?? [n], own = Object.keys(state.files).length;
  $("guide").hidden = own > 0;
  fill("headline",
    h("p", { class: "hint", text: `${own ? "Your files" : "Sample data of an invented company"}, as of ${day(plan.today)}. ${plan.days} days of queries, scaled to a month of 30.4 days.` }),
    h("p", { class: "big", text: `The stack costs ${usd(plan.bill)} a month. This sprint takes it to ${usd(plan.bill_after)}` +
      (plan.broken.length ? `, but ${plan.broken.map((b) => b.name).join(" and ")} would break${left.length ? `, and the ${names(left)} stays late` : ""}.`
        : done.length ? ` and repairs the ${names(done)}${done.some((i) => i.late_now) ? ", which is out of date right now" : ""}${left.length ? `. The ${names(left)} stays late` : ""}.`
          : left.length ? `, but the ${names(left)} stays late.` : ". No reader loses a number.") }),
    h("p", {}, "The usual estimate, each job's share of running time and rows, promises a saving of ", h("b", { text: usd(plan.share_total) }),
      ". Running the same week again with these changes saves ", h("b", { text: usd(Math.round(plan.bill) - Math.round(plan.bill_after)) }), "."),
    h("p", { class: "hint", text: Math.abs(gap) < 1 ? `${label[o.priority]} would give the same saving.` : `${label[o.priority]} would save ${usd(Math.abs(gap))} ${gap >= 0 ? "more" : "less"} a month and ` +
      (o.left_broken.length ? `leave the ${[...new Set(o.left_broken.flatMap(lateFor))].join(" and ")} late.` : fixes.length ? "repair what is late." : "has nothing to repair.") }),
    plan.warnings.map((w) => h("p", { class: "warn", text: w })));
}

function controls() {
  const p = state.choices.priority;
  const choice = (v, text) => h("button", { text, "aria-pressed": String(p === v), onclick: () => change((st) => { st.choices.priority = v; }) });
  fill("controls", h("div", { class: "buttons" }, "Hours go to", choice("trust", "Repairs first"), choice("money", "Savings first")),
    h("label", {}, "Unused means not read for ", number({ min: 7, max: 300, value: state.choices.window_days }, "Days not read",
      (v) => change((st) => { st.choices.window_days = Math.round(v); })), " days"),
    Object.keys(state.choices.pins).length ? h("button", { class: "quiet", text: "Undo my picks", onclick: () => change((st) => { st.choices.pins = {}; }) }) : "");
}

function itemRow(i) {
  const act = i.kind === "anyway" ? h("button", { class: "quiet", text: "Put it back", onclick: () => back(i.id.slice(7)) })
    : i.chosen ? h("button", { class: "quiet", text: "Take out", onclick: () => pin(i.id, false) })
      : h("button", { class: "quiet", text: i.pinned === false ? "Allow again" : i.pinned ? "Undo Put in" : "Put in",
        onclick: () => pin(i.id, i.pinned == null ? true : null) });
  const why = `${i.pinned ? "You put it in, but it does not fit. " : ""}${i.why_not}`;
  return h("div", { class: `row${selected === i.id ? " on" : ""}${i.kind === "fix" ? " unpriced" : ""}` },
    h("span", { class: `tag ${TAGS[i.kind].toLowerCase()} ${i.kind}`, text: TAGS[i.kind] }),
    h("div", { class: "what" }, title(i.id, i.title), h("p", { text: i.chosen ? evidence(i) : why })),
    money(i.share_of_bill, "Usual estimate"), money(i.kind === "fix" ? null : i.saving_alone, "Done alone"),
    money(i.kind === "fix" ? null : i.saving_in_plan, "In this plan", true),
    h("div", { class: "who", text: i.who.length ? i.who.map((w) => `${w.name} ${w.hours}\u00a0h`).join(" + ") : `needs ${i.hours} h` }),
    h("div", { class: "act" }, act));
}
const heads = (first, ...cols) => h("div", { class: "row head" }, h("span"), h("span", { text: first }), ...cols.map((c) => h("span", { class: "num", text: c })), h("span", { text: "Who" }), h("span"));
const COLS = ["Usual estimate", "Bill drops, done alone", "Bill drops, in this plan"];

function sprint() {
  const on = plan.items.filter((i) => i.chosen), off = plan.items.filter((i) => !i.chosen);
  const order = plan.priority === "trust" ? ["anyway", "fix"] : ["anyway"];
  on.sort((a, b) => order.includes(b.kind) - order.includes(a.kind) || (b.saving_in_plan ?? 0) - (a.saving_in_plan ?? 0));
  fill("sprint", h("h2", { text: "This sprint" }),
    h("p", { class: "hint", text: "Dollars a month. Jobs share warehouses, so one job's saving depends on what else changes. Take a row out and watch the others move." }),
    heads("Work and evidence", ...COLS), on.length ? on.map(itemRow) : h("p", { text: "Nothing fits the hours, or nothing is worth them." }));
  const kept = plan.harmless.map((x) => h("div", { class: "row plain" }, h("div", { class: "what" }, h("b", { text: `Leave ${x.name} alone` }),
    h("p", { text: `Failed ${plural(x.failures, "time")}, and the next run repaired it before any reader was late. It keeps its pace: run less often, one failure would show. ${x.error}` }))));
  fill("rest", h("h2", { text: "Not this sprint" }), heads("Work and reason", ...COLS), off.map(itemRow), kept);
}

const back = (id) => change((st) => { st.choices.stop_anyway = st.choices.stop_anyway.filter((x) => x !== id); });
const anyway = (id) => { selected = id; return change((st) => { if (!st.choices.stop_anyway.includes(id)) st.choices.stop_anyway.push(id); }).then(() => { if (plan.broken.length) $("broken").scrollIntoView({ block: "center", behavior: "smooth" }); }); };

function readerRow(r) {
  const text = r.state === "seasonal" ? `Last read on ${day(r.last_read)}. It is read for a few days at an even pace, next around ${day(r.next_read)}.`
    : `Last read on ${day(r.last_read)}${r.declared ? "" : ", but no exposure in dbt says so"}. ${r.promise_written ? `Promised data no older than ${r.promise} h.` : `Nobody wrote down how fresh it must be, so ${r.promise} h is assumed.`}`;
  return h("div", { class: `row short${selected === r.id ? " on" : ""}` },
    h("div", { class: "what" }, title(r.id, r.name), h("p", { text: text + (r.nodes.length ? "" : " It shares every table with another reader, so stopping it frees nothing.") })),
    money(r.share_of_bill, "Usual estimate"), money(r.saving_alone, "Bill would drop"),
    h("div", { class: "act" }, r.stopped ? h("button", { text: "Put it back", onclick: () => back(r.id) })
      : r.nodes.length ? h("button", { class: "quiet", text: "Stop anyway", onclick: () => anyway(r.id) }) : ""));
}

function kept() {
  const trap = plan.readers.filter((r) => !r.declared || r.state === "seasonal"), rest = plan.readers.filter((r) => !trap.includes(r));
  const head = () => h("div", { class: "row short head" }, h("span"), h("span", { class: "num", text: "Usual estimate" }), h("span", { class: "num", text: "Bill would drop" }), h("span"));
  const answer = (id, v) => change((st) => { if (v) st.choices.answers[id] = v; else delete st.choices.answers[id]; });
  const asks = plan.questions.map((q) => h("div", { class: `row short${selected === q.id ? " on" : ""}` },
    h("div", { class: "what" }, title(q.id, `${q.owner}: is ${q.name} still needed?`),
      h("p", { text: `${q.last_read ? `Last opened on ${day(q.last_read)}` : "Never opened in the reads file"}. It is declared in dbt, so it stays until its owner answers.` })),
    money(q.share_of_bill, "Usual estimate"), money(q.saving_alone, "Bill would drop"),
    h("div", { class: "act buttons" }, h("button", { text: "Not needed", "aria-pressed": String(q.answer === "drop"), onclick: () => answer(q.id, "drop") }),
      h("button", { text: "Keep it", "aria-pressed": String(q.answer === "keep"), onclick: () => answer(q.id, "keep") }),
      q.answer ? h("button", { class: "quiet", text: "Clear", onclick: () => answer(q.id, null) }) : "")));
  fill("kept", asks.length ? [h("h2", { id: "ask", text: "Ask before you decide" }), h("p", { class: "hint", text: "Record the owner's answer and the sprint is worked out again." }), head(), asks, h("br")] : "",
    h("h2", { id: "hidden", text: "Looks unused, is not" }),
    trap.length ? [h("p", { class: "hint", text: "No dashboard is declared for these, or nobody opened them lately. They still have a reader." }), head(), trap.map(readerRow)]
      : h("p", { class: "hint", text: "No hidden or seasonal reader was found." }),
    rest.length ? h("details", { open: rest.some((r) => r.stopped || r.id === selected) ? "" : null }, h("summary", { text: `${plural(rest.length, "reader")} declared in dbt and read lately` }), rest.map(readerRow)) : "");
}

function broken() {
  if (!plan.broken.length) return fill("broken");
  fill("broken", h("h2", { text: `This plan breaks ${plural(plan.broken.length, "reader")}` }),
    plan.broken.map((b) => h("p", { text: `${b.name}: last read ${b.last_read ? `on ${day(b.last_read)}` : "on no known day"}${b.next_read ? `, next expected around ${day(b.next_read)}` : ""}, by ${b.users.join(", ") || b.owner}. Owner: ${b.owner}.` })),
    h("p", { text: "The change set and the note are locked until this is put back." }),
    h("div", { class: "buttons" }, h("button", { text: "Put everything back", onclick: () => change((st) => { st.choices.stop_anyway = []; }) })));
}

function lineage(nodes, focus, readers) {
  const up = (start) => { const seen = new Set(start), todo = [...start]; while (todo.length) for (const p of nodes[todo.pop()]?.parents ?? []) if (!seen.has(p)) { seen.add(p); todo.push(p); } return seen; };
  const kids = {};
  for (const [n, v] of Object.entries(nodes)) for (const p of v.parents) (kids[p] ??= []).push(n);
  const down = new Set(focus), todo = [...focus];
  while (todo.length) for (const c of kids[todo.pop()] ?? []) if (!down.has(c)) { down.add(c); todo.push(c); }
  const show = [...up([...down])].filter((n) => nodes[n]);
  if (!show.length) return "";
  if (show.length > 60) return h("p", { class: "hint", text: `${show.length} tables are involved, too many to draw. The change set lists them.` });
  const depth = {}, level = (n) => (depth[n] ??= Math.max(-1, ...nodes[n].parents.map(level)) + 1);
  show.forEach(level);
  const last = Math.max(...show.map((n) => depth[n])) + 1, used = readers.filter((r) => r.on.some((n) => show.includes(n)));
  const cols = Array.from({ length: last + 1 }, () => []), at = {}, W = 232, B = 196, H = 32;
  show.forEach((n) => cols[depth[n]].push(n));
  used.forEach((r) => cols[last].push(r.id));
  cols.forEach((c, x) => {
    const mean = (n) => { const ps = (nodes[n]?.parents ?? used.find((r) => r.id === n).on).filter((p) => at[p]); return ps.length ? ps.reduce((a, p) => a + at[p][1], 0) / ps.length : 0; };
    if (x) c.sort((a, b) => mean(a) - mean(b));
    c.forEach((n, y) => { at[n] = [x * W + 4, y * H + 26]; });
  });
  const width = last * W + 310, height = Math.max(...cols.map((c) => c.length)) * H + 34;
  const svg = s("svg", { width, height, viewBox: `0 0 ${width} ${height}`, role: "img", "aria-label": "Lineage from connector tables to readers" });
  const link = (a, b, hot) => { const [x1, y1] = at[a], [x2, y2] = at[b], m = (x1 + B + x2) / 2;
    svg.append(s("path", { d: `M${x1 + B} ${y1 + 12}C${m} ${y1 + 12} ${m} ${y2 + 12} ${x2} ${y2 + 12}`, fill: "none", stroke: hot ? "#b3261e" : "#b4bcc5", "stroke-width": hot ? 2 : 1.2 })); };
  show.forEach((n) => nodes[n].parents.forEach((p) => at[p] && link(p, n, focus.has(p) && focus.has(n))));
  used.forEach((r) => r.on.forEach((n) => at[n] && link(n, r.id, focus.has(n))));
  const box = (n, text, look) => { const [x, y] = at[n], g = s("g", {}), wide = look.r === 12 ? 300 : B, fits = look.r === 12 ? 38 : 27;
    g.append(s("title", {}, text), s("rect", { x, y, width: wide, height: 24, rx: look.r, fill: look.fill, stroke: look.line, "stroke-width": look.w }),
      s("text", { x: x + 8, y: y + 16 }, text.length > fits ? `${text.slice(0, fits - 1)}…` : text)); svg.append(g); };
  show.forEach((n) => box(n, nodes[n].name, focus.has(n) ? { r: 3, fill: "#fdecea", line: "#b3261e", w: 1.8 } : { r: 3, fill: "#fff", line: "#9aa4af", w: 1 }));
  used.forEach((r) => box(r.id, r.name, { r: 12, fill: "#e8f0fb", line: "#1f5fb8", w: 1.2 }));
  svg.append(s("text", { x: 4, y: 14 }, "Loaded and built →"), s("text", { x: last * W + 4, y: 14 }, used.length ? "Readers" : "No reader"));
  return h("div", { class: "scroll", tabindex: 0, "aria-label": "Lineage, scrolls sideways" }, svg);
}

function detail() {
  const readers = [...plan.readers, ...plan.questions.filter((q) => q.answer !== "drop")];
  const it = plan.items.find((i) => i.id === selected) ?? [...plan.readers, ...plan.questions].find((r) => r.id === selected);
  if (!it) { selected = null; return fill("detail"); }
  const focus = new Set(it.nodes), isItem = "kind" in it;
  const other = it.share_of_bill == null ? "" : `By share of running time and rows this looks like ${usd(it.share_of_bill)} a month. Replayed on its own, the bill ${it.saving_alone < -0.5 ? `rises by ${usd(-it.saving_alone)}` : `drops by ${usd(it.saving_alone)}`}.`;
  const rows = it.kind === "slow-load" ? "The connector still bills the same rows: a row counts once a month however often it syncs. The saving is warehouse time." : "";
  const carry = it.kind?.startsWith("slow") ? "How much of the skipped work a slower run takes on is work_carried_over in team.yaml." : "";
  fill("detail", h("h2", { text: isItem ? it.title : it.name }), h("p", { text: isItem ? evidence(it) : `Read by ${it.users.join(", ") || "nobody in the reads file"}. Owner: ${it.owner}.` }),
    [other, rows, carry].filter(Boolean).map((t) => h("p", { class: "hint", text: t })),
    lineage(plan.nodes, focus, readers), it.nodes.length ? h("p", { class: "hint", text: `Red: ${isItem ? "what this work touches" : "what only this reader needs"}.` }) : "",
    h("button", { class: "quiet", text: "Close", onclick: () => pick(selected) }));
}

function people() {
  const spare = plan.hours_spared;
  fill("people", h("h2", { text: "Who has the hours" }), h("p", { class: "hint", text: "Change free hours and the sprint is worked out again." }),
    plan.people.map((p) => h("div", { class: "person" }, h("b", { text: p.name }),
      h("div", { class: "track", title: `${p.used} of ${p.free} h` }, h("i", { style: `width:${p.free ? Math.min(100, 100 * p.used / p.free) : 0}%` })),
      h("label", {}, `${p.used} of `, number({ min: 0, max: 400, step: "any", value: p.free, "aria-label": `Free hours of ${p.name}` }, `Free hours of ${p.name}`,
        (v) => change((st) => { st.choices.hours[p.name] = v; })), " h"),
      h("small", { text: `Knows ${p.knows.join(", ") || "nothing listed"}.${p.learning.length ? ` Learning ${p.learning.join(", ")}.` : ""}${p.only_one_for.length ? ` The only one for ${p.only_one_for.join(", ")}.` : ""}` }))),
    spare ? h("p", { class: "hint", text: `Stopped jobs give back about ${spare} h of failure handling next sprint.` }) : "");
}

function awake() {
  const W = 480, L = 44, rows = plan.awake.map((w) => {
    const svg = s("svg", { viewBox: `0 0 ${W + L + 50} 50`, width: "100%", style: "min-width:480px", role: "img", "aria-label": `${w.name}: hours on, now and after` });
    [["now", w.now, "#8a939e"], ["after", w.after, "#1f5fb8"]].forEach(([name, on, color], k) => {
      const y = 2 + k * 17, hours = on.reduce((a, [x, z]) => a + z - x, 0);
      svg.append(s("rect", { x: L, y, width: W, height: 13, fill: "#eef1f4" }), s("text", { x: 0, y: y + 11 }, name), s("text", { x: L + W + 6, y: y + 11 }, `${hours.toFixed(1)} h`));
      on.forEach(([a, b]) => { const r = s("rect", { x: L + a / 24 * W, y, width: Math.max(0.6, (b - a) / 24 * W), height: 13, fill: color });
        const t = (x) => `${String(Math.floor(x)).padStart(2, "0")}:${String(Math.floor(x % 1 * 60)).padStart(2, "0")}`;
        r.append(s("title", {}, `${name}: on ${t(a)} to ${t(b)}`)); svg.append(r); });
    });
    [0, 6, 12, 18, 24].forEach((x) => svg.append(s("text", { x: L + x / 24 * W, y: 46, "text-anchor": "middle", style: "font-size:10px;fill:#55606e" }, x)));
    const bill = plan.bill_parts.find((b) => b.name === w.name);
    return [h("h3", { text: `${w.name}: ${usd(bill.now)} to ${usd(bill.after)} a month` }), h("div", { class: "scroll", tabindex: 0, "aria-label": `${w.name} hours, scrolls sideways` }, svg)];
  });
  const rows2 = plan.bill_parts.filter((b) => b.name.startsWith("connector ")).map((b) => `${b.name.slice(10)} ${usd(b.now)}${Math.abs(b.now - b.after) > 0.5 ? ` to ${usd(b.after)}` : ""}`);
  fill("awake", h("h2", { text: "When the warehouses are on" }), h("p", { class: "hint", text: `${plan.day}, hour by hour. You pay for every coloured minute, at $${plan.credit} a credit (from team.yaml).` }), rows,
    h("h3", { text: "Connector rows, a month" }), h("p", { class: "hint", text: rows2.join(" · ") }));
}

function output() {
  const locked = plan.broken.length ? "" : null, box = h("div", { "aria-live": "polite" });
  const ask = (path, show, wait) => async (e) => {
    const b = e.target, label = b.textContent, asked = plan;
    b.disabled = true; b.textContent = wait;
    try { const d = await post(path); fail(""); if (asked === plan) box.replaceChildren(...show(d)); }
    catch (x) { box.replaceChildren(h("p", { class: "warn", text: x.message })); }
    b.disabled = false; b.textContent = label;
  };
  const save = (text) => h("button", { class: "quiet", text: "Download", onclick: () => {
    const a = h("a", { href: URL.createObjectURL(new Blob([text])), download: "change-set.md" }); a.click(); setTimeout(() => URL.revokeObjectURL(a.href), 1000); } });
  fill("output", h("h2", { text: "Hand it over" }), h("div", { class: "buttons" },
    h("button", { text: "Write the change set", disabled: locked, onclick: ask("/api/change-set", (d) => [h("h3", { text: "For the engineers" }), save(d.text), h("pre", { tabindex: 0, text: d.text })], "Writing…") }),
    h("button", { text: "Write the note to the business", disabled: locked, onclick: ask("/api/note", (d) => [h("h3", { text: "For the business" }), h("p", { class: "hint", text: `Written by: ${d.source}. ${d.checked}.` }), h("pre", { class: "wrap", text: d.text })], "Writing, up to 40 s…") }),
    locked == null ? "" : h("span", { class: "hint", text: "Locked: the plan breaks a reader." })), box);
}

function trim(text) {
  const m = JSON.parse(text), out = { metadata: { dbt_schema_version: m.metadata?.dbt_schema_version } };
  for (const part of ["nodes", "sources", "exposures"]) {
    out[part] = {};
    for (const [id, n] of Object.entries(m[part] ?? {})) {
      const c = n.config ?? {};
      out[part][id] = { ...Object.fromEntries(KEEP.filter((k) => n[k] != null).map((k) => [k, n[k]])), config: { materialized: c.materialized, meta: c.meta } };
    }
  }
  return JSON.stringify(out);
}
async function take(name, text) {
  if (name === "manifest.json") { try { text = trim(text); } catch { return fail("manifest.json: not valid JSON"); } }
  /* Picks and answers name things in the old files. */
  const ok = await change((st) => { st.files[name] = text; if (name !== "team.yaml") Object.assign(st.choices, { answers: {}, pins: {}, stop_anyway: [] }); else st.choices.hours = {}; });
  if (ok) { if (name === "team.yaml") teamText = text; selected = null; files(); render(); }
}
function files() {
  const area = h("textarea", { rows: 16, spellcheck: "false", "aria-label": "team.yaml" });
  area.value = teamText;
  const open = $("files").querySelector("details")?.open;
  fill("files", h("h2", { text: "Use your own exports" }), h("p", { class: "hint", text: "Replace one file or all six. Download a sample to see its columns. Together they may be 8 MB." }),
    Object.entries(FILES).map(([name, about]) => h("div", { class: "file" }, h("span", {}, h("b", { text: name }), state.files[name] ? " (yours)" : " (sample)", h("br"), h("small", { text: about })),
      h("a", { href: `/api/sample/${name}`, download: name, text: "Download sample" }),
      h("input", { type: "file", "aria-label": `Upload ${name}`, onchange: async (e) => { const f = e.target.files[0]; if (f) await take(name, await f.text()); e.target.value = ""; } }))),
    h("details", { open: open ? "" : null }, h("summary", { text: "Edit team.yaml: people, prices, effort" }), area, h("button", { text: "Use this text", onclick: () => take("team.yaml", area.value) })),
    h("details", {}, h("summary", { text: "SQL to export the two Snowflake files" }), h("p", { class: "hint", text: "Written from the ACCOUNT_USAGE columns. It has not been run against a live account." }), h("pre", { tabindex: 0, text: EXPORT_SQL })));
}

function render() { headline(); controls(); broken(); sprint(); detail(); kept(); people(); awake(); output(); }

async function start() {
  selected = null; fail(""); $("moved").hidden = true;
  sampleTeam ||= await fetch("/api/sample/team.yaml").then((r) => (r.ok ? r.text() : "")).catch(() => "");
  teamText = state.files["team.yaml"] ?? sampleTeam;
  $("files").replaceChildren();
  files();
  return change();
}
$("reset").addEventListener("click", () => { state = fresh(); start(); });
/* The second click of a double click would land on whatever the first one moved under the pointer. */
document.addEventListener("click", (e) => { if (e.detail > 1 && e.target.closest("main button")) { e.stopPropagation(); e.preventDefault(); } }, true);

const saved = recall();
if (saved) state = { files: saved.files ?? {}, choices: { ...fresh().choices, ...saved.choices } };
start().then((ok) => { if (!ok && plan === null && saved) { state = fresh(); start(); } });
