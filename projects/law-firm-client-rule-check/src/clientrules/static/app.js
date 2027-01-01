"use strict";
const $ = (id) => document.getElementById(id);
let view = null;

function el(tag, attrs = {}, ...kids) {
  const node = document.createElement(tag);
  for (const [k, v] of Object.entries(attrs)) {
    if (k === "text") node.textContent = v;
    else if (k.startsWith("on")) node.addEventListener(k.slice(2), v);
    else if (v !== false && v !== null && v !== undefined) node.setAttribute(k, v === true ? "" : v);
  }
  node.append(...kids.filter((k) => k !== null && k !== undefined && k !== false));
  return node;
}

const fill = (id, ...kids) => $(id).replaceChildren(...kids.filter(Boolean));

const STATUS = { met: "Met", not_met: "Not met", old_proof: "Proof too old", cannot_tell: "Read this one yourself" };
const niceDate = (iso) => new Date(iso + "T12:00:00Z").toLocaleDateString("en-GB",
  { day: "numeric", month: "long", year: "numeric", timeZone: "UTC" });

async function call(path, body) {
  $("error").hidden = true;
  try {
    const res = await fetch(path, body === undefined ? {} : {
      method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify(body) });
    const data = await res.json();
    if (!res.ok) throw new Error(typeof data.detail === "string" ? data.detail : "That did not work.");
    return data;
  } catch (e) {
    $("error").textContent = e.message === "Failed to fetch" ? "The page could not reach the server. Try again." : e.message;
    $("error").hidden = false;
    $("error").scrollIntoView({ block: "center" });
    return null;
  }
}

const ticked = () => [...document.querySelectorAll("#suppliers input:checked")].map((i) => i.value);
const changedTicks = () => view && view.result && ticked().join() !== view.ticked.join();

function suppliers() {
  fill("suppliers", ...view.suppliers.map((s) => el("label", {},
    el("input", { type: "checkbox", value: s.id, checked: view.ticked.includes(s.id), disabled: s.locked,
      onchange: () => { $("pending").hidden = !changedTicks(); } }),
    el("div", {}, el("b", { text: s.name }), el("span", { text: "Holds " + s.holds + "." }),
      el("span", { text: s.locked ? s.without : "Without this supplier: " + s.without })))));
  $("pending").hidden = true;
}

function headline(s) {
  const open = s.not_met + s.old_proof + s.cannot_tell;
  if (!open) return `Accept as written: all ${s.met} rules are met`;
  const parts = [`${s.met} rules are met`];
  if (s.not_met) parts.push(`${s.not_met} ${s.not_met === 1 ? "is" : "are"} not`);
  if (s.old_proof) parts.push(`${s.old_proof} ${s.old_proof === 1 ? "has" : "have"} proof that is too old`);
  if (s.cannot_tell) parts.push(`${s.cannot_tell} ${s.cannot_tell === 1 ? "needs" : "need"} your own reading`);
  return "Not as written: " + parts.slice(0, -1).join(", ") + " and " + parts[parts.length - 1];
}

function ruleCard(r) {
  const sums = r.chain.length ? el("div", {},
    el("p", { class: "label", text: "Hours until the client hears, supplier by supplier" }),
    el("ul", { class: "sums" }, ...r.chain.map((c) => el("li", { class: c.ok ? "" : "late" },
      el("span", { text: c.name }),
      el("span", { text: c.total === null ? "no hours in the contract: too late"
        : `${c.contract} h supplier + ${c.firm} h firm = ${c.total} h, limit ${c.limit} h: ${c.ok ? "in time" : "too late"}` }))))) : null;
  return el("article", { class: "rule " + r.status, id: "rule-" + r.number.replace(/\W/g, "-") },
    el("span", { class: "tag " + r.status, text: STATUS[r.status] }),
    r.supplier_only ? el("span", { class: "tag sup", text: "Only a supplier's contract says no" }) : null,
    el("h3", { text: `${r.number}  ${r.title}` }),
    el("p", {}, el("b", { text: r.reason })),
    el("p", { class: "label", text: "The client's words" }),
    ...r.quotes.map((q) => el("blockquote", { text: `${q.number}  ${q.text}` })),
    ...r.reading.map((t) => el("p", { class: "small", text: "How it was read: " + t })),
    sums,
    el("p", { class: "label", text: "What the firm does" }), el("p", { text: r.control }),
    r.proof.length ? el("p", { class: "label", text: "Proof and its date" }) : null,
    r.proof.length ? el("p", { class: "small", text: r.proof.map((p) => `${p.label}: ${p.date}`).join("; ") }) : null,
    r.wording ? el("div", { class: "proposal" }, el("p", { class: "label", text: "Wording we could offer (a proposal)" }),
      el("p", { text: r.wording })) : null);
}

function verdict() {
  const s = view.result.summary;
  $("verdict").className = "card verdict" + (s.not_met + s.old_proof + s.cannot_tell ? "" : " allmet");
  fill("verdict", 
    el("h2", { text: headline(s) }),
    view.change ? el("p", {}, el("b", { text: view.change })) : null,
    ...view.moved.map((m) => el("p", { class: "small", text: m })),
    el("p", { class: "small", text: view.start_with }));
  const open = view.result.rules.filter((r) => r.status !== "met");
  const met = view.result.rules.filter((r) => r.status === "met");
  fill("open", ...open.map(ruleCard));
  fill("folded", 
    el("details", { class: "card" }, el("summary", { text: `The ${met.length} rules that are met` }), ...met.map(ruleCard)),
    el("details", { class: "card" }, el("summary", { text: `${view.result.set_aside.length} points listed and not counted` }),
      ...view.result.set_aside.map((a) => el("div", {}, el("blockquote", { text: `${a.number}  ${a.quote}` }),
        el("p", { class: "small", text: a.reason })))));
}

function decisionForm(r) {
  const done = view.approvals[r.number];
  const blocked = r.status === "not_met" || r.status === "old_proof";
  const pick = done ? done.choice : r.proposed;
  const by = el("input", { type: "date", name: "by", min: view.today_iso, value: (done && done.by) || r.by || "" });
  const byLabel = el("label", {}, "Can accept by", by);
  const select = el("select", { name: "choice", onchange: (e) => { byLabel.hidden = e.target.value !== "later"; } },
    el("option", { value: "accept", disabled: blocked, selected: pick === "accept",
      text: blocked ? "Accept (not possible: " + STATUS[r.status].toLowerCase() + ")" : "Accept" }),
    el("option", { value: "wording", disabled: !r.wording, selected: pick === "wording",
      text: r.wording ? "Accept with this wording" : "Accept with wording (none to offer)" }),
    el("option", { value: "later", selected: pick === "later", text: "Cannot accept yet" }));
  byLabel.hidden = pick !== "later";
  return el("form", {
    onsubmit: async (e) => {
      e.preventDefault();
      const f = new FormData(e.target);
      const next = await call("/api/approve", { number: r.number, choice: f.get("choice"), name: f.get("name"),
        reason: f.get("reason"), by: f.get("by") || null });
      if (next) { view = next; reply(); }
    } },
    el("label", {}, "Answer", select), byLabel,
    el("label", {}, "Your name", el("input", { name: "name", maxlength: 60, required: true, value: done ? done.name : lastName() })),
    el("label", { class: "grow" }, "Reason", el("input", { name: "reason", maxlength: 300, required: true, value: done ? done.reason : "" })),
    el("button", { type: "submit", text: done ? "Change" : "Approve" }));
}

const lastName = () => Object.values(view.approvals).map((a) => a.name).pop() || "";

function reply() {
  const left = view.open_lines.length;
  const download = (href, text) => left
    ? el("button", { type: "button", disabled: true, text })
    : el("a", { href, download: true, text });
  fill("reply", 
    el("h2", { text: "The answer to the client, ready for a person to approve" }),
    el("p", { class: "small", text: "Nothing is sent. Decide each open line with your name and a reason." }),
    view.notice ? el("p", { class: "warn", text: view.notice }) : null,
    el("ul", { class: "answers" }, ...view.result.rules.filter((r) => r.status !== "met").map((r) => el("li", {},
      el("b", { text: `${r.number} ${r.title}: ` }), r.line,
      view.approvals[r.number] ? el("span", { class: "small", text: ` (approved by ${view.approvals[r.number].name})` }) : null,
      r.wording ? el("p", { class: "small", text: "Proposed wording: " + r.wording }) : null,
      decisionForm(r)))),
    el("details", {}, el("summary", { text: `${view.result.summary.met} lines: Accept` }),
      el("ul", {}, ...view.result.rules.filter((r) => r.status === "met").map((r) => el("li", { text: `${r.number} ${r.title}: Accept` })))),
    el("p", { class: "actions" }, download("/api/answer.docx", "Download the answer (Word)"),
      download("/api/duties.csv", "Download the list of duties (CSV)")),
    el("p", { class: "small", text: left ? `Both downloads open when the last open line is decided. Still open: ${view.open_lines.join(", ")}.`
      : "The duties list says what, who and by when for every accepted rule." }));
}

function ranking() {
  const head = ["Supplier", "Level", "Why", "Next review due"];
  fill("ranking", 
    el("h2", { text: "Suppliers on this client, by risk" }),
    el("p", {}, el("b", { text: view.start_with })),
    el("div", { class: "scroll" }, el("table", {},
      el("thead", {}, el("tr", {}, ...head.map((h) => el("th", { text: h })))),
      el("tbody", {}, ...view.suppliers_table.map((s) => el("tr", {},
        el("td", {}, el("b", { text: s.name })), el("td", { text: s.level }),
        el("td", { text: `Holds ${s.holds}. ${s.depends} of this client's rules depend on them. `
          + (s.open.length ? "Open because of them: " + s.open.join("; ") + "." : "Nothing is open because of them.") }),
        el("td", { text: s.review })))))),
    el("p", { class: "small", text: "This firm's own made-up policy: every supplier is reviewed at least once a year, and every six months at the level Highest (something is open because of them). High means they store documents." }));
}

function trust() {
  const c = view.counts;
  const row = (label, k) => el("tr", {}, el("td", { text: label }), ...["tuned", "apart", "all"].map((p) => el("td", { text: String(c[p][k]) })));
  const misses = [...c.tuned.misses, ...c.apart.misses];
  const passed = c.apart.misses.filter((m) => m.reader_said === "cannot_tell").length;
  fill("trust", 
    el("h2", { text: "How far to trust the reading" }),
    el("p", {}, el("b", { text: `On ${c.apart.pairs} test rules the reader was not built against, it was right on ${c.apart.right}, passed ${passed} to a person that it could have judged, and got ${c.apart.misses.length - passed} wrong, ${c.apart.called_met_but_not} of them by calling it met.` }),
      " Check every line before you approve."),
    el("div", { class: "scroll" }, el("table", {},
      el("thead", {}, el("tr", {}, ...["Rule and firm pairs", "Built against", "Kept apart", "All"].map((h) => el("th", { text: h })))),
      el("tbody", {}, row("Pairs", "pairs"), row("Judged rightly", "right"), row("Called met and are not", "called_met_but_not"),
        row("Sent to a person", "to_person"), row("Judged not met", "not_met"),
        row("Of those, only a supplier's contract says no", "only_from_supplier")))),
    el("details", {}, el("summary", { text: `The ${misses.length} it did not judge rightly` }),
      el("ul", {}, ...misses.map((m) => el("li", {}, el("b", { text: m.title + ". " }),
        `Right answer: ${STATUS[m.right_answer].toLowerCase()}. Reader: ${(STATUS[m.reader_said] || "not counted").toLowerCase()}.`,
        ...m.words.map((w) => el("div", { class: "small", text: w })))))));
}

function render() {
  suppliers();
  $("today").textContent = view.today;
  $("check").textContent = view.result ? "Check again" : "Check the rules";
  $("results").hidden = !view.result;
  if (view.result) { verdict(); reply(); ranking(); }
  trust();
}

async function run() {
  const button = [$("check"), $("again")];
  button.forEach((b) => { b.disabled = true; });
  const next = await call("/api/check", { ticked: ticked() });
  button.forEach((b) => { b.disabled = false; });
  if (next) { view = next; render(); $("verdict").scrollIntoView({ behavior: "smooth", block: "start" }); }
}

const STEPS = [
  ["1 of 4. Press Check the rules. The client's Word file is read and held against the firm and its suppliers.", "check"],
  ["2 of 4. Read the first open rule. The hours add up along the chain: a supplier's contract plus the firm's 12.", "open"],
  ["3 of 4. Take the tick off Hearing transcription and press Check again. Watch the Before and Now line.", "team"],
  ["4 of 4. Decide each open line in the answer with your name and a reason, then download it.", "reply"],
];
let step = -1;

function tour(to) {
  document.querySelectorAll(".spot").forEach((n) => n.classList.remove("spot"));
  step = to;
  $("tour").hidden = to < 0;
  document.body.classList.toggle("touring", to >= 0);
  if (to < 0) return;
  const [text, target] = STEPS[to];
  const node = $(target);
  const hidden = !node.offsetParent;
  $("tourText").textContent = text + (hidden ? " (This part appears after the first check.)" : "");
  $("tourNext").textContent = to === STEPS.length - 1 ? "Close tour" : "Next";
  $("tourClose").hidden = to === STEPS.length - 1;
  if (!hidden) { node.classList.add("spot"); node.scrollIntoView({ behavior: "smooth", block: to === 0 ? "center" : "start" }); }
}

$("check").addEventListener("click", run);
$("again").addEventListener("click", run);
$("reset").addEventListener("click", async () => {
  const next = await call("/api/reset", {});
  if (next) { view = next; render(); tour(-1); window.scrollTo(0, 0); }
});
$("tourStart").addEventListener("click", () => tour(0));
$("tourClose").addEventListener("click", () => tour(-1));
$("tourNext").addEventListener("click", () => tour(step + 1 < STEPS.length ? step + 1 : -1));

call("/api/state").then((data) => { if (data) { view = data; render(); } });
