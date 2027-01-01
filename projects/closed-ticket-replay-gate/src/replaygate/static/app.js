const $ = (id) => document.getElementById(id);

function h(tag, attrs, ...kids) {
  const el = document.createElement(tag);
  for (const [k, v] of Object.entries(attrs || {})) {
    if (v === undefined || v === null || v === false) continue;
    if (k.startsWith("on")) el.addEventListener(k.slice(2), v);
    else if (k === "value" || k === "checked" || k === "disabled") el[k] = v;
    else if (k === "style") el.style.cssText = v;
    else el.setAttribute(k, v);
  }
  el.append(...kids.flat(9).filter((x) => x !== null && x !== undefined && x !== false));
  return el;
}

const KEY = "closed-ticket-replay";
const PERSON = "Hand to a person";
const TABS = [["replay", "Replay"], ["live", "First two weeks live"], ["try", "Try one ticket"], ["sheet", "Process sheet"]];
const MODE = { alone: "Sends alone", approve: "Person approves", person: "Person answers" };
const RISK = { information: "Information", account: "Account change", restricted: "Restricted: always a person" };

let base = null;      // the sample as the server gives it
let S = null;         // everything the visitor can change; kept in this tab only
let result = null, missed = null, before = null, live = null, tried = null, open = null, editing = null;
let turn = 0, busy = false;

const num = (x, d = 0) => x.toLocaleString("en-GB", { maximumFractionDigits: d, minimumFractionDigits: 0 });
const pct = (x) => (x >= 0.1 ? Math.round(x * 100 + 1e-9) : Math.round(x * 1000 + 1e-9) / 10) + "%";
const odds = (x) => num(x, x < 10 ? 1 : 0);
const plural = (n, word) => `${num(n)} ${word}${n === 1 ? "" : "s"}`;
const label = (f) => f.replaceAll("_", " ");

async function api(path, body) {
  let r;
  try {
    r = await fetch("/api/" + path, body === undefined ? {} : {
      method: "POST", headers: { "content-type": "application/json" }, body: JSON.stringify(body) });
  } catch {
    throw new Error("The server did not answer. Your work is still on this page. Press the button again in a moment.");
  }
  const data = await r.json().catch(() => null);
  if (!r.ok) throw new Error(data?.detail || "The server could not do that. Your work is still on this page.");
  return data;
}

const work = () => ({ data: S.data, map: S.map, answers: S.answers, settings: S.settings });

function keep() {
  try { sessionStorage.setItem(KEY, JSON.stringify(S)); } catch { sessionStorage.removeItem(KEY); }
}

function say(text) { $("note").textContent = text || ""; }

// Runs one job at a time: a second click while busy does nothing, and a late answer never overwrites a newer one.
async function job(fn) {
  if (busy) return;
  busy = true;
  const mine = ++turn;
  say("");
  document.querySelectorAll("main button").forEach((b) => { b.disabled = true; });
  try { await fn(() => mine === turn); } catch (e) { if (mine === turn) say(e.message); }
  if (mine === turn) { busy = false; draw(); }
}

const fresh = () => ({ data: { kind: "sample", with_live: false }, map: structuredClone(base.map), answers: structuredClone(base.answers),
  settings: { ...base.settings }, fields: base.fields, after: base.after_reply, count: base.tickets, searched: false });

// Applies a change only if the server accepts it, so a refused edit leaves the map as it was.
async function change(edit, current) {
  const old = S;
  const next = structuredClone(S);
  edit(next);
  S = next;
  try {
    const r = await api("replay", work());
    const m = S.searched ? await api("missed", work()) : null;
    if (!current()) return;
    before = result; result = r; missed = m; live = null; tried = null; keep();
  } catch (e) { if (S === next) S = old; throw e; }
}

const edit = (fn) => job((current) => change(fn, current));

/* ---------- Replay ---------- */

function verdict() {
  const t = result.totals;
  const can = result.paths.filter((p) => p.mode === "alone").length;
  const all = result.paths.length;
  const agree = t.checked ? 1 - t.wrong / t.checked : 0;
  const per = result.monthly ? " a month" : " in these tickets";
  const was = (k, d) => (before && Math.abs(before.totals[k] - t[k]) >= (d ? 0.05 : 0.5)
    ? h("span", { class: "was" }, ` It was ${num(before.totals[k], d)}.`) : null);
  const worst = result.paths.filter((p) => p.mode !== "alone" && p.checked).sort((a, b) => b.wrong - a.wrong)[0];
  return h("section", { class: "card verdict" },
    h("div", {},
      h("h2", {}, can === all ? "Yes, every step may send alone." : can ? `${can} of ${plural(all, "step")} may send alone.` : "No step may send alone yet."),
      h("p", {}, t.checked ? `The map gives the same answer as the agents on ${pct(agree)} of the checked tickets. ` : "No checked ticket gets an answer from this map. ",
        t.wrong_if_all_sent >= 0.5 && `If every step sent its answer today, about ${num(t.wrong_if_all_sent)} wrong replies${per} would reach customers.`),
      worst && worst.wrong > 0 && h("p", {}, "Most of the wrong ones come from ", h("strong", {}, worst.answer), `: ${worst.wrong} of ${worst.checked} checked.`),
      h("div", { class: "row" },
        !missed && h("button", { class: "main", type: "button", onclick: search }, "Find what the map missed"),
        missed && can > 0 && h("button", { class: missed.held.length ? "" : "main", type: "button", onclick: () => { location.hash = "live"; } }, "Go to the first two weeks live"))),
    h("dl", { class: "sums" },
      h("div", {}, h("dt", {}, `wrong replies${per} if every step sent alone.`, was("wrong_if_all_sent", 0)), h("dd", {}, num(t.wrong_if_all_sent))),
      h("div", {}, h("dt", {}, `wrong replies${per} with the decisions below.`, was("wrong_with_gate", 1)), h("dd", {}, num(t.wrong_with_gate, 1))),
      h("div", {}, h("dt", {}, `agent hours saved${per} with the decisions below.`, was("hours_saved", 0),
        !result.timed && " Your file has no minutes, so 10 per ticket are assumed."), h("dd", {}, num(t.hours_saved)))));
}

const search = () => job(async (current) => {
  const m = await api("missed", work());
  if (!current()) return;
  missed = m; S.searched = true; before = null; keep();
});

function found() {
  if (!missed) return null;
  const none = !missed.held.length;
  return h("section", { class: "card found" },
    h("h2", {}, none ? "No further exception found" : missed.held.length === 1 ? "One exception the map missed" : `${missed.held.length} exceptions the map missed`),
    h("p", { class: "small" }, `${num(missed.tried)} conditions were tried on three of every five tickets. An exception is offered only when it also holds on the two kept back.`,
      none && " What is still wrong has no pattern in the fields or words that this search can see."),
    missed.held.map((c) => h("article", { class: "cand" },
      h("h3", {}, `“${c.of_answer}” is the wrong answer when ${c.say}`),
      h("p", {}, `In the searched tickets ${c.look.wrong + c.look.right} fit this, and ${c.look.wrong} of them got the wrong answer. `,
        `In the tickets kept back ${c.check.wrong + c.check.right} fit, ${c.check.wrong} wrong. Agents answered: `,
        c.agents.map((a) => `${a.answer} (${a.times})`).join(", ") + "."),
      c.step.answer === PERSON && h("p", {}, "The agents did not agree on one answer, so the proposal is to hand these to a person."),
      h("details", {}, h("summary", {}, "Read three of these tickets"), c.examples.map(example(c.of_answer))),
      h("button", { class: c === missed.held[0] ? "main" : "", type: "button", onclick: () => edit((s) => s.map.steps.push(c.step)) },
        `Add this exception: ${c.step.answer}`))),
    missed.dropped.length > 0 && h("details", {}, h("summary", {}, `${missed.dropped.length} looked good and did not hold`),
      missed.dropped.map((c) => h("p", { class: "small" }, `${c.of_answer}, when ${c.say}: wrong ${c.look.wrong} of ${c.look.wrong + c.look.right} in the search, but ${c.check.wrong} of ${c.check.wrong + c.check.right} in the tickets kept back.`))));
}

const example = (sent) => (t) => h("div", {}, h("blockquote", {}, t.message),
  h("p", { class: "small" }, `Ticket ${t.id}. The map would send: ${sent}. The agent did: ${t.did}.`));

function strip(p) {
  const shown = p.strip.slice(-400);
  return [h("div", { class: "strip", "aria-hidden": "true" }, [...shown].map((c) => h("i", c === "x" ? { class: "x" } : {}))),
    h("div", { class: "small" }, `${num(p.checked)} checked, ${num(p.wrong)} wrong.`, shown.length < p.strip.length && " The latest 400 are drawn.",
      ` ${num(p.a_month)} tickets${result.monthly ? " a month" : ""}.`)];
}

function bar(p) {
  const top = Math.max(0.1, Math.min(1, Math.max(p.worst, p.limit) * 1.15));
  const at = (x) => `${Math.min(100, (x / top) * 100).toFixed(1)}%`;
  return [h("div", { class: "bar", "aria-hidden": "true" }, h("b", { style: `left:${at(p.rate)};width:calc(${at(p.worst - p.rate)} + 4px)` }), h("u", { style: `left:${at(p.limit)}` })),
    h("div", { class: "small" }, `${pct(p.rate)} wrong, at worst ${pct(p.worst)}. Limit ${pct(p.limit)}.`)];
}

function steps() {
  const raw = Object.fromEntries(S.map.steps.map((s) => [s.id, s]));
  let n = 0;
  return h("section", { class: "card" },
    h("h2", {}, "The process map, step by step"),
    h("p", { class: "small" }, "The first step that fits a ticket answers it, and an exception goes before its step. Each mark is one checked ticket; a tall red one got a wrong answer. ",
      "The dark bar runs from the share that was wrong to the worst it could be at 95% confidence. The red line is the limit."),
    result.paths.map((p) => {
      const s = raw[p.id];
      const counts = p.answer !== PERSON;
      if (!p.exception_of) n += 1;
      return h("article", { class: "step" + (p.exception_of ? " exc" : "") },
        h("div", {}, h("div", { class: "when" }, p.exception_of ? "except when " : `${n}. When `, p.when),
          h("div", { class: "answer" }, p.answer), p.risk && h("div", { class: "small" }, RISK[p.risk]),
          h("button", { class: "link", type: "button", onclick: () => { editing = editing === p.id ? null : p.id; draw(); } }, editing === p.id ? "Close" : "Edit"),
          (p.exception_of || result.paths.filter((x) => !x.exception_of).length > 1) &&
            h("button", { class: "link", type: "button", onclick: () => edit((x) => { x.map.steps = x.map.steps.filter((y) => y.id !== p.id && y.exception_of !== p.id); }) }, "Remove")),
        h("div", {}, counts ? strip(p) : h("div", { class: "small" }, `${num(p.tickets)} closed tickets go to a person here.`),
          p.examples.length > 0 && h("details", {}, h("summary", {}, "Read wrong replies"), p.examples.map(example(p.answer)))),
        h("div", {}, h("span", { class: "tag " + p.mode }, MODE[p.mode]), h("div", {}, p.reason), counts && p.checked > 0 && p.risk !== "restricted" && bar(p)),
        editing === p.id && h("div", { class: "full" }, stepForm(s)));
    }),
    h("p", {}, `Otherwise: ${PERSON} (${num(result.no_step)} of ${num(result.tickets)} closed tickets).`, result.skipped > 0 && ` ${num(result.skipped)} rows without an agent's answer were left out.`),
    h("div", { class: "row" },
      h("button", { type: "button", onclick: () => { editing = editing === "new" ? null : "new"; draw(); } }, "Add a step or exception by hand")),
    editing === "new" && stepForm(null));
}

function stepForm(s) {
  const now = { of: s ? s.exception_of : S.map.steps.find((x) => !x.exception_of).id, answer: s?.answer || PERSON,
    when: structuredClone(s?.when?.length ? s.when : s ? [] : [{ field: "", value: "", words: [""] }]) };
  const box = h("form", { class: "form", onsubmit: (e) => { e.preventDefault(); save(); } });
  const fields = Object.keys(S.fields);
  function save() {
    const when = now.when.map((c) => (c.words.length ? { field: "", value: "", words: c.words.map((w) => w.trim()).filter(Boolean) } : c));
    if (when.some((c) => !c.words.length && !c.field)) { say("Write at least one word, or choose a field."); return; }
    editing = null;
    edit((x) => {
      if (s) { Object.assign(x.map.steps.find((y) => y.id === s.id), { when, answer: now.answer }); return; }
      let n = 1;
      const stem = now.of ? `${now.of}-` : "s";
      while (x.map.steps.some((y) => y.id === stem + n)) n += 1;
      x.map.steps.push({ id: stem + n, when, answer: now.answer, exception_of: now.of });
    });
  }
  function paint() {
    box.replaceChildren(...[
      !s && h("label", {}, "Where it belongs", h("select", { onchange: (e) => { now.of = e.target.value || null; } },
        S.map.steps.filter((x) => !x.exception_of).map((x) => h("option", { value: x.id }, `Exception to: ${x.answer}`)),
        h("option", { value: "" }, "A new step after the others"))),
      now.when.map((c, i) => h("div", { class: "fields" },
        h("label", {}, i ? "and" : "When", h("select", { onchange: (e) => {
          now.when[i] = e.target.value ? { field: e.target.value, value: (S.fields[e.target.value] || [""])[0] || "", words: [] } : { field: "", value: "", words: [""] }; paint(); } },
          h("option", { value: "", selected: c.words.length > 0 }, "the message says"), fields.map((f) => h("option", { value: f, selected: c.field === f }, label(f))))),
        c.words.length
          ? h("label", {}, "One of these words, with commas between", h("input", { value: c.words.join(", "), maxlength: 300, oninput: (e) => { c.words = e.target.value.split(","); } }))
          : h("label", {}, "is", S.fields[c.field]?.length
            ? h("select", { onchange: (e) => { c.value = e.target.value; } }, S.fields[c.field].map((v) => h("option", { value: v, selected: v === c.value }, v || "(empty)")))
            : h("input", { value: c.value, maxlength: 200, oninput: (e) => { c.value = e.target.value; } })),
        now.when.length > (now.of ? 1 : 0) && h("div", { class: "row end" }, h("button", { type: "button", onclick: () => { now.when.splice(i, 1); paint(); } }, "Drop condition")))),
      h("label", {}, "Answer", h("select", { onchange: (e) => { now.answer = e.target.value; } },
        [PERSON, ...S.answers.map((a) => a.name)].map((a) => h("option", { value: a, selected: a === now.answer }, a)))),
      h("div", { class: "row" }, h("button", { class: "main" }, s ? "Save and replay" : "Add and replay"),
        now.when.length < 5 && h("button", { type: "button", onclick: () => { now.when.push({ field: "", value: "", words: [""] }); paint(); } }, "Add condition")),
    ].flat().filter(Boolean));
  }
  paint();
  return box;
}

function limits() {
  const box = (k, text, min, max) => h("label", {}, text, h("input", { type: "number", min, max, step: "any", value: S.settings[k],
    onchange: (e) => {
      const v = e.target.valueAsNumber;
      if (!(v >= min && v <= max)) { say(`${text}: enter a number from ${min} to ${max}.`); e.target.value = S.settings[k]; return; }
      edit((s) => { s.settings[k] = v; });
    } }));
  return h("section", { class: "card" },
    h("h2", {}, "Limits set by the support lead"),
    h("p", { class: "small" }, "Change one and the decisions above change. A step may send alone only when its worst case is within the limit for its kind of answer."),
    h("div", { class: "fields" }, box("information_limit", "Wrong information replies, at most %", 1, 20), box("account_limit", "Wrong account changes, at most %", 1, 20),
      box("review_minutes", "Minutes to read and approve a draft", 0, 60), box("rework_minutes", "Minutes to put a wrong reply right", 0, 600)),
    h("details", { ...(S.data.kind === "own" ? { open: "" } : {}) }, h("summary", {}, "What kind of answer is each one?"),
      S.data.kind === "own" && h("p", { class: "small" }, "All answers in your file start as account changes, the stricter kind. Mark those that only inform."),
      h("div", { class: "fields" }, S.answers.map((a, i) => h("label", {}, a.name,
        h("select", { onchange: (e) => edit((s) => { s.answers[i].risk = e.target.value; }) },
          Object.entries(RISK).map(([k, v]) => h("option", { value: k, selected: k === a.risk }, v))))))));
}

/* ---------- Live ---------- */

const runLive = () => job(async (current) => { const r = await api("live", work()); if (current()) live = r; });

function liveView() {
  const own = S.data.kind === "own";
  const ready = result.paths.filter((p) => p.mode === "alone");
  const head = h("section", { class: "card" },
    h("h2", {}, own ? "Replay the last quarter of your tickets as if it came after the release" : "What happens when something changes after the release?"),
    h("p", {}, "Only steps that may send alone take part. Each evening the outcomes of the day come in. A right reply lowers the odds that the step has become four times worse than its limit, a wrong one raises them. At 20 to 1 it stops, and from the next morning a person approves its drafts."),
    !ready.length && !live && h("p", {}, h("strong", {}, "No step may send alone yet, so nothing would be sent. "), "Go back to Replay and add the exceptions first."),
    h("button", { class: live ? "" : "main", type: "button", onclick: runLive }, live ? "Run it again" : own ? "Run the last quarter" : "Run the first two weeks"));
  if (!live) return [head];
  const t = live.totals;
  const cell = (c, step, day) => h("td", { class: live.stops.some((s) => s.step === step && s.day === day) ? "stop" : "" },
    h("div", { class: "dots", role: "img", "aria-label": `${c.right} right, ${c.wrong} wrong, ${c.held} held for a person` },
      Array(c.right).fill(0).map(() => h("i")), Array(c.wrong).fill(0).map(() => h("i", { class: "x" })), Array(c.held).fill(0).map(() => h("i", { class: "h" }))),
    c.held ? null : h("div", { class: "small" }, c.odds >= 1 ? `${odds(c.odds)} to 1` : `1 to ${odds(1 / c.odds)}`));
  return [head, h("section", { class: "card" },
    h("h2", {}, live.stops.length ? `Stopped after day ${live.stops[0].day}: ${live.stops.map((s) => s.answer).join(", ")}` : live.cleared.length ? "No step had to be stopped" : "Nothing was sent without a person"),
    live.stops.map((s) => h("p", {}, h("strong", {}, s.answer), ` sent ${plural(s.sent, "reply").replace("replys", "replies")} on its own and ${s.wrong} were wrong. By the evening of day ${s.day} the odds were ${num(s.odds)} to 1.`)),
    h("p", {}, `${num(t.tickets)} tickets came in and ${num(t.sent_alone)} were answered without a person. Customers got ${plural(t.wrong_sent, "wrong reply").replace("replys", "replies")}`,
      live.stops.length ? `; without the stop rule it would have been ${num(t.wrong_without_stop)}.` : "."),
    live.cleared.length > 0 && h("div", { class: "box", tabindex: "0", role: "region", "aria-label": "Replies by day" }, h("table", { class: "days" },
      h("thead", {}, h("tr", {}, h("th", {}, "Step that sends alone"), live.days.map((d) => h("th", {}, `Day ${d.day}`)))),
      h("tbody", {}, live.cleared.map((p) => h("tr", {}, h("th", {}, p.answer), live.days.map((d) => cell(d.steps[p.id], p.id, d.day))))))),
    live.cleared.length > 0 && h("p", { class: "small" }, h("span", { class: "key dots" }, h("i"), "right"), h("span", { class: "key dots" }, h("i", { class: "x" }), "wrong"),
      h("span", { class: "key dots" }, h("i", { class: "h" }), "held for a person"), "Under each day: the odds that the step has gone bad."),
    !own && !S.data.with_live && h("div", { class: "row" }, h("button", { class: "main", type: "button", onclick: learn }, "Add these weeks to the closed tickets"),
      h("span", { class: "small" }, "The replay then shows what changed.")),
    !own && S.data.with_live && h("p", { class: "small" }, "These two weeks are part of the closed tickets in the replay now. The run above still judges each step on the weeks before them, with the map as it is now."))];
}

const learn = () => job(async (current) => {
  await change((s) => { s.data.with_live = true; s.searched = true; }, current);
  if (current()) { before = null; location.hash = "replay"; }
});

/* ---------- Try ---------- */

let form = null;
function tryView() {
  if (!form) form = S.data.kind === "sample" ? structuredClone(base.examples[0]) : { message: "", fields: {} };
  const names = Object.keys(S.fields);
  for (const f of names) if (form.fields[f] === undefined) form.fields[f] = S.fields[f][0] || "";
  const run = (e) => { e.preventDefault(); job(async (current) => {
    const r = await api("try", { ...work(), message: form.message, fields: Object.fromEntries(names.map((f) => [f, form.fields[f]])) });
    if (current()) tried = r; }); };
  return h("div", { class: "cols" },
    h("form", { class: "card", onsubmit: run },
      h("h2", {}, "One ticket through the map"),
      S.data.kind === "sample" && h("div", { class: "row", style: "margin-bottom:12px" }, base.examples.map((x) => h("button", { type: "button", onclick: () => { form = structuredClone(x); tried = null; draw(); } }, x.label))),
      h("label", {}, "What the customer wrote", h("textarea", { rows: 9, maxlength: 4000, value: form.message, oninput: (e) => { form.message = e.target.value; } })),
      h("div", { class: "fields", style: "margin:12px 0" }, names.map((f) => h("label", {}, label(f), S.fields[f].length
        ? h("select", { onchange: (e) => { form.fields[f] = e.target.value; } }, S.fields[f].map((v) => h("option", { value: v, selected: v === form.fields[f] }, v || "(empty)")))
        : h("input", { value: form.fields[f], maxlength: 200, oninput: (e) => { form.fields[f] = e.target.value; } })))),
      h("button", { class: "main" }, "Run this ticket")),
    h("section", { class: "card" }, h("h2", {}, "What happens to it"), tried ? outcome() : h("p", { class: "small" }, "Press Run this ticket. Nothing is sent to anyone: you see the step it takes, who would send, and the reply.")));
}

function outcome() {
  const t = tried;
  return [
    h("p", {}, h("span", { class: "tag " + t.mode }, MODE[t.mode]), h("br"), t.reason),
    t.step && h("p", {}, h("strong", {}, t.step.answer), h("br"), h("span", { class: "small" }, `Because ${t.step.exception ? "of the exception: " : ""}${t.step.when}.`)),
    t.draft && [h("h3", {}, "The reply"), h("blockquote", {}, t.draft.text), h("p", { class: "small" }, h("strong", {}, t.draft.source + ". "), t.draft.check)],
    h("h3", {}, "What is left after masking"), h("blockquote", {}, t.masked),
    h("p", { class: "small" }, t.found.length ? `Masked: ${t.found.join(", ")}.` : "Nothing was found to mask.", " ", t.model.allowed ? "" : t.model.why),
    t.model.sent && h("details", {}, h("summary", {}, t.draft?.by === "model" || /model (wrote|did not)/.test(t.draft?.check || "") ? "What the model was sent" : "What a model would be sent"), h("blockquote", {}, t.model.sent)),
  ];
}

/* ---------- Process sheet ---------- */

let sheetText = null;
function sheetView() {
  const box = h("section", { class: "card sheet" }, h("p", {}, "Writing the sheet…"));
  const load = () => api("sheet", work()).then((r) => { sheetText = r.markdown; box.replaceChildren(...rendered(sheetText)); }, (e) => { box.replaceChildren(h("p", {}, e.message)); });
  load();
  const copied = h("span", { class: "small", role: "status" });
  return [h("section", { class: "card" }, h("h2", {}, "The document that goes with the automation"),
    h("p", {}, "Written from the map and the replay as they stand now: goal, steps, exceptions, who sends and why."),
    h("label", {}, "Goal", h("textarea", { rows: 2, maxlength: 600, value: S.map.goal, onchange: (e) => { S.map.goal = e.target.value; keep(); load(); } })),
    h("div", { class: "row", style: "margin-top:12px" },
      h("button", { class: "main", type: "button", onclick: () => sheetText && download("process-sheet.md", sheetText, "text/markdown") }, "Download the sheet"),
      h("button", { type: "button", onclick: async () => {
        try { await navigator.clipboard.writeText(sheetText || ""); copied.textContent = "Copied."; } catch { copied.textContent = "This browser does not allow copying. Download it instead."; } } }, "Copy as Markdown"), copied)), box];
}

function download(name, text, type) {
  const a = h("a", { href: URL.createObjectURL(new Blob([text], { type })), download: name });
  a.click();
  setTimeout(() => URL.revokeObjectURL(a.href), 5000);
}

function rendered(md) {
  const inline = (t) => t.split("**").map((x, i) => (i % 2 ? h("strong", {}, x) : x));
  const out = [];
  let rows = null, list = null;
  for (const line of md.split("\n")) {
    if (!line.startsWith("|")) rows = null;
    if (!/^(- |\d+\. )/.test(line)) list = null;
    if (line.startsWith("# ")) out.push(h("h2", { style: "font-size:24px" }, line.slice(2)));
    else if (line.startsWith("## ")) out.push(h("h3", { style: "margin-top:18px" }, line.slice(3)));
    else if (/^\|-/.test(line)) continue;
    else if (line.startsWith("|")) {
      if (!rows) { rows = h("tbody"); out.push(h("div", { class: "box" }, h("table", {}, rows))); }
      rows.append(h("tr", {}, line.slice(1, -1).split("|").map((c) => h(rows.children.length ? "td" : "th", {}, inline(c.trim())))));
    } else if (/^(- |\d+\. )/.test(line)) {
      if (!list) { list = h(line.startsWith("- ") ? "ul" : "ol"); out.push(list); }
      list.append(h("li", {}, inline(line.replace(/^(- |\d+\. )/, ""))));
    } else if (line) out.push(h("p", {}, inline(line)));
  }
  return out;
}

/* ---------- Own tickets ---------- */

function ownView() {
  const o = open;
  const load = (arrival) => job(async (current) => {
    const r = await api("open", { csv: o.csv, arrival });
    if (!current()) return;
    o.info = r;
  });
  const use = () => job(async (current) => {
    const old = S;
    S = { data: { kind: "own", csv: o.csv, arrival: o.info.arrival }, map: o.info.map, answers: o.info.answers, settings: o.info.settings,
      fields: o.info.fields, after: o.info.after_reply, count: o.info.tickets, searched: false };
    try { const r = await api("replay", work()); if (!current()) return; result = r; } catch (e) { S = old; throw e; }
    missed = before = live = tried = form = open = editing = null;
    keep();
    location.hash = "replay";
  });
  const columns = o.info && [...o.info.arrival.map((c) => [c, true]), ...o.info.after_reply.map((c) => [c, false])].sort((a, b) => a[0].localeCompare(b[0]));
  return h("section", { class: "card found" },
    h("h2", {}, "Use my own tickets"),
    h("p", {}, "Paste a CSV export of closed tickets, one row per ticket. It needs the columns ", h("strong", {}, "message"), " and ", h("strong", {}, "agent_did"),
      " (the answer the agent gave, in the same few words each time). Useful too: ", h("strong", {}, "opened"), ", ", h("strong", {}, "type"), ", ", h("strong", {}, "minutes"), ", ", h("strong", {}, "bot_answer"), " and any other field. At most 5,000 rows."),
    h("p", { class: "small" }, "The file stays in this browser tab. It goes to the server for each calculation and is not stored there. This is a public demo: do not paste real customer data."),
    h("label", {}, "Closed tickets as CSV", h("textarea", { rows: 7, value: o.csv, spellcheck: "false", oninput: (e) => { o.csv = e.target.value; o.info = null; } })),
    h("div", { class: "row", style: "margin:12px 0" },
      h("button", { class: o.info ? "" : "main", type: "button", onclick: () => load() }, "Read the columns"),
      h("button", { type: "button", onclick: () => job(async (current) => { const r = await api("bot-example"); if (current()) { o.csv = r.csv; o.info = null; } }) }, "Fill with a bot example"),
      h("label", { class: "filebtn" }, "Choose a file", h("input", { type: "file", accept: ".csv,.txt,text/csv", style: "width:1px;height:1px;opacity:0;position:absolute", onchange: async (e) => {
        const f = e.target.files[0]; if (!f) return;
        if (f.size > 2500000) { say("That file is larger than 2.5 MB. Take fewer tickets."); return; }
        o.csv = await f.text(); o.info = null; draw(); } })),
      h("button", { type: "button", onclick: () => job(async () => download("sample-tickets.csv", (await api("sample-tickets")).csv, "text/csv")) }, "Download the sample tickets"),
      h("button", { type: "button", onclick: () => { open = null; say(""); draw(); } }, "Cancel")),
    o.info && [h("h3", {}, `${num(o.info.tickets)} tickets read. Which fields are known when a ticket arrives?`),
      h("p", { class: "small" }, "An automation can only use what is there before the reply. A closing tag would predict everything and help with nothing."),
      columns.length ? h("div", { class: "fields" }, columns.map(([c, on]) => h("label", { class: "check" }, h("input", { type: "checkbox", checked: on,
        onchange: (e) => load(e.target.checked ? [...o.info.arrival, c] : o.info.arrival.filter((x) => x !== c)) }), label(c)))) : h("p", {}, "No further fields. The search will use the words of the messages."),
      o.info.skipped > 0 && h("p", { class: "small" }, `${num(o.info.skipped)} rows without an agent's answer are left out.`),
      h("div", { class: "row", style: "margin-top:12px" }, h("button", { class: "main", type: "button", onclick: use }, "Replay these tickets"))]);
}

/* ---------- Frame ---------- */

const tab = () => (TABS.some(([k]) => k === location.hash.slice(1)) ? location.hash.slice(1) : "replay");

function draw() {
  if (!S) return;
  const now = tab();
  const focus = document.activeElement?.closest?.("#view") ? document.activeElement.textContent : null;
  $("source").textContent = S.data.kind === "own" ? `Your file: ${num(S.count)} closed tickets`
    : `Invented data: ${num(S.count + (S.data.with_live ? base.live_tickets : 0))} closed tickets of a research software support team`;
  $("tabs").replaceChildren(...TABS.map(([k, t]) => h("a", { href: "#" + k, "aria-current": !open && k === now ? "page" : null, onclick: () => { if (open) { open = null; draw(); } } },
    k === "live" && S.data.kind === "own" ? "After the release" : t)));
  const view = open ? ownView() : !result ? h("button", { class: "main", type: "button", onclick: start }, "Try again")
    : now === "live" ? liveView() : now === "try" ? tryView() : now === "sheet" ? sheetView() : [verdict(), found(), steps(), limits()];
  $("view").replaceChildren(...[view].flat().filter(Boolean));
  if (focus) [...$("view").querySelectorAll("button")].find((b) => b.textContent === focus)?.focus({ preventScroll: true });
}

const start = () => job(async (current) => {
  base = base || await api("sample");
  if (!S) { try { S = JSON.parse(sessionStorage.getItem(KEY)); } catch { S = null; } }
  if (!S?.map?.steps || !S.fields) S = fresh();
  try {
    const r = await api("replay", work());
    const m = S.searched ? await api("missed", work()) : null;
    if (current()) { result = r; missed = m; }
  } catch (e) {
    if (!current()) return;
    if (S.data.kind === "own" || S.searched) { S = fresh(); result = await api("replay", work()); keep(); }
    throw e;
  }
});

$("reset").addEventListener("click", () => {
  // Reset wins over whatever is running: the turn counter makes late answers harmless.
  busy = false; sessionStorage.removeItem(KEY);
  S = null; result = missed = before = live = tried = form = open = editing = null;
  history.replaceState(null, "", location.pathname);
  start();
});
$("own").addEventListener("click", () => { open = open || { csv: "", info: null }; say(""); draw(); window.scrollTo(0, 0); });
window.addEventListener("hashchange", () => { if (busy) return; open = null; say(""); draw(); window.scrollTo(0, 0); });
start();
