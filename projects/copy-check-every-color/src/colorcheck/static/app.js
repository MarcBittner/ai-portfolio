const $ = (id) => document.getElementById(id);
const el = (tag, text, cls) => {
  const node = document.createElement(tag);
  if (text !== undefined) node.textContent = text;
  if (cls) node.className = cls;
  return node;
};
const MARKS = {fine: "✓ Fine", corrected: "✎ Corrected", removed: "✕ Removed", needs_you: "? Needs you"};
const STATES = {right: "✓ Answered right", wrong: "✕ Answered wrong", unanswered: "– Not answered"};
let sheet = null;
let result = null;

async function ask(url, body) {
  const options = body ? {method: "POST", headers: {"Content-Type": "application/json"}, body: JSON.stringify(body)} : {};
  let response;
  try {
    response = await fetch(url, options);
  } catch {
    throw new Error("The server did not answer. Try again.");
  }
  const data = await response.json().catch(() => ({}));
  if (!response.ok) throw new Error(typeof data.detail === "string" ? data.detail : "The request was refused.");
  return data;
}

const fail = (error) => {
  $("problem").textContent = error.message;
  $("problem").hidden = false;
  $("problem").scrollIntoView({block: "center"});
};

const chosen = () => $("extra").value || null;
const mix = (color) => Object.entries(sheet.shirt.colors[color]).map(([f, v]) => `${v}% ${f}`).join(", ");

function swatches() {
  const extra = chosen();
  const items = [...sheet.shirt.always_on_sale, extra].map((color) => {
    const li = el("li");
    const dot = el("span");
    dot.style.background = color ? sheet.shirt.swatches[color] : "transparent";
    if (!color) dot.style.borderStyle = "dashed";
    li.append(dot, color || "No extra");
    return li;
  });
  $("swatches").replaceChildren(...items);
  $("tee").setAttribute("fill", sheet.shirt.swatches[extra || "Navy"]);
  $("fiber").textContent = extra ? `${extra} is ${mix(extra)}.` : "All colors on sale are 100% cotton.";
  if (result) {
    const stale = result.checked.extra !== extra;
    $("stale").hidden = !stale;
    $("stale").textContent = stale
      ? `You changed the color on sale. The verdicts below are for ${result.checked.extra || "no extra color"}. ` +
        "Press Check the copy again."
      : "";
  }
}

function piece(p, index) {
  const box = el("article", undefined, `piece ${p.verdict}`);
  const head = el("p");
  head.append(el("span", MARKS[p.verdict], "mark"), ` · ${p.field === "title" ? "Title" : "Line " + index} `);
  if (p.by_hand) head.append(el("span", "changed by hand for this demo", "tag"));
  box.append(head);
  if (p.verdict === "fine" || p.verdict === "needs_you") {
    box.append(el("p", p.before));
  } else {
    const before = el("p", "Before: ");
    before.append(el("del", p.before));
    box.append(before, el("p", p.verdict === "removed" ? "After: taken off the page." : `After: ${p.after}`));
  }
  for (const why of p.reasons) box.append(el("p", why, "small"));
  return box;
}

function column(shop) {
  const box = el("section", undefined, "shop");
  box.append(el("h3", shop.name), el("p", shop.summary, "small"));
  let line = 0;
  for (const p of shop.pieces) box.append(piece(p, p.field === "title" ? 0 : ++line));
  return box;
}

function pair(p) {
  const box = $("pair");
  if (!p) {
    box.replaceChildren(el("p", "With these colors, no line gets one verdict in one shop and another in the next."));
    return;
  }
  const two = el("div", undefined, "two");
  const left = el("div");
  left.append(el("p", `✓ Fine in ${p.fine.shop}, on the page for ${p.color} only`, "mark"), el("p", p.fine.before));
  const right = el("div");
  right.append(el("p", `✎ Stopped in ${p.stopped.shop}, one page for all colors`, "mark"), el("p", p.stopped.before),
    el("p", `Now: ${p.stopped.after}`), el("p", p.stopped.why, "small"));
  two.append(left, right);
  box.replaceChildren(el("strong", `Same words, two verdicts: "${p.words}"`), two);
}

const sum = (s) => `${s.right} answered right, ${s.wrong} answered wrong, ${s.unanswered} not answered`;

function questions(r) {
  $("sums").textContent = `Before: ${sum(r.sums.before)}. After: ${sum(r.sums.after)}.`;
  const head = el("tr");
  for (const name of ["Question", "Before the check", "After the check"]) head.append(el("th", name));
  const rows = r.questions.map((q) => {
    const tr = el("tr");
    tr.append(el("td", q.question));
    for (const [label, side] of [["Before the check", q.before], ["After the check", q.after]]) {
      const td = el("td");
      td.dataset.label = label;
      td.append(el("strong", STATES[side.state]));
      if (side.line) td.append(el("div", `${side.shop}: ${side.line}`));
      tr.append(td);
    }
    return tr;
  });
  $("questions").replaceChildren(head, ...rows);
  $("todos").replaceChildren(...r.todos.map((t) => el("li", `To do: ${t}`)));
}

function show(r) {
  result = r;
  $("verdict").textContent = r.verdict;
  $("moved").textContent = r.moved;
  pair(r.pair);
  // On a narrow screen the shops stack, so the one with the most changes comes first.
  const shops = matchMedia("(max-width:760px)").matches ? [...r.shops].sort((a, b) => b.changed - a.changed) : r.shops;
  $("shops").replaceChildren(...shops.map(column));
  questions(r);
  $("record").replaceChildren();
  $("results").hidden = false;
  swatches();
}

async function check() {
  $("problem").hidden = true;
  $("check").disabled = true;
  try {
    show(await ask("/api/check", {extra: chosen()}));
    $("verdict").scrollIntoView();
  } catch (error) {
    fail(error);
  } finally {
    $("check").disabled = false;
  }
}

function download(feed) {
  const link = el("a");
  link.href = URL.createObjectURL(new Blob([JSON.stringify(feed, null, 2)], {type: "application/json"}));
  link.download = "product-feed.json";
  link.click();
  URL.revokeObjectURL(link.href);
}

function record(r) {
  const table = el("table");
  const head = el("tr");
  for (const name of ["Shop", "Approved line", "Fact behind it"]) head.append(el("th", name));
  table.append(head);
  table.className = "stack";
  for (const line of r.lines) {
    const tr = el("tr");
    const fact = el("td", line.fact);
    fact.dataset.label = "Fact behind it";
    tr.append(el("td", line.shop), el("td", line.text), fact);
    table.append(tr);
  }
  const scroll = el("div", undefined, "scroll");
  scroll.append(table);
  const v = r.versions;
  const held = r.held_out.map((h) => el("p", `Left out, waiting for you: ${h.shop}, "${h.text}" ${h.why}`, "problem"));
  const file = el("button", `Download the ${r.feed_for} feed file`);
  file.onclick = () => download(r.feed);
  $("record").replaceChildren(
    el("h3", `Approved: ${r.lines.length} lines, ${r.approved_at}`),
    el("p", `Extra color: ${r.color_choice}. Versions: ${v.fact_sheet.split(" (")[0]}, ${v.drafts}, ${v.brand_voice}. ` +
      "Nothing was sent anywhere.", "small"),
    ...held, scroll, file);
}

async function approve() {
  $("problem").hidden = true;
  $("record").replaceChildren();
  try {
    record(await ask("/api/approve", {extra: chosen(), checked: result.checked}));
  } catch (error) {
    const note = el("p", error.message, "problem");
    note.setAttribute("role", "alert");
    $("record").replaceChildren(note);
  }
}

async function counted() {
  if ($("counted").childElementCount) return;
  const c = await ask("/api/count");
  const table = (head, rows) => {
    const t = el("table");
    const first = el("tr");
    head.forEach((h) => first.append(el("th", h)));
    t.append(first);
    for (const row of rows) {
      const tr = el("tr");
      row.forEach((cell) => tr.append(el("td", String(cell))));
      t.append(tr);
    }
    const box = el("div", undefined, "scroll");
    box.append(t);
    return box;
  };
  const names = {word_list: "List of forbidden words", main_entry: "List plus the product's main entry",
    ours: "This check"};
  const kinds = {right_all: "true for all colors", solid_only: "true for solid colors only", one_color:
    "true on a one-color page", small_part: "a small part under 5 percent", no_fact: "a claim without a fact",
    half_true: "a half-true word", wrong_weight: "wrong weight", no_origin: "origin missing", too_long:
    "title too long", brand_word: "a word the brand does not use", unusual_words: "true, in unusual words",
    plain_praise: "plain praise"};
  const w = Object.values(c.ways)[0];
  $("counted").replaceChildren(
    el("p", `${c.lines} made-up lines about ${c.garments} made-up garments, written by a model that did not see the ` +
      `checker, with the right answer saved beside each: ${w.wrong_lines} wrong, ${w.right_lines} right.`),
    table(["Way of checking", "Wrong line let through", "Right line stopped", "Left to a person"],
      Object.entries(c.ways).map(([k, v]) => [names[k], `${v.let_through} of ${v.wrong_lines}`,
        `${v.stopped} of ${v.right_lines}`, v.to_person])),
    el("h4", "Faults by kind of line"),
    table(["Kind of line", "Lines", names.word_list, names.main_entry, names.ours, "Ours: to a person"],
      Object.entries(c.kinds).map(([k, r]) => [kinds[k], r.lines, r.word_list, r.main_entry, r.ours, r.person])),
    el("p", "Each count is lines let through wrongly, or stopped wrongly for the kinds that are right.", "small"),
    el("p", `Where this check is no better than one of the other two: ${c.no_better.map((k) => kinds[k]).join("; ")
      || "nowhere in this set"}.`),
    el("h4", "Our own mistakes"),
    c.mistakes.length
      ? table(["Mistake", "Kind of line", "Line"], c.mistakes.map((m) => [m.mistake, kinds[m.kind], m.text]))
      : el("p", "None in this set. That does not mean none elsewhere."));
}

const TOUR = [
  ["check", "1 of 4. One AI draft, three shops, one shirt in several colors. Press Check the copy, or Next."],
  ["pair", "2 of 4. The same words pass on a page for one color and are stopped on a page for all colors."],
  ["extra", "3 of 4. Change the extra color, then press Check the copy again. The AI's text stays as it was."],
  ["approve", "4 of 4. Approve what passed. The server refuses if anything changed since the check."],
];
let step = -1;

async function tour(next) {
  document.querySelectorAll(".spot").forEach((n) => n.classList.remove("spot"));
  step = next;
  if (step < 0 || step >= TOUR.length) {
    $("tour").hidden = true;
    return;
  }
  if (step > 0 && !result) await check();
  const [id, text] = TOUR[step];
  $("tourtext").textContent = text;
  $("tournext").textContent = step === TOUR.length - 1 ? "Finish" : "Next";
  $("tour").hidden = false;
  $(id).classList.add("spot");
  $(id).scrollIntoView({block: "center"});
}

function reset() {
  result = null;
  $("extra").value = sheet.shirt.default_extra;
  $("results").hidden = true;
  $("problem").hidden = true;
  $("record").replaceChildren();
  document.querySelectorAll("details").forEach((d) => (d.open = false));
  tour(-1);
  swatches();
  scrollTo(0, 0);
}

async function start() {
  sheet = await ask("/api/facts");
  $("today").textContent = sheet.today;
  $("recorded").textContent = sheet.recorded;
  $("instruction").textContent = sheet.instruction;
  const options = [["", "None"], ...sheet.shirt.extra_colors.map((c) => [c, `${c} (${mix(c)})`])];
  $("extra").replaceChildren(...options.map(([value, text]) => new Option(text, value)));
  $("extra").value = sheet.shirt.default_extra;
  swatches();
}

$("extra").onchange = swatches;
$("check").onclick = check;
$("approve").onclick = approve;
$("reset").onclick = reset;
$("tourstart").onclick = () => tour(0);
$("tournext").onclick = () => tour(step + 1);
$("tourclose").onclick = () => tour(-1);
$("count").ontoggle = () => $("count").open && counted().catch(fail);
start().catch(fail);
