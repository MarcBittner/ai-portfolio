import { apply, call, copy, download, field, h, knobLabels, pick, render, say, state } from "./app.js";

const slug = (title, taken) => {
  const base = title.toLowerCase().replace(/[^a-z0-9]+/g, "-").replace(/^-+|-+$/g, "").slice(0, 34) || "document";
  let id = base;
  for (let n = 2; taken.includes(id); n++) id = `${base}-${n}`;
  return id;
};
const value = (id) => document.getElementById(id).value;
const change = (edit, more) => { const w = copy(state.w); const stop = edit(w); return stop ? say(stop) : apply(w, state.trial, more).then((done) => { if (done) say("Saved in this browser. All questions were run again.", true); return done; }); };

/** Runs a save and puts back what was typed in the other fields of the screen. */
async function keeping(ids, job) {
  const typed = ids.map((id) => [id, value(id)]);
  if (await job()) typed.forEach(([id, text]) => { const box = document.getElementById(id); if (box) box.value = text; });
}

function layout(items, name, onadd, form) {
  return h("div", { class: "edit" },
    h("section", { class: "card" },
      h("button", { class: "main", onclick: onadd }, `Add a ${name}`),
      h("div", { class: "list gap" }, items.map((text, n) => h("button", { id: `item-${n}`, "aria-current": String(state.edit === n), onclick: () => { state.edit = n; say(""); render(); } }, text)))),
    h("section", { class: "card form" }, form));
}

export function documentsScreen() {
  const { w } = state;
  const isNew = state.edit === -1;
  const d = isNew ? { id: "", title: "", readers: ["everyone"], replaced_by: null, text: "" } : w.documents[state.edit] || w.documents[0];
  const readers = ["everyone", ...w.teams.map((t) => t.name)];
  const file = h("input", { type: "file", id: "doc-file", accept: ".txt,.md,text/plain,text/markdown", onchange: async (e) => {
    const f = e.target.files[0];
    if (!f) return;
    if (f.size > 40000) return say("A document may hold at most 8,000 characters. Split the file first.");
    document.getElementById("doc-text").value = await f.text();
    if (!value("doc-title")) document.getElementById("doc-title").value = f.name.replace(/\.\w+$/, "");
  } });
  const save = () => change((next) => {
    const doc = { id: d.id || slug(value("doc-title"), w.documents.map((x) => x.id)), title: value("doc-title"),
      readers: readers.filter((r, n) => document.getElementById(`reader-${n}`).checked), replaced_by: value("doc-replaced") || null, text: value("doc-text") };
    if (isNew) next.documents.push(doc); else next.documents[state.edit] = doc;
  }, { edit: isNew ? w.documents.length : state.edit });
  const remove = () => change((next) => {
    const used = w.questions.filter((q) => q.document === d.id).map((q) => q.id);
    if (used.length) return `${d.title} is the source of ${used.join(", ")}. Change those questions first.`;
    next.documents = next.documents.filter((x) => x.id !== d.id).map((x) => (x.replaced_by === d.id ? { ...x, replaced_by: null } : x));
  }, { edit: 0 });
  return layout(w.documents.map((x) => x.title), "document", () => { state.edit = -1; render(); }, [
    h("h2", {}, isNew ? "New document" : d.title),
    field("Title", h("input", { id: "doc-title", value: d.title, maxlength: 80 })),
    h("fieldset", {}, h("legend", {}, "Who may read it. With nothing ticked, nobody."),
      readers.map((r, n) => h("label", {}, h("input", { type: "checkbox", id: `reader-${n}`, checked: d.readers.includes(r) }), ` ${r === "everyone" ? "Everyone" : r}`))),
    field("Replaced by", pick(d.replaced_by || "", [["", "Nothing, this is current"], ...w.documents.filter((x) => x.id !== d.id).map((x) => [x.id, x.title])], () => {}, { id: "doc-replaced" })),
    field("Fill from a text or Markdown file", file),
    field("Text. Lines that start with ## are headings.", h("textarea", { id: "doc-text", rows: 18, maxlength: 8000, value: d.text })),
    h("div", { class: "row" }, h("button", { class: "main", onclick: save }, "Save document"), !isNew && h("button", { onclick: remove }, "Delete document"))]);
}

export function questionsScreen() {
  const { w } = state;
  const isNew = state.edit === -1;
  const q = isNew ? { id: "", text: "", team: w.teams[0].name, expect: "answer", document: w.documents[0].id, facts: [], held_back: false } : w.questions[state.edit] || w.questions[0];
  const free = () => { let n = w.questions.length + 1; while (w.questions.some((x) => x.id === `q${n}`)) n++; return `q${n}`; };
  const save = () => change((next) => {
    const answer = value("q-expect") === "answer";
    const made = { id: q.id || free(), text: value("q-text"), team: value("q-team"), expect: value("q-expect"), document: answer ? value("q-document") : null,
      facts: answer ? value("q-facts").split("\n").map((f) => f.trim()).filter(Boolean) : [], held_back: document.getElementById("q-held").checked };
    if (isNew) next.questions.push(made); else next.questions[state.edit] = made;
  }, { edit: isNew ? w.questions.length : state.edit });
  const saveGlossary = () => change((next) => {
    const lines = value("glossary").split("\n").map((l) => l.trim()).filter(Boolean);
    if (lines.some((l) => !/^[^=]+=[^=]+$/.test(l))) return "Write each glossary line as: customer's word = word in the documents";
    next.glossary = lines.map((l) => { const [says, means] = l.split("="); return { says, means }; });
  });
  return layout(w.questions.map((x) => `${x.id} ${x.text}`), "question", () => { state.edit = -1; render(); }, [
    h("h2", {}, isNew ? "New question" : `Question ${q.id}`),
    field("Question, as the employee would ask it", h("input", { id: "q-text", value: q.text, maxlength: 200 })),
    field("Asked by", pick(q.team, w.teams.map((t) => [t.name, t.name]), () => {}, { id: "q-team" })),
    field("Agreed result", pick(q.expect, [["answer", "Answer from the source"], ["decline", "Decline"]], () => {}, { id: "q-expect" })),
    field("Source document", pick(q.document || w.documents[0].id, w.documents.map((d) => [d.id, d.title]), () => {}, { id: "q-document" })),
    field("Facts the answer needs, one per line, word for word as in the source", h("textarea", { id: "q-facts", rows: 3, value: (q.facts || []).join("\n") })),
    h("label", {}, h("input", { type: "checkbox", id: "q-held", checked: q.held_back }), " Hold back: check plans with it, never choose by it"),
    h("div", { class: "row" }, h("button", { class: "main", onclick: () => keeping(["glossary"], save) }, "Save question"),
      !isNew && h("button", { onclick: () => change((next) => { next.questions.splice(w.questions.indexOf(q), 1); }, { edit: 0 }) }, "Delete question")),
    field("Customer glossary, one per line: customer's word = word in the documents", h("textarea", { id: "glossary", rows: 4, value: w.glossary.map((t) => `${t.says} = ${t.means}`).join("\n") })),
    h("div", {}, h("button", { onclick: () => keeping(["q-text", "q-team", "q-expect", "q-document", "q-facts"], saveGlossary) }, "Save glossary"))]);
}

export function limitsScreen() {
  const { w } = state;
  const labels = knobLabels();
  const number = (id, v) => h("input", { type: "number", min: 0, step: "any", id, value: v });
  const read = (id) => (value(id) === "" ? -1 : Number(value(id)));
  // Also run before a team is added or removed, so that other edits on this screen are kept.
  const collect = (next) => {
    const renamed = {};
    next.teams = w.teams.map((t, n) => { renamed[t.name] = value(`team-${n}`).trim(); return { name: renamed[t.name], people: read(`people-${n}`) }; });
    next.documents.forEach((d) => { d.readers = d.readers.map((r) => renamed[r] ?? r); });
    next.questions.forEach((q) => { q.team = renamed[q.team]; });
    for (const knob of Object.keys(labels.knob)) for (const o of Object.keys(labels.option[knob])) next.effort[knob][o] = read(`effort-${knob}-${o}`);
    next.questions_per_month = read("volume");
    next.price_per_million = read("price");
    next.name = value("pilot-name");
  };
  const save = () => change(collect);
  const dropTeam = (t, place) => change((next) => {
    if (w.questions.some((q) => q.team === t.name)) return `${t.name} still asks questions. Move or delete those first.`;
    collect(next);
    const [gone] = next.teams.splice(place, 1);
    next.documents.forEach((d) => { d.readers = d.readers.filter((r) => r !== gone.name); });
  });
  const addTeam = () => change((next) => { collect(next); let n = 1; while (next.teams.some((t) => t.name === `New team ${n}`)) n++; next.teams.push({ name: `New team ${n}`, people: 10 }); });
  const openFile = async (e) => {
    const f = e.target.files[0];
    if (!f) return;
    const text = await f.text();
    e.target.value = "";
    let made;
    try { made = JSON.parse(text); } catch { return say("That file is not a pilot saved from this desk."); }
    try {
      const whole = await call("open", { workspace: made });
      await apply(whole, copy(whole.pilot), { screen: "check", plan: null, open: null });
    } catch (error) { say(`This pilot file cannot be used. ${error.message}`); }
  };
  return h("div", { class: "work" },
    h("section", { class: "card form" }, h("h2", {}, "Teams"),
      h("div", { class: "scroll" }, h("table", { class: "people" }, h("thead", {}, h("tr", {}, h("th", {}, "Team"), h("th", {}, "People"), h("th", {}, ""))),
        h("tbody", {}, w.teams.map((t, n) => h("tr", {}, h("td", {}, h("input", { id: `team-${n}`, "aria-label": "Team name", value: t.name, maxlength: 80 })), h("td", {}, number(`people-${n}`, t.people)),
          h("td", {}, h("button", { onclick: () => dropTeam(t, n) }, "Remove"))))))),
      h("div", {}, h("button", { onclick: addTeam }, "Add a team")),
      h("h2", {}, "Work to reach each setting, in days"),
      h("p", { class: "soft small" }, "Counted only for settings that differ from the pilot."),
      h("div", { class: "scroll" }, h("table", { class: "effort" }, h("tbody", {}, Object.entries(labels.option).map(([knob, options]) => h("tr", {}, h("th", {}, labels.knob[knob]),
        h("td", {}, h("div", { class: "row" }, Object.entries(options).map(([o, text]) => field(text, number(`effort-${knob}-${o}`, w.effort[knob][o]))))))))))),
    h("section", { class: "card form" }, h("h2", {}, "Prompt cost"),
      field("Questions a month", number("volume", w.questions_per_month)), field("Dollars per million prompt tokens", number("price", w.price_per_million)),
      h("h2", {}, "Your own pilot"),
      field("Name of the pilot", h("input", { id: "pilot-name", value: w.name, maxlength: 200 })),
      h("div", {}, h("button", { class: "main", onclick: save }, "Save this screen")),
      h("p", { class: "soft small" }, "Everything you change stays in this browser. Save it as a file to keep it or to pass it on."),
      h("div", {}, h("button", { onclick: () => download("pilot.json", JSON.stringify(w, null, 1), "application/json") }, "Save pilot file")),
      field("Open pilot file", h("input", { type: "file", id: "pilot-file", accept: ".json,application/json", onchange: openFile }))));
}
