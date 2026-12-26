const $ = (id) => document.getElementById(id);
const STORE = "interview-beyond-survey-desk";
const PLANNED = { floor: 0.05, correct: true, topic: "" };
const FRESH = () => ({ step: 0, reason: "privacy", bin: "prompted", index: 0, column: "", changes: [], codebook: null, own: false, ...PLANNED });
const FILES = {
  respondents: ["Respondents", "respondent, panel, order (interview_first or survey_first), weight, then any group columns"],
  survey: ["Survey answers", "respondent, topic, ticked (short names from the codebook, separated by ;)"],
  turns: ["Interview turns", "respondent, topic, position, turn, speaker (interviewer or respondent), text"],
};
const STEPS = [
  { key: "all", title: "Count every mention", tag: "Said in the interview, not ticked in the survey" },
  { key: "own", title: "Take out what the interviewer named first", tag: "Read from the transcript" },
  { key: "first", title: "Keep only interviews held before the survey", tag: "Fair when chance set the order" },
  { key: "panels", title: "Ask it of each panel", tag: "No pooled claims" },
];
const VERDICT = { write: ["Write it", "good"], panel: ["Report one panel", ""], echo: ["Interviewer's words", "word"],
  carry: ["Order effect", "word"], have: ["Survey has it", ""], rare: ["Seldom raised", ""], open: ["Not settled", ""], gap: ["Missing survey item", ""] };
const BINS = [["prompted", "Interviewer named it first"], ["counted", "Counted: said first, not ticked"],
  ["after_survey", "Said after the survey"], ["ticked", "Also ticked"], ["unread", "Answers with no reason found"]];

let state = FRESH(), files = null, out = null, evidence = null, reading = null, picked = {}, running = 0;
try { state = { ...state, ...JSON.parse(sessionStorage.getItem(STORE + "-state") || "{}") }; } catch { /* a private window keeps nothing */ }
try { files = JSON.parse(sessionStorage.getItem(STORE) || "null"); } catch { files = null; }
const lost = state.own && !files; // too large for the tab's memory
if (lost) state = FRESH();

function h(tag, props = {}, ...kids) {
  const e = document.createElement(tag);
  for (const [k, v] of Object.entries(props)) {
    if (k.startsWith("on")) e.addEventListener(k.slice(2), v);
    else if (k.startsWith("aria-")) e.setAttribute(k, String(v));
    else if (v === true) e.setAttribute(k, "");
    else if (v !== false && v != null) e.setAttribute(k, v);
  }
  e.append(...kids.flat().filter((k) => k != null && k !== false));
  return e;
}
const put = (e, ...kids) => e.replaceChildren(...kids.filter((k) => k != null && k !== false));
const pct = (x) => (x == null ? "none" : (100 * x).toFixed(1) + "%");
const pts = (x) => (x > 0 ? "+" : x < 0 ? "−" : "") + Math.abs(100 * x).toFixed(1);
const range = (e) => (e.p == null ? "" : `${(100 * e.lo).toFixed(1)} to ${(100 * e.hi).toFixed(1)}%`);
const plural = (n, one, many) => `${n.toLocaleString("en-US")} ${n === 1 ? one : many}`;

function save() {
  try { sessionStorage.setItem(STORE + "-state", JSON.stringify(state)); } catch { /* works on without memory */ }
}
function saveFiles() {
  try { files ? sessionStorage.setItem(STORE, JSON.stringify(files)) : sessionStorage.removeItem(STORE); } catch {
    sessionStorage.removeItem(STORE);
  }
}

async function ask(path, extra = {}, from = null) {
  const s = from || { state, files };
  const body = { files: s.files, codebook: s.state.codebook, changes: s.state.changes, floor: s.state.floor,
    correct: s.state.correct, topic: s.state.topic, ...extra };
  let r;
  try {
    r = await fetch("/api/" + path, { method: "POST", headers: { "content-type": "application/json" }, body: JSON.stringify(body) });
  } catch { throw new Error("The server cannot be reached. Try again in a moment."); }
  const d = await r.json().catch(() => null);
  if (!r.ok || !d) throw new Error(d?.error || "The server could not answer. Try again in a moment.");
  return d;
}
function fail(e, where = "error") { $(where).textContent = e ? e.message : ""; $(where).hidden = !e; }

// The scale is shared by all rows, so the same place means the same share.
let top_ = 0.35;
function plot(marks, floor, label) {
  const NS = "http://www.w3.org/2000/svg", W = 200, H = marks.length > 1 ? 36 : 26;
  const x = (v) => 6 + (Math.min(v, top_) / top_) * (W - 12);
  const el = (t, a, text) => { const e = document.createElementNS(NS, t); for (const k in a) e.setAttribute(k, a[k]);
    if (text) e.textContent = text; return e; };
  const s = el("svg", { viewBox: `0 0 ${W} ${H}`, class: marks.length > 1 ? "plot pair" : "plot", role: "img", "aria-label": label });
  s.append(el("title", {}, label), el("line", { x1: x(0), x2: x(top_), y1: H - 1, y2: H - 1, stroke: "#d9dfdc" }),
    el("line", { x1: x(floor), x2: x(floor), y1: 0, y2: H, stroke: "#9b2c1f", "stroke-dasharray": "3 2" }));
  marks.forEach((m, n) => {
    if (m.p == null) return;
    const y = marks.length > 1 ? 7 + (n * (H - 14)) / (marks.length - 1) : H / 2, c = m.pass ? "#0f5f5c" : "#8b9693";
    s.append(el("line", { x1: x(m.lo), x2: x(m.hi), y1: y, y2: y, stroke: c, "stroke-width": 2 }),
      el("circle", { cx: x(m.p), cy: y, r: 4.5, fill: m.pass ? c : "#fff", stroke: c, "stroke-width": 2 }));
  });
  return s;
}
const marksOf = (r, step) => (step === 3 ? r.panels : [r.steps[STEPS[step].key]]);

function drawSteps() {
  put($("steps"), ...STEPS.map((s, n) => h("li", {}, h("button", { type: "button", "aria-pressed": n === state.step, onclick: () => goStep(n) },
    h("b", {}, n <= state.step ? [String(out.left[s.key]), h("i", {}, ` of ${out.asked}`)] : "?"), h("span", {}, `${n + 1}. ${s.title}`, h("small", {}, s.tag))))));
  const left = out.left[STEPS[state.step].key], names = (rs) => rs.map((r) => `“${r.label}”`).join(" and ");
  const passes = (r, n) => (n === 3 ? r.verdict === "write" : r.steps[STEPS[n].key].pass);
  const asked = out.reasons.filter((r) => r.asked);
  const gone = state.step ? asked.filter((r) => passes(r, state.step - 1) && !passes(r, state.step)) : [];
  const does = gone.length === 1 ? "does" : "do";
  const lost = !gone.length ? "Nothing falls at this step." : [
    "", `${names(gone)} ${does} not hold without the interviewer's own words.`,
    `${names(gone)} ${does} not hold among people who had not seen the survey yet.`,
    `${names(gone)} ${does} not hold in each panel taken alone.`][state.step];
  $("headline").textContent = state.step === 0
    ? `By a plain count, ${left} of the ${out.asked} reasons in the survey turn up as something only the interview found.`
    : `${left} of ${out.asked} ${left === 1 ? "is" : "are"} left. ${lost}`;
  const next = STEPS[state.step + 1];
  $("next").hidden = !next;
  if (next) $("next").textContent = next.title;
}

function goStep(n) {
  state.step = n; save();
  drawSteps(); drawLedger();
}

function drawLedger() {
  const step = state.step, final = step === 3;
  top_ = Math.max(0.1, out.floor * 1.5, ...out.reasons.flatMap((r) => [...Object.values(r.steps), ...r.panels].map((e) => e.hi || 0)));
  const floor = pct(out.floor);
  $("ledger-note").textContent = `Dot: share of interviews. Line: 95% interval${out.tests > 1 ? `, widened for ${out.tests} reasons` : ""}. ` +
    `Dashed: your floor of ${floor}. A reason holds when the whole line is right of it.` +
    (final ? ` From top to bottom: ${out.panels.join(", ")}.` : "");
  const row = (r) => {
    const m = marksOf(r, step), passes = m.every((e) => e.pass), [name, cls] = VERDICT[r.verdict];
    const label = m.map((e, i) => `${final ? r.panels[i].name + ": " : ""}${pct(e.p)}, interval ${range(e)}`).join("; ");
    return h("button", { type: "button", class: "line", "aria-pressed": r.id === state.reason, onclick: () => choose(r.id, true) },
      h("span", {}, r.label), plot(m, out.floor, label),
      h("span", { class: "num" }, ...m.flatMap((e, i) => (i ? [h("br"), pct(e.p)] : [pct(e.p)]))),
      final ? h("span", {}, h("span", { class: "tag " + cls }, name))
        : h("span", { class: passes ? "" : "out" }, passes ? "Holds" : "Does not hold"));
  };
  put($("ledger"), 
    h("div", { class: "line head" }, h("span", {}, "Reason"), h("span", {}, "Said but not ticked"), h("span", { class: "num" }, "Share"),
      h("span", {}, final ? "What to do" : "At this step")),
    ...out.reasons.filter((r) => r.asked).map(row),
    ...(out.reasons.some((r) => !r.asked) ? [h("p", { class: "apart" }, "The survey had no item for this, so nobody could tick it:"),
      ...out.reasons.filter((r) => !r.asked).map(row)] : []));
}

function drawDetail() {
  const r = out.reasons.find((x) => x.id === state.reason);
  const [name, cls] = VERDICT[r.verdict];
  const lines = [["Every mention", r.steps.all], ["Without what the interviewer named first", r.steps.own],
    ["… and only before the survey", r.steps.first], ...r.panels.map((p) => ["… in " + p.name, p])];
  const copy = h("button", { type: "button", onclick: async () => {
    try { await navigator.clipboard.writeText(r.sentence); copy.textContent = "Copied"; } catch {
      getSelection().selectAllChildren(say); copy.textContent = "Selected. Copy it with your keyboard";
    }
  } }, "Copy the sentence");
  const say = h("p", { class: "say" }, r.sentence);
  put($("detail"), h("h2", {}, r.label), h("p", {}, h("span", { class: "tag " + cls }, name)), h("p", {}, r.why),
    h("table", { class: "path" }, h("tbody", {}, ...lines.map(([t, e]) => h("tr", {}, h("td", {}, t),
      h("td", {}, plot([e], out.floor, `${t}: ${pct(e.p)}, ${range(e)}`)), h("td", {}, h("b", {}, pct(e.p)), h("br"), range(e)))))),
    h("h3", {}, "What you can write"), say, copy);
}

function drawSettings() {
  $("floor").value = +(100 * state.floor).toFixed(2);
  put($("topic"), h("option", { value: "" }, "All topics"), ...out.topics.map((t) => h("option", { value: t }, t)));
  $("topic").value = state.topic;
  $("correct").checked = state.correct;
  $("correct-label").textContent = `Widen the intervals because ${out.reasons.length} reasons are tested`;
  $("settings-note").textContent = out.changed
    ? "You changed a setting after seeing the results. Each sentence now says exploratory. The planned settings were 5%, all topics, widened."
    : "Planned settings. Change one, and each sentence is marked exploratory.";
  const n = state.changes.length;
  put($("data-line"), `${files ? "Your files" : "Invented sample"}: ${plural(out.people, "person", "people")}, ` +
    `${plural(out.interviews, "interview", "interviews")}, ${out.panels.join(" and ")}. Shares are weighted, and intervals treat each person as one unit.` +
    (out.left_out ? ` ${plural(out.left_out, "interview", "interviews")} without survey answers left out.` : ""),
  ...(n ? [` ${plural(n, "correction", "corrections")} of yours ${n === 1 ? "is" : "are"} counted. `,
    h("button", { type: "button", onclick: () => { state.changes = []; refresh(); } }, "Undo my corrections")] : []));
}

function drawBins() {
  const r = out.reasons.find((x) => x.id === state.reason);
  $("read-title").textContent = state.bin === "unread" ? "Read the answers the phrase list missed" : `Read the interviews behind “${r.label}”`;
  put($("bins"), ...BINS.filter(([k]) => r.asked || k !== "ticked").map(([k, t]) => h("button", { type: "button",
    "aria-pressed": k === state.bin, onclick: () => { state.bin = k; state.index = 0; save(); drawBins(); loadEvidence(); } },
  k === "unread" ? t : `${t} (${r.counts[k].toLocaleString("en-US")})`)));
}

function marked(text, found) {
  const plain = text.toLowerCase().replaceAll("’", "'");
  const f = found.find((x) => x.quote && plain.includes(x.quote.toLowerCase()));
  if (!f) return [text];
  const at = plain.indexOf(f.quote.toLowerCase()), end = at + f.quote.length;
  return [text.slice(0, at), h("mark", { class: f.origin === "prompted" ? "p" : "" }, text.slice(at, end)), text.slice(end)];
}
function change(c) {
  // "Interviewer was first" keeps the reader's own finding that it speaks about.
  const same = (x) => x.interview === c.interview && x.reason === c.reason && !(c.action === "prompted" && x.action === "add");
  const next = [...state.changes.filter((x) => !same(x)), c];
  if (next.length > 500) { fail(new Error("500 corrections is the limit. Undo them, or put the phrases in the codebook.")); return; }
  state.changes = next;
  refresh();
}

function drawEvidence() {
  const box = $("evidence");
  if (!evidence) return;
  const i = evidence.interview;
  if (!i) { put(box, h("p", {}, "No interview is in this group.")); return; }
  const move = (d) => () => { state.index = evidence.index + d; save(); loadEvidence(); };
  const known = new Set(i.turns.flatMap((t) => t.found.map((f) => f.reason)));
  const turn = (t) => {
    const mine = t.speaker === "respondent", found = t.found.filter((f) => f.reason === state.reason).concat(t.found.filter((f) => f.reason !== state.reason));
    const add = h("select", { "aria-label": `Add a reason to turn ${t.turn}`, onchange: () => add.value &&
      change({ interview: i.key, reason: add.value, action: "add", turn: t.turn }) }, h("option", { value: "" }, "No reason found. Add one"),
    ...out.reasons.filter((r) => !known.has(r.id)).map((r) => h("option", { value: r.id }, r.label)));
    return h("li", { class: t.speaker }, h("span", { class: "who" }, `${t.turn} ${mine ? "Respondent" : "Interviewer"}`), h("div", {},
      h("p", {}, ...marked(t.text, found)),
      t.names.length ? h("div", { class: "marks" }, h("span", { class: "by p" }, `Names ${t.names.map((n) => `“${n}”`).join(", ")}`)) : null,
      ...found.map((f) => h("div", { class: "marks" }, h("span", { class: f.origin === "prompted" ? "by p" : "by" },
        `${f.label}: ${f.origin !== "prompted" ? "respondent said it first" : f.named_at ? `interviewer named it in turn ${f.named_at}`
          : "interviewer named it earlier"}`),
      i.ticked_ids.includes(f.reason) ? "ticked in the survey" : i.not_asked.includes(f.reason) ? "not in the survey" : "not ticked in the survey",
      f.origin === "own" ? h("button", { type: "button", onclick: () => change({ interview: i.key, reason: f.reason, action: "prompted" }) }, "Interviewer was first") : null,
      h("button", { type: "button", onclick: () => change({ interview: i.key, reason: f.reason, action: "remove" }) }, "Not this reason"))),
      t.unread ? h("div", { class: "marks" }, add) : null));
  };
  const read = h("button", { type: "button", onclick: () => busy(read, () => secondReading(i.key)) }, "Ask for a second reading");
  put(box, 
    h("div", { class: "pager" }, h("button", { type: "button", disabled: evidence.index === 0, onclick: move(-1) }, "Previous"),
      h("span", {}, `${(evidence.index + 1).toLocaleString("en-US")} of ${evidence.total.toLocaleString("en-US")}`),
      h("button", { type: "button", disabled: evidence.index + 1 >= evidence.total, onclick: move(1) }, "Next")),
    h("div", { class: "talk" }, h("ol", { class: "turns" }, ...i.turns.map(turn)),
      h("aside", { class: "side" }, h("dl", {}, ...[["Respondent", i.respondent], ["Panel", i.panel], ["Weight", i.weight],
        ["Order", i.order === "interview_first" ? "Interview first, survey after" : "Survey first, interview after"],
        ["Topic", i.topic], ["Conversation", `number ${i.position} with this person`], ...Object.entries(i.groups).map(([k, v]) => [k[0].toUpperCase() + k.slice(1), v || "not given"]),
        ["Ticked", i.ticked.join(", ") || "nothing"]].flatMap(([k, v]) => [h("dt", {}, k), h("dd", {}, String(v))])),
      h("p", { class: "quiet" }, "Reasons are found with the phrase list in the codebook. A language model can read this one transcript as a check. It gets the text of this interview."),
      read, h("div", { id: "reading", "aria-live": "polite" }))));
  drawReading(i, known);
}

function drawReading(i, known) {
  const box = $("reading");
  if (!box || !reading || reading.key !== i.key) return;
  if (reading.error) { put(box, h("p", { class: "error" }, reading.error)); return; }
  const d = reading.data, label = (id) => out.reasons.find((r) => r.id === id)?.label || id;
  if (d.by === "rules") {
    put(box, h("h3", {}, "By fixed rules, no model"), h("p", {}, d.why + " " + (d.unread.length
      ? "These answers hold no phrase from the codebook. Read them yourself:" : "The phrase list found something in each longer answer.")),
    h("ul", {}, ...d.unread.map((u) => h("li", {}, `Turn ${u.turn}: “${u.text}”`))));
    return;
  }
  const seen = new Set(d.found.map((f) => f.reason)), counted = (r) => state.changes.some((c) => c.interview === i.key && c.reason === r && c.action === "add"),
    only = [...known].filter((r) => !seen.has(r) && !counted(r));
  put(box, h("h3", {}, "By a language model"), h("p", {}, d.why + " Code checked that each quote is in the respondent's turn. The model's findings are not counted until you add them."),
    h("ul", {}, ...d.found.map((f) => h("li", {}, `${f.label}, turn ${f.turn}: “${f.quote}”. `, counted(f.reason) ? "You counted it." : known.has(f.reason) ? "The phrase list agrees."
      : h("button", { type: "button", onclick: () => change({ interview: i.key, reason: f.reason, action: "add", turn: f.turn }) }, "Count it"))),
    ...only.map((r) => h("li", {}, `${label(r)}: found by the phrase list only. `))),
    d.refused.length ? h("p", {}, "Refused: " + d.refused.map((f) => `${f.label} (${f.why})`).join("; ") + ".") : null,
    !d.found.length && !only.length ? h("p", {}, "Neither found a reason.") : null);
}

async function secondReading(key) {
  const box = $("reading"), now = running;
  put(box, h("p", {}, "Reading."));
  try { reading = { key, data: await ask("second-reading", { interview: key }) }; } catch (e) { reading = { key, error: e.message }; }
  if (now === running) drawEvidence();
}

let evidenceRun = 0;
async function loadEvidence() {
  const mine = ++evidenceRun;
  try {
    const d = await ask("evidence", { reason: state.reason, bin: state.bin, index: state.index });
    if (mine !== evidenceRun) return;
    evidence = d; drawEvidence();
  } catch (e) { if (mine === evidenceRun) put($("evidence"), h("p", { class: "error", role: "alert" }, e.message), h("button", { type: "button", onclick: loadEvidence }, "Try again")); }
}

const READING = { none: () => "No clear gap.", thin: () => "Too few people to compare.", reference: () => "The largest group. Others are compared with it.",
  follow: (g) => `Do not write it as a trait of this group. With equal follow-ups the gap goes from ${pts(g.gap.d)} to ${pts(g.same.d)} points and is no longer clear.`,
  part: () => "Follow-ups explain part of the gap. A clear part is left.",
  stands: () => "Follow-ups do not explain this gap." };
let whomRun = 0;
async function loadWhom() {
  const mine = ++whomRun;
  put($("column"), ...out.columns.map((c) => h("option", { value: c }, c)));
  if (!out.columns.length) { put($("whom"), h("p", {}, "Your respondents file has no group column with 2 to 12 values.")); return; }
  if (!out.columns.includes(state.column)) state.column = out.columns[0];
  $("column").value = state.column;
  try {
    const d = await ask("for-whom", { column: state.column });
    if (mine !== whomRun) return;
    const heads = ["Group", "Adds something new", "Open follow-ups for each interview", "Words for each interview", "Gap in points",
      "Gap with equal follow-ups", "How to read it"];
    const cell = (n, ...kids) => h("td", { class: n && n < 6 ? "n" : "", "data-head": n ? heads[n] : null }, h("span", {}, ...kids));
    const gap = (e) => (e ? [pts(e.d), h("small", {}, `${pts(e.lo)} to ${pts(e.hi)}`)] : ["–"]);
    put($("whom"), h("div", { class: "wide", tabindex: "0", role: "region", "aria-label": "Groups compared" }, h("table", {}, h("thead", {}, h("tr", {},
      ...heads.map((t) => h("th", { scope: "col" }, t)))),
    h("tbody", {}, ...d.groups.map((g) => h("tr", {}, cell(0, h("b", {}, g.name), h("small", {}, plural(g.n, "interview", "interviews"))),
      cell(1, pct(g.p), h("small", {}, range(g))), cell(2, g.follow_ups.toFixed(1)), cell(3, g.words.toFixed(0)),
      cell(4, ...gap(g.gap)), cell(5, ...gap(g.same)), cell(6, READING[g.reading](g))))))),
    h("p", { class: "quiet" }, "An open follow-up is a question after the first that names no reason. Follow-ups were not given at random, and a talkative person may draw more of them. So this shows where a gap runs, not what causes it."));
  } catch (e) { if (mine === whomRun) put($("whom"), h("p", { class: "error", role: "alert" }, e.message), h("button", { type: "button", onclick: loadWhom }, "Try again")); }
}

function choose(id, show = false) {
  const r = out.reasons.find((x) => x.id === id);
  state.reason = id; state.index = 0;
  const wish = { echo: "prompted", carry: "after_survey", have: "ticked" }[r.verdict] || "counted";
  state.bin = r.counts[wish] ? wish : "counted";
  save(); drawLedger(); drawDetail(); drawBins(); loadEvidence();
  if (show && matchMedia("(max-width:980px)").matches) $("detail").scrollIntoView({ behavior: "smooth" });
}

async function refresh(from = null) {
  const mine = ++running;
  document.body.setAttribute("aria-busy", "true");
  try {
    const d = await ask("ledger", {}, from);
    if (mine !== running) return false;
    if (from) { state = from.state; files = from.files; saveFiles(); }
    out = d; fail(null); reading = from ? null : reading;
    if (!out.reasons.some((r) => r.id === state.reason)) { state.reason = out.reasons[0].id; state.bin = "counted"; state.index = 0; }
    save(); drawSteps(); drawLedger(); drawDetail(); drawSettings(); drawBins();
    $("codebook").value = out.codebook;
    loadEvidence(); loadWhom();
    return true;
  } catch (e) {
    if (mine !== running) return false;
    if (from) throw e;
    fail(e); return false;
  } finally { if (mine === running) document.body.removeAttribute("aria-busy"); }
}

function setting(part) {
  const before = { floor: state.floor, correct: state.correct, topic: state.topic };
  Object.assign(state, part);
  refresh().then((ok) => { if (!ok && !$("error").hidden) { Object.assign(state, before); save(); if (out) drawSettings(); } });
}

function drawFiles() {
  put($("files"), ...Object.entries(FILES).map(([k, [title, columns]]) => {
    const note = h("small", {}), area = h("textarea", { rows: 6, spellcheck: "false", "aria-label": `${title}, as text`, placeholder: "or paste the CSV here",
      oninput: () => { picked[k] = area.value; note.textContent = ""; } });
    const show = (text, name) => {
      picked[k] = text;
      const big = text.length > 200000;
      area.value = big ? "" : text;
      note.textContent = name ? `${name}: ${plural(text.trim().split("\n").length - 1, "line", "lines")} under the first` + (big ? ". Too long to show here, but it is read." : "") : "";
    };
    const input = h("input", { type: "file", accept: ".csv,text/csv,text/plain", id: "file-" + k, onchange: async () => {
      const f = input.files[0];
      if (!f) return;
      if (f.size > 8e6) { fail(new Error(`${f.name} is larger than 8 MB.`), "own-error"); return; }
      fail(null, "own-error"); show(await f.text(), f.name);
    } });
    if (picked[k]) show(picked[k], "");
    return h("div", {}, h("label", { for: "file-" + k }, title, h("small", {}, "Columns: " + columns)), input, note, area);
  }));
}

function csv(rows) {
  const cell = (v) => {
    let s = String(v ?? "");
    if (typeof v === "string" && /^[=+\-@\t\r]/.test(s)) s = "'" + s; // a spreadsheet would run it as a formula
    return /[",\n\r]/.test(s) ? `"${s.replaceAll('"', '""')}"` : s;
  };
  const head = Object.keys(rows[0]);
  return [head.join(","), ...rows.map((r) => head.map((k) => cell(r[k])).join(","))].join("\n") + "\n";
}
function download(name, rows) {
  const a = h("a", { href: URL.createObjectURL(new Blob([csv(rows)], { type: "text/csv" })), download: name });
  document.body.append(a); a.click(); a.remove();
  setTimeout(() => URL.revokeObjectURL(a.href), 5000);
}

async function busy(button, work, where = "error") {
  button.disabled = true;
  try { await work(); } catch (e) { fail(e, where); } finally { button.disabled = false; }
}

// The second half of a double click must not skip a step.
$("next").onclick = (e) => e.detail < 2 && state.step < 3 && goStep(state.step + 1);
$("floor").onchange = () => {
  const v = Number($("floor").value);
  if ($("floor").value === "" || !(v >= 1 && v <= 50)) { fail(new Error("The smallest share must be between 1 and 50 percent.")); drawSettings(); return; }
  setting({ floor: v / 100 });
};
$("topic").onchange = () => { state.index = 0; setting({ topic: $("topic").value }); };
$("correct").onchange = () => setting({ correct: $("correct").checked });
$("settings").onsubmit = (e) => e.preventDefault();
$("column").onchange = () => { state.column = $("column").value; save(); loadWhom(); };
$("own-open").onclick = () => $("own").scrollIntoView({ behavior: "smooth" });
$("reset").onclick = () => busy($("reset"), async () => {
  picked = {}; fail(null, "own-error"); drawFiles();
  await refresh({ state: FRESH(), files: null });
  scrollTo({ top: 0, behavior: "smooth" });
});
$("own-example").onclick = () => busy($("own-example"), async () => {
  const r = await fetch("/api/example").catch(() => null);
  if (!r?.ok) throw new Error("The example could not be loaded. Try again in a moment.");
  const d = await r.json();
  for (const k of Object.keys(FILES)) picked[k] = csv(d[k]);
  $("codebook").value = d.codebook; fail(null, "own-error"); drawFiles();
}, "own-error");
$("own-run").onclick = () => busy($("own-run"), async () => {
  const lacks = Object.keys(FILES).find((k) => !picked[k]?.trim());
  if (lacks) throw new Error(`${FILES[lacks][0]}: choose a file or paste the text. All three are needed.`);
  const next = { respondents: picked.respondents, survey: picked.survey, turns: picked.turns };
  if (await refresh({ state: { ...FRESH(), own: true, codebook: $("codebook").value }, files: next })) { fail(null, "own-error"); choose(state.reason); scrollTo({ top: 0, behavior: "smooth" }); }
}, "own-error");
$("book-run").onclick = () => busy($("book-run"), async () => {
  if (await refresh({ state: { ...state, codebook: $("codebook").value }, files })) { fail(null, "own-error"); scrollTo({ top: 0, behavior: "smooth" }); }
}, "own-error");
$("save-results").onclick = () => busy($("save-results"), async () => {
  if (!out) return;
  const cols = (name, e) => ({ [`${name}_share`]: e.p ?? "", [`${name}_low`]: e.lo ?? "", [`${name}_high`]: e.hi ?? "", [`${name}_interviews`]: e.n });
  download("results.csv", out.reasons.map((r) => ({ reason: r.id, label: r.label, verdict: VERDICT[r.verdict][0], ...cols("every_mention", r.steps.all),
    ...cols("not_named_first", r.steps.own), ...cols("before_survey", r.steps.first), ...Object.assign({}, ...r.panels.map((p) => cols(p.name, p))),
    floor: out.floor, tests: out.tests, sentence: r.sentence })));
});
$("save-coded").onclick = () => busy($("save-coded"), async () => download("coded-interviews.csv", await ask("coded")));

if (files) picked = { ...files };
drawFiles();
refresh().then((ok) => {
  if (ok && lost) fail(new Error("Your files were too large to keep through a reload. Read them again under Your own study. This is the invented sample."));
  if (ok || out) return;
  // Stored settings from an older visit must not lock the reader out.
  refresh({ state: FRESH(), files: null }).catch(fail);
});
