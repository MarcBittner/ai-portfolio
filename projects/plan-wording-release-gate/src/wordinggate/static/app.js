"use strict";
const FIRST = {wording: "latest", cut: "words", unsure: "answer"};
const CHOICES = [
  ["wording", "Which wording may be quoted", [["any", "Any document found"], ["latest", "Latest wording of each section"], ["in_force", "Wording in force on the date of service"]]],
  ["cut", "How documents are cut for search", [["words", "Every 40 words"], ["section", "By section and table row"]]],
  ["unsure", "When a check fails", [["answer", "Answer anyway"], ["person", "Hand the question to a person"]]],
];
const TABS = [["release", "Release check"], ["ask", "Ask a question"], ["documents", "Plan documents"]];
const BAD = {"wrong": "bad", "old wording": "bad", "incomplete": "bad", "handed over needlessly": "warn", "stale": "warn", "right": "ok"};
const COUNTS = ["Wrong amount", "Old wording", "Condition left out", "Needless handover", "Stale test"];
const fresh = () => ({tab: "release", settings: {...FIRST}, previous: null, documents: [], confirmed: {}, right_share: 90, misquotes: 0, picked: "", all: false,
  form: {group: "Larkspur Foods", option: "PPO", date: "2026-05-12", question: "How many physical therapy visits does Member Jane Doe get?"}, draft: ""});
const store = {
  load() { try { return {...fresh(), ...JSON.parse(sessionStorage.getItem("wording-gate") || "{}")}; } catch { return fresh(); } },
  save() { try { sessionStorage.setItem("wording-gate", JSON.stringify(S)); } catch { /* the page works without it */ } },
};
const visitor = Math.random().toString(36).slice(2);
let S = store.load(), sample = null, result = null, asked = null, note = "", error = "", busy = false, turn = 0;
const main = document.getElementById("main");

function h(tag, props, ...kids) {
  const el = document.createElement(tag);
  for (const [k, v] of Object.entries(props || {})) {
    if (k.startsWith("on")) el.addEventListener(k.slice(2), v);
    else if (v === true) el.setAttribute(k, "");
    else if (v !== false && v != null) el.setAttribute(k, v);
  }
  // A date must not break across two lines, so its hyphens are shown as non-breaking ones.
  const text = x => typeof x === "string" && tag !== "pre" && tag !== "option" ? x.replace(/\b(\d{4})-(\d\d)-(\d\d)\b/g, "$1\u2011$2\u2011$3") : x;
  el.append(...kids.flat(3).filter(x => x != null && x !== false && x !== "").map(text));
  return el;
}
async function call(path, body) {
  let r;
  try {
    r = await fetch(path, body ? {method: "POST", headers: {"content-type": "application/json"}, body: JSON.stringify(body)} : undefined);
  } catch { throw new Error("The server did not answer. Your changes are kept. Try again in a few seconds."); }
  const d = await r.json().catch(() => null);
  if (!r.ok || !d) throw new Error((d && d.error) || "The server could not do this. Try again.");
  return d;
}
async function refresh() {
  const mine = ++turn;
  busy = true; error = ""; draw();
  try {
    const d = await call("/api/run", {settings: S.settings, compare_to: S.previous, documents: S.documents, confirmed: S.confirmed, right_share: S.right_share, misquotes: S.misquotes});
    if (mine !== turn) return;
    result = d;
    const open = result.results.filter(r => r.outcome !== "right");
    if (!result.results.some(r => r.id === S.picked) || !S.all && !open.some(r => r.id === S.picked)) S.picked = (open[0] || {}).id || "";
  } catch (e) { if (mine === turn) error = e.message; }
  if (mine === turn) { busy = false; store.save(); draw(); }
}
const tag = o => h("span", {class: "tag " + (BAD[o] || "")}, o);
function show(name, back) {
  if (!back && name !== S.tab) history.pushState({tab: name}, "");
  S.tab = name; note = ""; error = ""; store.save(); draw(); scrollTo(0, 0);
}
addEventListener("popstate", e => show((e.state && e.state.tab) || "release", true));

function drawTabs() {
  document.getElementById("tabs").replaceChildren(...TABS.map(([k, t]) =>
    h("button", {role: "tab", "aria-selected": String(S.tab === k), onclick: () => show(k)}, t)));
}
function draw() {
  drawTabs();
  if (!sample) { main.replaceChildren(h("div", {class: "card"}, error ? [h("p", {class: "error"}, error), h("button", {onclick: start}, "Try again")] : "Loading the test run...")); return; }
  // Everything is drawn anew, so the pressed button gets the keyboard focus back.
  const had = main.contains(document.activeElement) && document.activeElement.tagName === "BUTTON" ? document.activeElement.textContent : "";
  main.replaceChildren(...({release: releaseTab, ask: askTab, documents: documentsTab}[S.tab]()).filter(Boolean));
  if (had) { const b = [...main.querySelectorAll("button")].find(x => x.textContent === had); if (b) b.focus({preventScroll: true}); }
}

/* Release check */
function releaseTab() {
  if (!result) return [h("div", {class: "card"}, error ? [h("p", {class: "error"}, error), h("button", {onclick: refresh}, "Try again")] : "Running 30 questions...")];
  const r = result, ok = r.verdict === "release";
  const headline = ok ? "This build may go live" : r.misquoted ? `Hold the release: ${r.misquoted} of ${r.tests} callers would hear a wrong benefit`
    : r.stale.length ? `Hold the release: ${r.stale.length === 1 ? "1 test answer rests" : `${r.stale.length} test answers rest`} on wording that has changed` : "Hold the release: too few right answers";
  return [
    error && h("p", {class: "error"}, error),
    h("section", {class: "card verdict " + r.verdict},
      h("strong", {class: "big"}, headline),
      h("p", {}, `${r.right} of ${r.tests} questions are right. `, ok ? "Each plan type is inside its limits." : "The table below says which plan types fail, and why."),
      change(r)),
    r.stale.length > 0 && stalePanel(r),
    h("section", {class: "card"},
      h("h2", {}, "Change the build and see what it repairs"),
      ok || r.stale.length ? null : h("p", {}, "Take the three settings in order. Start with ", h("strong", {}, "Wording in force on the date of service"), ". The 30 questions run again after each press."),
      h("div", {class: "builds"}, CHOICES.map(([key, title, options]) => h("fieldset", {}, h("legend", {}, title),
        options.map(([v, text]) => h("button", {class: "choice", "aria-pressed": String(S.settings[key] === v), onclick: () => setBuild(key, v)}, text))))),
      h("p", {class: "muted small"}, `Text found for each question: ${r.words_sent} words on average. A model is billed for reading it. Time for each question: ${r.ms_per_question} ms, measured in this run without a model.`),
      S.previous && h("div", {class: "now " + r.verdict}, headline)),
    h("section", {class: "card"},
      h("h2", {}, "Result for each plan type"),
      h("div", {class: "scroll"}, h("table", {class: "types"},
        h("thead", {}, h("tr", {}, ["Plan type", "Decision", "Right", ...COUNTS].map((t, i) => h("th", {class: i > 1 ? "n" : ""}, t)))),
        h("tbody", {}, r.plan_types.map(t => h("tr", {}, h("td", {}, h("strong", {}, t.option)),
          h("td", {style: "min-width:170px"}, t.passes ? h("span", {class: "tag ok"}, "passes") : [h("span", {class: "tag bad"}, "fails"), t.why.map(w => h("div", {class: "small"}, w))]),
          h("td", {class: "n", "data-l": "Right", style: "white-space:nowrap"}, `${t.right} of ${t.tests}`),
          [t.wrong, t.old_wording, t.incomplete, t.handed_needlessly, t.stale].map((n, i) => h("td", {class: n ? "n" : "n zero", "data-l": COUNTS[i]}, String(n)))))))),
      h("div", {class: "row", style: "margin-top:12px"},
        limit("Right at least, in %", "right_share", 100), limit("Wrong quotes allowed for each plan type", "misquotes", 30))),
    questions(r),
    h("section", {class: "card"}, h("details", {}, h("summary", {}, h("strong", {}, "Release record for the change board")),
      h("p", {class: "muted small"}, "The settings, limits, results, confirmed answers and document versions of this run, ready to paste into the approval request."),
      h("button", {onclick: copyRecord}, "Copy release record"), h("pre", {id: "record"}, r.record))),
  ];
}
async function copyRecord(e) {
  const b = e.currentTarget;
  try { await navigator.clipboard.writeText(result.record); b.textContent = "Copied"; }
  catch { getSelection().selectAllChildren(document.getElementById("record")); b.textContent = "Selected. Press Ctrl+C to copy"; }
}
function change(r) {
  if (!S.previous || !(r.fixed.length + r.broke.length)) return null;
  const names = ids => ids.map(i => [h("button", {class: "small", style: "min-height:32px;padding:3px 8px;margin:2px", onclick: () => { S.picked = i; S.all = true; store.save(); draw(); document.getElementById("detail").scrollIntoView({behavior: "smooth"}); }}, i)]);
  return h("p", {style: "margin-top:8px"}, "Against the build before: ", h("strong", {}, `${r.fixed.length} repaired`), " ", names(r.fixed), r.broke.length ? [" and ", h("strong", {}, `${r.broke.length} broken`), " ", names(r.broke)] : " and none broken.");
}
function setBuild(key, value) {
  if (S.settings[key] === value) return;
  S.previous = {...S.settings}; S.settings = {...S.settings, [key]: value}; S.picked = ""; refresh();
}
function limit(text, key, max) {
  return h("label", {}, text, h("input", {type: "number", min: 0, max, value: S[key], style: "width:110px", onchange: e => {
    const n = Number(e.target.value);
    if (e.target.value.trim() === "" || !Number.isInteger(n) || n < 0 || n > max) { e.target.setCustomValidity(`Write a whole number from 0 to ${max}.`); e.target.reportValidity(); return; }
    e.target.setCustomValidity("");
    S[key] = n; refresh();
  }}));
}
function questions(r) {
  const rows = r.results.filter(x => S.all || x.outcome !== "right"), one = r.results.find(x => x.id === S.picked);
  return h("div", {class: "split"},
    h("section", {class: "card"}, h("h2", {}, S.all ? "All test questions" : `Questions not answered right (${rows.length})`),
      h("button", {onclick: () => { S.all = !S.all; store.save(); draw(); }}, S.all ? "Show only the failed ones" : "Show all 30 questions"),
      h("div", {style: "margin-top:8px"}, rows.length ? rows.map(x => h("button", {class: "q", "aria-current": String(x.id === S.picked), onclick: () => { S.picked = x.id; store.save(); draw(); if (innerWidth < 861) document.getElementById("detail").scrollIntoView({behavior: "smooth"}); }},
        tag(x.outcome), h("strong", {}, x.id + " "), x.question, h("br"), h("small", {}, `${x.option}, service on ${x.date}`))) : h("p", {}, "None. Each question got a right answer or went to a person as it should."))),
    h("section", {class: "card", id: "detail"}, one ? detail(one) : h("p", {}, "Choose a question to see what was quoted and which wording counts.")));
}
function detail(x) {
  const a = x.said, silent = x.silent;
  const out = [h("h2", {}, x.question), h("p", {class: "muted"}, `${x.group}, ${x.option}, date of service ${x.date} `, tag(x.outcome)), x.why && !(a && a.handed_over) && h("p", {}, x.why)];
  if (!a) return [...out, h("p", {}, "Confirm the new answer at the top of this page. Until then this test counts neither for nor against the build."), timeline(x.id && result.stale.find(s => s.id === x.id).history, x.date)];
  out.push(h("div", {class: "pair"},
    h("div", {class: x.outcome === "right" ? "ok" : x.outcome.startsWith("handed") ? "" : "bad"}, h("b", {}, "The assistant tells the caller"),
      a.handed_over ? [h("q", {}, "A person takes this question."), h("span", {class: "small muted"}, a.reason)]
        : [h("q", {}, a.answer), a.cited && h("span", {class: "small muted"}, `Quoted from ${a.cited.doc}, section ${a.cited.section}, in effect from ${a.cited.effective}`)]),
    h("div", {class: "ok"}, h("b", {}, "The plan expert's answer"),
      silent ? [h("q", {}, "The plan does not mention this. A person must take it."), h("span", {class: "small muted"}, "Silence in a plan document is not a yes and not a no.")]
        : [h("q", {}, x.value + (x.condition ? `. Also: ${x.condition}` : "")), h("span", {class: "small muted"}, `From ${x.basis.replace(" | ", ", section ").replace("/", ", row ")}`)])));
  if (a.history.length) out.push(timeline(a.history, x.date));
  if (a.checks.length) out.push(checks(a));
  out.push(found(a), h("button", {style: "margin-top:12px", onclick: () => { S.form = {group: x.group, option: x.option, date: x.date, question: x.question}; asked = null; show("ask"); }}, "Ask this question yourself"));
  return out;
}
function checks(a) {
  return h("div", {}, h("h3", {}, "Checks before a caller hears it"), S.tab === "release" && S.settings.unsure === "answer" && a.checks.some(c => c.problem) && h("p", {class: "small"}, "This build answers although a check fails."), h("ul", {class: "checks"}, a.checks.map(c => h("li", {}, h("span", {class: "tag " + (c.problem ? "bad" : "ok")}, c.problem ? "fails" : "passes"), " ", c.name, c.problem && h("div", {class: "small muted"}, c.problem)))));
}
function found(a) {
  return h("details", {}, h("summary", {}, `Text the search found (${a.found.length} ${a.found.length === 1 ? "piece" : "pieces"}, ${a.words_sent} words)`), a.found.map(f => h("pre", {}, `${f.doc}, search score ${f.score}\n\n${f.text}`)));
}
function timeline(items, date) {
  if (!items || !items.length) return null;
  const t = d => Date.parse(d), from = Math.min(t(date), ...items.map(i => t(i.effective))) - 40 * 864e5, to = Math.max(t(date), ...items.map(i => t(i.effective))) + 150 * 864e5;
  const pos = d => Math.max(0, Math.min(100, (t(d) - from) / (to - from) * 100)), at = pos(date);
  const far = new Date(to).toISOString().slice(0, 10);
  const ends = i => items.filter(j => j.effective > i.effective && j.state !== "other option").map(j => j.effective).sort()[0] || far;
  const label = {"in force": "in force", "replaced": "replaced", "not started": "not started yet", "other option": "for another plan option", "in conflict": "in conflict"};
  return h("div", {}, h("h3", {}, `Versions of section ${items[0].section}, ${items[items.length - 1].heading}`),
    h("div", {class: "time"}, items.map(i => [h("div", {class: "lanename"}, `from ${i.effective}: ${i.doc}`), h("div", {class: "lane"}, h("i", {class: i.state === "in force" ? "force" : "", style: `left:${pos(i.effective)}%;right:${100 - pos(ends(i))}%`}))]),
      h("div", {class: "mark", style: `left:${at}%`}, h("em", {style: at > 55 ? "right:0" : "left:0"}, `service ${date}`))),
    h("div", {class: "scroll"}, h("table", {class: "small versions"}, h("tbody", {}, items.map(i => h("tr", {}, h("td", {}, h("span", {class: "tag " + (i.state === "in force" ? "ok" : "")}, label[i.state])), h("td", {}, `${i.doc}, signed ${i.adopted}`), h("td", {}, i.text)))))));
}
function stalePanel(r) {
  return h("section", {class: "card", style: "border-color:var(--amber)"}, h("h2", {}, `The plan expert must confirm ${r.stale.length === 1 ? "1 test answer" : `${r.stale.length} test answers`}`),
    h("p", {}, "A new document changed the wording behind these tests. Judged by the old answers, a correct assistant would fail."),
    r.stale.map(s => {
      const value = h("input", {value: s.suggested_value, maxlength: 120}), condition = h("input", {value: s.suggested_condition, maxlength: 200});
      return h("div", {style: "border-top:1px solid var(--line);padding:12px 0"}, h("strong", {}, `${s.id} ${s.question}`), h("p", {class: "small muted"}, `${s.option}, service on ${s.date}`),
        h("p", {}, s.silent ? "Approved answer: the plan does not mention this, a person takes the question." : `Approved answer: ${s.value}${s.condition ? ". Also: " + s.condition : ""} (${s.old_doc})`),
        h("p", {}, s.now_basis ? `Wording now in force: "${s.now_text}" (${s.now_basis.split(" | ")[0]})` : "No single wording is in force now, because the documents conflict or the section was deleted. Settle the documents first."),
        s.refused && h("p", {class: "error"}, s.refused),
        s.now_basis && h("div", {class: "row"}, h("label", {class: "grow"}, "New answer, in the words of the plan", value), h("label", {class: "grow"}, "Condition the caller must hear", condition),
          h("button", {class: "main", onclick: () => {
            if (!value.value.trim()) { value.setCustomValidity("Write the new answer first."); value.reportValidity(); value.oninput = () => value.setCustomValidity(""); return; }
            S.confirmed = {...S.confirmed, [s.id]: {value: value.value.trim(), condition: condition.value.trim(), basis: s.now_basis}}; refresh();
          }}, `Confirm answer ${s.id}`)));
    }));
}

/* Ask a question */
function groups() {
  const all = {};
  for (const d of [...sample.documents, ...(S.added || [])]) all[d.group] = [...new Set([...(all[d.group] || []), ...d.options])];
  return all;
}
function askTab() {
  const g = groups(), f = S.form;
  if (!g[f.group]) f.group = Object.keys(g)[0];
  if (!g[f.group].includes(f.option)) f.option = g[f.group][0] || "";
  const set = k => e => { f[k] = e.target.value; store.save(); if (k === "group") draw(); };
  const select = (k, list) => h("select", {onchange: set(k)}, list.map(v => h("option", {value: v, selected: v === f[k]}, v)));
  const names = CHOICES.map(([k, , o]) => o.find(x => x[0] === S.settings[k])[1].toLowerCase()).join("; ");
  return [h("section", {class: "card"}, h("h2", {}, "Ask what a caller would ask"),
    h("p", {class: "muted small"}, `The current build answers: ${names}. Change it on the Release check tab. `, sample.model ? "A language model words the answer and code checks it." : "No model address is set, so the wording is quoted by rules."),
    h("form", {onsubmit: send}, h("div", {class: "row"}, h("label", {}, "Employer", select("group", Object.keys(g))), h("label", {}, "Plan option", select("option", g[f.group])),
      h("label", {}, "Date of service", h("input", {type: "date", value: f.date, required: true, onchange: set("date")}))),
      h("div", {class: "row", style: "margin-top:10px"}, h("label", {class: "grow"}, "Question", h("input", {value: f.question, maxlength: 500, oninput: set("question")})),
        h("button", {class: "main", type: "submit", disabled: busy}, busy ? "Reading the plan..." : "Ask the assistant"))),
    error && h("p", {class: "error"}, error)),
    asked && h("section", {class: "card"}, reply(asked))];
}
async function send(e) {
  e.preventDefault();
  if (busy) return;
  busy = true; error = ""; asked = null; draw();
  const form = {...S.form}, state = S;
  try { const d = {...await call("/api/ask", {...form, settings: S.settings, documents: S.documents, visitor}), date: form.date}; if (S !== state) return; asked = d; } catch (x) { if (S !== state) return; error = x.message; }
  busy = false; draw();
}
function reply(a) {
  const failed = a.handed_over ? [] : a.checks.filter(c => c.problem);
  return [h("h2", {}, a.handed_over ? "A person takes this question" : a.answer),
    failed.length > 0 && h("p", {class: "error"}, `Do not rely on this answer. ${failed[0].problem} The current build tells the caller anyway. On the Release check tab, "Hand the question to a person" stops it.`),
    a.handed_over ? h("p", {}, a.reason, a.quote ? ` The closest wording was: "${a.quote}"` : "") :
      [a.cited && h("p", {class: "muted"}, `Quoted from ${a.cited.doc}, section ${a.cited.section} ${a.cited.heading}, in effect from ${a.cited.effective}`),
        h("p", {}, h("span", {class: "tag"}, a.source === "model" ? "Worded by a model, checked by code" : "Quoted by rules, no model"), " ", h("span", {class: "small muted"}, a.source_note))],
    a.masked > 0 && h("p", {}, `${a.masked} personal ${a.masked === 1 ? "detail was" : "details were"} masked before the search. The question became: "${a.asked}"`),
    a.checks.length > 0 && checks(a), a.history.length > 0 && timeline(a.history, a.date), found(a)];
}

/* Plan documents */
function documentsTab() {
  const area = h("textarea", {rows: 14, "aria-label": "Text of the amendment or plan document", oninput: e => { S.draft = e.target.value; store.save(); }});
  area.value = S.draft;
  return [h("section", {class: "card"}, h("h2", {}, "Add an amendment or a plan document"),
    h("p", {}, "Paste its text, or load the sample. It replaces the sections and table rows it names, from its effective date."),
    h("p", {class: "muted small"}, "Needed at the top: Document, Group and Effective, and for a plan document also Kind and Options. Sections start with a line such as ## 3.1 Physical therapy. Your text stays in this browser tab and is sent only to run a check."),
    h("p", {}, h("button", {onclick: () => { S.draft = sample.new_amendment; note = error = ""; store.save(); draw(); }}, "Load the amendment that arrived today")),
    area, h("p", {style: "margin-top:10px"}, h("button", {class: "main", disabled: busy, onclick: () => add(area.value)}, "Add to the library")),
    error && h("p", {class: "error"}, error), note && h("div", {class: "done"}, note)),
    h("section", {class: "card"}, h("h2", {}, "Documents in the library"), [...sample.documents, ...(S.added || [])].map(d => h("details", {}, h("summary", {}, h("strong", {}, d.name), h("span", {class: "muted"}, ` ${d.kind}, starts ${d.effective}, signed ${d.adopted}, ${d.options.join(" and ") || "all options"}`)),
      h("div", {class: "scroll"}, h("table", {class: "small"}, h("tbody", {}, d.units.map(u => h("tr", {}, h("td", {}, u.section), h("td", {}, u.label || u.heading), h("td", {}, u.text)))))))))];
}
async function add(text) {
  if (busy) return;
  const state = S;
  busy = true; error = note = ""; draw();
  try {
    const d = await call("/api/document", {text, documents: S.documents});
    if (S !== state) return;
    S.documents = [...S.documents, text]; S.added = [...(S.added || []), d]; S.draft = "";
    note = [h("p", {}, h("strong", {}, `${d.name} was added.`), ` It holds ${d.units.length} ${d.units.length === 1 ? "change" : "sections or rows"}, valid from ${d.effective}.`),
      d.days_back > 0 && h("p", {}, `It starts ${d.days_back} ${d.days_back === 1 ? "day" : "days"} before it was signed. Answers given for those dates may have been wrong.`),
      d.new_sections.length > 0 && h("p", {}, `Not known before in this employer's documents: ${d.new_sections.slice(0, 5).join("; ")}${d.new_sections.length > 5 ? ` and ${d.new_sections.length - 5} more` : ""}. Check the section numbers if these should replace something.`),
      h("p", {}, d.stale.length ? `It changes the wording behind ${d.stale.length === 1 ? "test" : "tests"} ${d.stale.join(" and ")}. The plan expert must confirm the new ${d.stale.length === 1 ? "answer" : "answers"}.` : "No test depends on wording it changes."),
      h("button", {onclick: () => show("release")}, "Go to the release check")];
    S.previous = null;
    busy = false; const keep = note; await refresh(); note = keep; draw();
  } catch (e) { if (S !== state) return; error = e.message; busy = false; draw(); }
}
document.getElementById("reset").addEventListener("click", () => { S = fresh(); result = asked = null; note = error = ""; store.save(); refresh(); });
async function start() {
  error = ""; draw();
  history.replaceState({tab: S.tab}, "");
  try { sample = await call("/api/sample"); } catch (e) { error = e.message; draw(); return; }
  refresh();
}
start();
