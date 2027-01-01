const NAMES = { 1: "Word search", 2: "Word and meaning search", 3: "Search and a bill query" };
const DOCS = { RA: "Reseller agreement", AM1: "Amendment 1", AM2: "Amendment 2", AM3: "Amendment 3", OF: "Order form", SP: "Support plan", BK: "Backup contract", PS: "Price sheet", DA: "Data annex", TL: "Letter ending report hosting" };
const MONTHS = ["January", "February", "March", "April", "May", "June", "July", "August", "September", "October", "November", "December"];
const $ = (id) => document.getElementById(id);
let start, last, step = -1, asked = 0;

function el(tag, text, cls) {
  const node = document.createElement(tag);
  if (text !== undefined) node.textContent = text;
  if (cls) node.className = cls;
  return node;
}
const usd = (v) => "$" + v.toLocaleString("en-US", { minimumFractionDigits: 2, maximumFractionDigits: 2 });
const day = (iso) => { const [y, m, d] = iso.split("-").map(Number); return `${d} ${MONTHS[m - 1]} ${y}`; };
const place = (id) => {
  const [doc, n] = id.split("-");
  return doc === "INV" ? `invoice for ${MONTHS[Number(n) - 1]} 2026` : `${DOCS[doc] || doc}, part ${n}`;
};
// A reply may cite passages by their short key; a reader gets the paper's name.
const readable = (text) => text.replace(/\[?\b(INV|RA|AM\d|OF|SP|BK|PS|DA|TL)-(\d+)\b\]?/g, (m) => place(m.replace(/[[\]]/g, ""))).replace(/\bROWS\b/g, "the bill rows");
const title = (p) => (p.doc === "INV" ? `${p.title}` : `${p.title}, dated ${day(p.dated)}`);

function table(head, rows) {
  const box = el("div", undefined, "scroll"), t = el("table"), first = el("tr");
  head.forEach((h) => first.append(el("th", h)));
  t.append(first);
  rows.forEach((row) => {
    const tr = el("tr");
    row.forEach((v) => tr.append(el("td", v === null ? "(empty)" : typeof v === "number" && !Number.isInteger(v) ? v.toFixed(2) : String(v))));
    t.append(tr);
  });
  box.append(t);
  return box;
}

// Empty and unchanging columns go, long texts go last: the amounts must be in sight.
function shown({ columns, rows }) {
  const values = (i) => rows.map((r) => r[i]);
  const keep = columns.map((_, i) => i).filter((i) => !values(i).every((v) => v === null) && (rows.length < 2 || new Set(values(i)).size > 1));
  const long = (i) => values(i).some((v) => typeof v === "string" && v.length > 20);
  keep.sort((x, y) => long(x) - long(y));
  return table(keep.map((i) => columns[i].replaceAll("_", " ")), rows.map((r) => keep.map((i) => r[i])));
}

function rows(a) {
  const part = el("div");
  if (a.way !== 3) return part;
  if (!a.sql) {
    part.append(el("p", "No bill query: this question needs nothing from the bill.", "small"));
    return part;
  }
  part.append(el("p", "Bill rows it was given:", "small"));
  if (a.result.refused) part.append(el("p", `The query was refused: ${a.result.refused}.`, "problem"));
  else if (!a.result.rows.length) part.append(el("p", "The query found no rows.", "small"));
  else part.append(shown(a.result));
  const query = el("details");
  query.append(el("summary", "Show the query"), el("pre", a.sql));
  part.append(query, el("p", "BilledCost is what was invoiced. EffectiveCost spreads a one-time purchase over the time it covers. ListCost is the price before discount.", "tag"));
  return part;
}

function mark(a) {
  if (a.mark === "cannot") return "– says it cannot tell, but the answer was there";
  if (a.mark === "wrong") return "✗ wrong";
  return a.reply.cannot_tell ? "✓ right: says it cannot tell" : "✓ right";
}

function card(a, data) {
  const count = data.counts[a.way - 1], box = el("article", undefined, "card" + (data.build_first === a.way ? " chosen" : ""));
  box.id = `way-${a.way}`;
  box.append(el("h2", `${a.way}. ${NAMES[a.way]}`));
  if (data.build_first === a.way) box.append(el("p", "Build this first: the cheapest way that is good enough for who asks.", "reason"));
  box.append(el("span", mark(a), "mark " + a.mark));
  box.append(el("p", a.reply.cannot_tell ? "It is not in what I was given." : readable(a.reply.answer), "answer" + (a.unsupported.length ? " struck" : "")));
  if (a.unsupported.length) box.append(el("p", `Struck out: ${a.unsupported.join(", ")} stands nowhere in what it was given and comes from no sum that holds.`, "problem"));
  box.append(el("p", readable(a.reply.why)), el("p", "Recorded answer of a Claude model.", "tag"));
  const cited = a.passages.filter((p) => a.reply.sources.some((s) => s.replace(/[[\]]/g, "") === p.id));
  cited.forEach((p) => {
    const quote = el("div", undefined, "source" + (a.old.length && p.replaced_from ? " old" : ""));
    quote.append(el("b", title(p)), el("div", p.text));
    if (p.replaced_from) quote.append(el("div", `A later paper replaced this sentence from ${day(p.replaced_from)}.`, "tag"));
    box.append(quote);
  });
  if (!cited.length && !a.reply.cannot_tell && !a.reply.sources.includes("ROWS")) box.append(el("p", "It named no passage.", "small"));
  box.append(rows(a));
  box.append(el("p", `1,000 such questions: ${usd(count.per_thousand)} in model fees, plus ${usd(count.fixed)} a month for the services.`, "price"));
  return box;
}

function trace(data) {
  const out = $("trace");
  out.replaceChildren();
  data.answers.forEach((a) => {
    out.append(el("h3", `${a.way}. ${NAMES[a.way]}: the passages it was given`));
    const found = a.passages.map((p, i) => {
      const score = a.way === 1 ? `word score ${p.score.toFixed(2)}` : `joined score ${p.score.toFixed(4)} (word rank ${p.word_rank ?? "none"}, meaning rank ${p.meaning_rank ?? "none"})`;
      return [i + 1, title(p) + (p.replaced_from ? ` (replaced from ${day(p.replaced_from)})` : ""), score, p.text];
    });
    out.append(table(["Rank", "Paper", "Score", "Passage"], found));
    if (a.way === 3 && a.sql) {
      out.append(el("pre", a.sql));
      if (a.result.rows) out.append(table(a.result.columns, a.result.rows));
    }
  });
}

function draw(data) {
  last = data;
  $("truth").textContent = `“${data.question.text}” The right answer, written down before the run: ${data.right_answer}`;
  $("cards").replaceChildren(...data.answers.map((a) => card(a, data)));
  $("line").textContent = data.line;
  $("rule").textContent = `The rule: ${start.rule}`;
  const counts = $("counts");
  counts.replaceChildren();
  const head = el("tr");
  [`Of ${data.counts[0].of} questions for ${$("who").value === "both" ? "both" : "this team"}`, "Right", "Wrong but sounding sure", "Says it cannot tell, though it is there"].forEach((h) => head.append(el("th", h)));
  counts.append(head);
  data.counts.forEach((c) => {
    const tr = el("tr");
    [`${c.way}. ${NAMES[c.way]}`, c.right, c.wrong, c.cannot].forEach((v) => tr.append(el("td", String(v))));
    counts.append(tr);
  });
  trace(data);
  prices(data);
  $("result").hidden = false;
}

function prices(data) {
  const p = start.prices, db = start.database, out = $("price-table");
  out.replaceChildren();
  out.append(el("p", `Public list prices, region ${p.region}, as read on ${day(p.given_as_read_on)} at ${p.address}. Computed, not measured.`));
  out.append(table(["What is billed", "US dollars"], Object.values(p.meters).map((m) => [m.what, String(m.usd)])));
  out.append(el("p", `Search service: ${start.search_hours} hours a month. Database: assumed awake ${db.hours} hours a month at ${db.vcores} of a processor core (the least that is billed), with ${db.gb} GB stored.`));
  out.append(el("p", "Model fees use the size of the real saved prompts and replies, estimated at four characters to a token (the unit a model bills). Way 3 pays for two calls."));
  out.append(table(["Way", "Per question, tokens in", "Tokens out", "Fixed a month", "Per 1,000 questions"], data.counts.map((c) => [`${c.way}. ${NAMES[c.way]}`, c.tokens_in, c.tokens_out, usd(c.fixed), usd(c.per_thousand)])));
}

async function answer() {
  const mine = ++asked;
  $("go").disabled = true;
  $("problem").hidden = true;
  try {
    const reply = await fetch(`/api/run?q=${encodeURIComponent($("question").value)}&who=${encodeURIComponent($("who").value)}`);
    const body = await reply.json();
    if (!reply.ok) throw new Error(body.detail);
    if (mine === asked) draw(body);
  } catch (error) {
    if (mine !== asked) return;
    $("problem").textContent = `No answer: ${error.message} Press the button to try again.`;
    $("problem").hidden = false;
    $("result").hidden = true;
  } finally {
    if (mine === asked) $("go").disabled = false;
  }
}

const full = () => { $("full").textContent = $("question").selectedOptions[0].textContent; };

function reset() {
  asked++;
  $("go").disabled = false;
  $("question").value = start.menu[0].id;
  $("who").value = "both";
  full();
  $("result").hidden = true;
  $("problem").hidden = true;
  document.querySelectorAll("details").forEach((d) => { d.open = false; });
  endTour();
  window.scrollTo(0, 0);
}

const show = (node) => node.scrollIntoView({ behavior: "smooth", block: "start" });

const TOUR = [
  { text: () => "Step 1 of 4. The head of finance asks whether the agreed database discount arrived. Ask all three programs.", button: "Answer it", act: async () => { $("question").value = start.menu[0].id; full(); await answer(); } },
  {
    text: () => {
      const old = last.answers.filter((a) => a.old.length).map((a) => a.way);
      return old.length ? `Step 2 of 4. Way ${old.join(" and ")} rests on a contract sentence that a later paper replaced.` : "Step 2 of 4. The old and the new discount sentence are almost the same words. See both, with their dates.";
    },
    button: "Show it",
    act: () => {
      const old = last.answers.find((a) => a.old.length);
      if (old) show($(`way-${old.way}`)); else { $("how").open = true; show($("how")); }
    },
  },
  { text: () => "Step 3 of 4. Now the contracts team will ask instead. Watch the count, the price and the advice.", button: "Change who asks", act: async () => { $("who").value = "contracts"; await answer(); show($("line")); } },
  { text: () => "Step 4 of 4. See which Azure services would stand in for the parts of this page.", button: "Open and finish", act: () => { $("azure").open = true; show($("azure")); } },
];

function tourStep() {
  const s = TOUR[step];
  $("tour-text").textContent = s.text();
  $("tour-next").textContent = s.button;
  $("tour").hidden = false;
  document.body.classList.add("tour-on");
}

function endTour() {
  step = -1;
  $("tour").hidden = true;
  document.body.classList.remove("tour-on");
}

$("tour-start").addEventListener("click", () => { step = 0; tourStep(); });
$("tour-close").addEventListener("click", endTour);
$("tour-next").addEventListener("click", async () => {
  // A later step reads the answers, so they must be there.
  if (step > 0 && $("result").hidden) await answer();
  await TOUR[step].act();
  step += 1;
  if (step < TOUR.length) tourStep(); else endTour();
});
$("reset").addEventListener("click", reset);
$("ask").addEventListener("submit", (event) => { event.preventDefault(); answer(); });
$("question").addEventListener("change", () => { full(); if (!$("result").hidden) answer(); });
$("who").addEventListener("change", () => { if (!$("result").hidden) answer(); });

fetch("/api/start").then((r) => r.json()).then((data) => {
  start = data;
  data.menu.forEach((q) => $("question").append(new Option(q.text, q.id)));
  Object.entries(data.who).forEach(([id, text]) => $("who").append(new Option(text, id)));
  data.clauses.forEach((c) => {
    $("clauses").append(table(["", "Paper", "Sentence"], [["Old", title(c.old), c.old.text], [`New, from ${day(c.from)}`, title(c.new), c.new.text]]));
  });
  reset();
});
