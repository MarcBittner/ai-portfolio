"use strict";
const $ = (id) => document.getElementById(id);
const h = (tag, props, ...kids) => {
  const el = Object.assign(document.createElement(tag), props || {});
  el.append(...kids.flat().filter((k) => k !== null && k !== undefined && k !== false));
  return el;
};
let start, draws = [], made = 0;

async function call(url, body) {
  const res = await fetch(url, body ? {
    method: "POST", headers: { "content-type": "application/json" }, body: JSON.stringify(body),
  } : undefined);
  const data = await res.json();
  if (!res.ok) throw new Error(data.detail || "That did not work.");
  return data;
}

function say(err) {
  $("why-not").textContent = err.message === "Failed to fetch"
    ? "The server cannot be reached. Try again." : err.message;
}

const nice = (iso) => new Date(iso + "T00:00:00Z").toLocaleDateString("en-GB",
  { day: "numeric", month: "long", year: "numeric", timeZone: "UTC" });
const nameOf = (key) => start.wordings.find((w) => w.key === key).name;

function showAgreed() {
  const a = start.agreed;
  $("agreed").replaceChildren(
    h("b", {}, `Limits set ${nice(a.date)}, before any check. To pass:`),
    ` the AI finds at least ${a.found} of every 100 mails that matter (allowing for chance, `
    + `no fewer than ${a.found_low}); at most ${a.wrong} of every 100 it picks do not matter; `
    + "no legal advice among the mails read goes unmarked. Agreed for this case; no law sets them.");
}

function showInstruction() {
  const w = start.wordings.find((x) => x.key === $("wording").value);
  $("instruction").replaceChildren(...w.parts.map((part, i) => (i ? h("mark", {}, part) : part)));
  const added = w.parts.length > 1 ? "The highlighted words were added to the first version. " : "";
  $("recorded").textContent = `Version ${w.version}. ${added}`
    + `The AI's marks were recorded on ${nice(start.recorded.recorded_on)} with `
    + `${start.recorded.model}. The draw, the sums, the answer and the statement are made now.`;
  showHard();
}

function canDraw() {
  const full = made >= start.max_draws;
  $("go").disabled = full;
  $("why-not").textContent = full
    ? `This demo keeps at most ${start.max_draws} draws for one visitor, and a reset does not `
      + "remove them from the statement." : "";
}

const mailList = (title, rows, draw) => (rows.length ? [
  h("h3", {}, `${title} (${rows.length})`),
  h("div", { className: "mails" }, rows.slice(0, 8).map((r) => h("button",
    { onclick: () => openMail(draw.no, r.no) }, `Mail ${r.no}: ${r.subject}`))),
  rows.length > 8 ? h("details", {}, h("summary", {}, `${rows.length - 8} more`),
    h("div", { className: "mails" }, rows.slice(8).map((r) => h("button",
      { onclick: () => openMail(draw.no, r.no) }, `Mail ${r.no}: ${r.subject}`)))) : null,
] : []).filter(Boolean);

function show() {
  const d = draws[draws.length - 1];
  $("result").hidden = !d;
  if (!d) return;
  $("which").textContent = `Draw ${d.no}: ${d.size} mails, instruction "${nameOf(d.wording)}", `
    + `seed ${d.seed}.`;
  $("answer").textContent = d.answer;
  $("answer").className = d.stopped ? "stop" : "";
  $("lines").replaceChildren(...d.lines.map((l) => h("li", {}, l)));
  $("advice-line").textContent = d.advice_line;
  const before = draws.slice(0, -1).reverse().find((x) => x.wording !== d.wording);
  $("compare").hidden = !before;
  if (before) {
    $("compare").textContent = `Before ("${nameOf(before.wording)}"): about ${before.found} of 100 `
      + `found, ${before.wrong_pc} of 100 marked ones wrong. Now: about ${d.found} of 100, `
      + `${d.wrong_pc} wrong.`;
  }
  $("reasons").replaceChildren(...d.reasons.map((r) => h("p", {},
    h("b", {}, `Why it stops: ${r.why}. `), `Next: ${r.next}`)));
  $("found-wrong").replaceChildren(
    ...mailList("Legal advice the AI did not mark", d.advice, d),
    ...mailList("Matter, but the AI rejected them", d.missed, d),
    ...mailList("Marked by the AI, but do not matter", d.wrong, d));
  $("history").replaceChildren(
    h("tr", {}, ["Draw", "Instruction", "Found of 100", "Wrong of 100", "Result"]
      .map((t) => h("th", {}, t))),
    ...draws.map((x) => h("tr", {}, [x.no, nameOf(x.wording), x.found, x.wrong_pc,
      x.stopped ? "Stop" : "Good enough"].map((t) => h("td", {}, String(t))))));
  $("csv").href = `/api/sample.csv?draw=${d.no}`;
}

async function draw() {
  $("go").disabled = true;
  try {
    draws.push(await call("/api/draw", { wording: $("wording").value }));
    made += 1;
    canDraw();
    show();
    if (!$("statement").hidden) await write();
    $("result").scrollIntoView();
  } catch (err) {
    $("go").disabled = false;
    say(err);
  }
}

async function write() {
  try {
    const { blocks } = await call(`/api/statement?place=${$("place").value}`);
    $("paper").replaceChildren(...blocks.map((b) => {
      if (b.kind === "table") {
        return h("div", { className: "table" }, h("table", {},
          h("tr", {}, b.head.map((t) => h("th", {}, t))),
          b.rows.map((r) => h("tr", {}, r.map((t) => h("td", {}, t))))));
      }
      return h(b.kind === "title" ? "h2" : b.kind === "heading" ? "h3" : "p",
        { className: b.role === "stop" ? "stop" : "" }, b.text);
    }));
    $("docx").href = `/api/statement.docx?place=${$("place").value}`;
    $("statement").hidden = false;
  } catch (err) { say(err); }
}

function marked(text, words) {
  const at = words ? text.indexOf(words) : -1;
  return at < 0 ? [text] : [text.slice(0, at), h("mark", {}, words), text.slice(at + words.length)];
}

function mailView(m) {
  const yes = (v) => (v ? "yes" : "no");
  const side = (who, x) => h("div", {}, h("b", {}, who),
    x ? [h("p", {}, `Matters to the case: ${yes(x.relevant)}. Legal advice: ${yes(x.advice)}.`),
      h("p", {}, x.why)] : h("p", {}, "No usable answer."));
  return [
    h("h3", {}, `Mail ${m.mail.no}: `, marked(m.mail.subject, m.ai && m.ai.words)),
    h("p", { className: "note" },
      `${nice(m.mail.date)}, from ${m.mail.from} to ${m.mail.to}`),
    h("p", { className: "mailtext" }, marked(m.mail.body, m.ai && m.ai.words)),
    h("div", { className: "two" }, side("The AI said", m.ai), side("The lawyer said", m.lawyer)),
  ];
}

async function openMail(drawNo, mailNo) {
  try {
    $("mail-body").replaceChildren(...mailView(await call(`/api/draw/${drawNo}/mail/${mailNo}`)));
    $("mail").showModal();
  } catch (err) { say(err); }
}

async function showHard() {
  if (!$("hard").open) return;
  const key = $("wording").value;
  const rows = await call(`/api/hard?wording=${key}`);
  const right = rows.filter((r) => r.right).length;
  $("hard-list").replaceChildren(
    h("p", {}, `With "${nameOf(key)}" the AI judged ${right} of ${rows.length} rightly, `
      + "both marks. The misses come first."),
    h("div", { className: "mails" }, rows.sort((a, b) => a.right - b.right).map((r) => h("button",
      { onclick: () => { $("mail-body").replaceChildren(...mailView(r)); $("mail").showModal(); } },
      `${r.right ? "Right" : "Wrong"}: ${r.kind}. Mail ${r.no}: ${r.mail.subject}`))));
}

function showSpecialist() {
  const f = start.facts;
  const d = draws[draws.length - 1];
  const counts = d ? `This draw (part size, read, matter): marked ${d.counts.marked.join(", ")}; `
    + `rejected ${d.counts.rejected.join(", ")}; no usable answer ${d.counts.error.join(", ")}.`
    : "Counts of a draw show here after the first draw.";
  $("special").replaceChildren(
    h("p", {}, "Share of the mails that matter which the AI found (recall): F / (F + M), where "
      + "F = marked part size × share that matters in its sample, and M the same for the rejected "
      + "part, plus mails with no usable answer."),
    h("p", {}, "Share of marked mails that matter (precision): matter in the marked sample / read "
      + "there. Share of rejected mails that matter (elusion): matter in the rejected sample / read "
      + "there. The written instruction is what a review product calls prompt criteria. Legal "
      + "advice that may be kept back falls under privilege."),
    h("p", {}, "Ranges: exact hypergeometric, 95 percent. The share found combines two parts, each "
      + "at 97.5 percent."),
    h("p", {}, counts),
    h("p", {}, `Tested against the known truth, ${f.draws} draws each: `
      + start.wordings.map((w) => `"${w.name}": truly ${f.per[w.key].true_found} of 100 found, `
        + `range held it in ${f.per[w.key].held} draws`).join("; ") + "."),
    h("p", {}, `Judging the second wording on the first wording's old draw gave ${f.old} of 100 `
      + `found on average, on new draws ${f.new} (${f.draws} times each). `
      + (Math.abs(f.old - f.new) < 2
        ? "With these three prepared wordings there is no real difference: they were written "
          + "before any draw. A wording written after reading the misses could differ."
        : "The old draw does not give the same answer.")));
}

const TOUR = [
  ["Press \"Draw 250 mails and check\". The answer comes with three figures and their ranges.", "go"],
  ["Under \"Matter, but the AI rejected them\", open a mail. Compare the AI's reason with the "
    + "lawyer's.", "found-wrong"],
  ["Change \"Instruction to the AI\" to the second wording and draw again. Read \"Before\" and "
    + "\"Now\".", "wording"],
  ["Press \"Write the statement\". A stopped draw stays on it.", "write"],
];
let step = 0;
function tour() {
  $("tour").hidden = step >= TOUR.length;
  if (step >= TOUR.length) return;
  $("tour-text").textContent = `${step + 1} of ${TOUR.length}. ${TOUR[step][0]}`;
  $("tour-next").textContent = step === TOUR.length - 1 ? "Close" : "Next";
  const target = $(TOUR[step][1]);
  if (target.offsetParent) target.scrollIntoView({ block: "center" });
}

async function load() {
  start = await call("/api/start");
  $("wording").replaceChildren(...start.wordings.map((w) =>
    h("option", { value: w.key }, `${w.version}. ${w.name}`)));
  $("place").replaceChildren(...start.places.map((p) => h("option", { value: p.key }, p.name)));
  draws = start.draws;
  made = start.made;
  showAgreed();
  showInstruction();
  canDraw();
  show();
  showSpecialist();
  $("statement").hidden = true;
}

$("go").onclick = async () => { await draw(); showSpecialist(); };
$("wording").onchange = showInstruction;
$("place").onchange = () => { if (!$("statement").hidden) write(); };
$("write").onclick = async () => { await write(); $("statement").scrollIntoView(); };
$("hard").ontoggle = showHard;
$("close").onclick = () => $("mail").close();
$("reset").onclick = async () => {
  try {
    await call("/api/reset", {});
    $("hard").open = $("specialist").open = false;
    step = TOUR.length;
    tour();
    await load();
    window.scrollTo(0, 0);
  } catch (err) { say(err); }
};
$("tour-start").onclick = () => { step = 0; tour(); };
$("tour-next").onclick = () => { step += 1; tour(); };
load().catch(say);
