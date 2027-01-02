const $ = (id) => document.getElementById(id);
const WHO = { small: "the small model", large: "the large model", cascade: "the small model first, then the large" };
let start, previous = null;

function el(tag, text, attrs = {}) {
  const node = document.createElement(tag);
  if (text !== undefined) node.textContent = text;
  Object.assign(node, attrs);
  return node;
}

function row(cells, tag = "td") {
  const tr = el("tr");
  for (const cell of cells) {
    const td = el(tag);
    td.append(cell);
    tr.append(td);
  }
  return tr;
}

function money(value) {
  return "$" + (value < 1 ? value.toFixed(3) : value.toFixed(2));
}

function faultLink(n) {
  return el("button", String(n), { type: "button", className: "link", onclick: () => open60(n) });
}

function open60(n) {
  $("fault").value = String(n);
  find();
  window.scrollTo({ top: 0, behavior: "smooth" });
}

function countsLine(choice) {
  const s = start.evaluation.choices[choice];
  return `60 test faults: ${s.right} right, wrong part ${s.wrong_part}, left to a person ${s.to_person}, ` +
    `part missed ${s.missed}, cost per 1,000 faults ${money(s.cost_per_1000)}.`;
}

function verdict(choice) {
  const s = start.evaluation.choices[choice];
  const inUse = start.evaluation.choices[start.evaluation.in_use];
  const node = $("verdict");
  node.className = s.released ? "yes" : "no";
  const never = choice === "cascade" && !s.rows.some((r) => r.asked_twice);
  node.replaceChildren(s.released
    ? `Passes the release rule: no wrong part among the 60, and no fewer right answers than the version in use (the large model).`
    : `Not ready for release: ${s.wrong_part} wrong parts, ${s.right} right against ${inUse.right} for the version in use (the large model). `);
  if (never) node.append("No check failed on these 60, so the large model was never asked: these are the small model's answers. ");
  if (s.released) return;
  const bad = s.rows.filter((r) => !r.right);
  for (const r of bad) {
    const what = r.wrong_part ? "would send a wrong part" : r.outcome === "person" ? "goes to a person" : "gets no part though one was right";
    node.append("Fault ", faultLink(r.n), ` ${what}. `);
  }
}

function showSource(source) {
  $("sourcetitle").textContent = source.title;
  $("sourcelines").replaceChildren(...source.lines.map((line, i) => {
    const li = el("li");
    li.append(i === source.mark ? el("mark", line) : line);
    return li;
  }));
  $("source").close();
  // The tour's button must stay usable, so the page opens beside it instead of over it.
  if ($("tour").hidden) $("source").showModal();
  else $("source").show();
  $("sourcelines").querySelector("mark")?.scrollIntoView({ block: "nearest" });
}

function render(r) {
  $("empty").hidden = true;
  $("error").hidden = true;
  $("result").hidden = false;
  $("for").textContent = `Out, for ${r.machine}:`;
  $("headline").textContent = r.headline;

  const same = previous && previous.n === r.n && previous.reader !== r.reader;
  $("before").hidden = !same;
  if (same) $("before").textContent = `Before, with ${WHO[previous.reader]}: ${previous.headline}`;

  const names = r.attempts.map((a) => `${start.prices[a.model].name} (${start.recorded[a.model].date})`);
  $("who").textContent = names.length
    ? `Recorded answers of two Claude models, several faults to one reader. Read here by ${names.join(", then ")}.` +
      (r.outcome === "answer" ? " The answer passed the checks." : "")
    : "No model was asked: code stopped before the pages were read.";

  $("facts").replaceChildren(...r.facts.map((fact) => {
    const li = el("li");
    li.append(el("b", fact.label), el("div", fact.text));
    for (const source of fact.sources) {
      li.append(el("button", `Open: ${source.title}`, { type: "button", className: "link", onclick: () => showSource(source) }));
    }
    return li;
  }));
  $("line").textContent = r.line;

  $("counts").textContent = countsLine(r.reader);
  verdict(r.reader);
  const changed = previous && previous.reader !== r.reader;
  $("earlier").hidden = !changed;
  if (changed) $("earlier").textContent = `Earlier choice, ${WHO[previous.reader]}: ${countsLine(previous.reader)}`;

  $("calls").replaceChildren(row(["System", "Asked about", "Result", "Time"], "th"), ...r.calls.map((c) => {
    const about = c.asked.codes ? c.asked.codes.map((x) => `code ${x.spn}/${x.fmi}`).join(", ")
      : c.asked.numbers ? c.asked.numbers.join(", ")
        : [c.asked.serial, c.asked.controller && `${c.asked.controller} controller`].filter(Boolean).join(", ");
    const status = c.attempts > 1 ? `${c.status} after ${c.attempts} tries` : c.status;
    return row([c.name, about, status, `${c.ms} ms`]);
  }));
  previous = r;
}

async function find() {
  const button = $("find");
  button.disabled = true;
  button.textContent = "Asking the systems…";
  try {
    const response = await fetch("/api/find", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ n: Number($("fault").value), reader: $("reader").value }),
    });
    if (!response.ok) throw new Error(String(response.status));
    render(await response.json());
  } catch {
    $("result").hidden = true;
    $("error").hidden = false;
    $("error").textContent = "No answer could be made. Take no part yet, and press Find the part again.";
  } finally {
    button.disabled = false;
    button.textContent = "Find the part";
  }
}

function cellFor(r) {
  const text = r.outcome === "person" ? "to a person" : r.part || "no part";
  const mark = r.right ? "" : r.wrong_part ? " (wrong part)" : r.outcome === "person" ? "" : " (part missed)";
  return el("span", text + mark, { className: r.right ? "" : "miss" });
}

function howItIsDecided() {
  const e = start.evaluation;
  const { small, large, cascade } = e.choices;
  $("retrieval").textContent =
    `Search: the right page was among those handed over for ${small.page_given} of ${small.page_wanted} faults that have one; ` +
    `pages for another serial range handed over: ${small.other_range_pages}. ` +
    `Reading, when the right page was there: the small model read the right part for ${small.part_read} of ${small.page_given}, ` +
    `the large model for ${large.part_read} of ${large.page_given}.`;
  const names = {
    exists: "The part number stands letter by letter in the parts list", fits: "The part fits this serial number",
    current: "It is the current number, not a replaced one", quote: "The quoted sentence stands word for word in a handed page",
    page: "That page is for this controller and this way of failing", bulletin: "No open service bulletin says otherwise",
  };
  $("checks").replaceChildren(row(["Check", "Small", "Large", "Small, then large"], "th"),
    ...Object.entries(names).map(([id, name]) => row([name, ...[small, large, cascade].map((s) => String(s.caught[id]))])));
  $("passed").textContent =
    `Wrong answers that pass all six checks, the number to look at before a release: small model ${small.passed_wrong}, ` +
    `large model ${large.passed_wrong}, small then large ${cascade.passed_wrong}. ` +
    "A check can reject a number that is there; it cannot see a part that is missing.";
  $("sixty").replaceChildren(row(["Fault", "Small", "Large", "Small, then large"], "th"),
    ...small.rows.map((r, i) => row([faultLink(r.n), cellFor(r), cellFor(large.rows[i]), cellFor(cascade.rows[i])])));
  $("cost").textContent =
    "Cost is estimated: characters of the saved prompt and reply divided by 4 give the tokens, priced per million at " +
    `${start.prices.small.name} $${start.prices.small.in} in and $${start.prices.small.out} out, ` +
    `${start.prices.large.name} $${start.prices.large.in} in and $${start.prices.large.out} out ` +
    `(published prices, ${start.prices.opened}). A fault read twice costs twice.`;
}

const TOUR = [
  ["1 of 4. A loader shows that a signal line is broken. Next presses Find the part.", async () => {
    reset();
    await find();
    $("out").scrollIntoView({ behavior: "smooth" });
  }],
  ["2 of 4. Read the one sentence, then the facts. Next opens the manual page with the sentence marked.",
    () => { const b = document.querySelector("#facts li:nth-child(2) button"); if (b) b.click(); }],
  ["3 of 4. Next takes a harder fault and lets the large model read it, then the small one.", async () => {
    $("source").close();
    $("fault").value = "15";
    $("reader").value = "large";
    await find();
    $("reader").value = "small";
    await find();
    window.scrollTo({ top: $("out").offsetTop - 8, behavior: "smooth" });
  }],
  ["4 of 4. The small model missed a part and every check let it pass. The table of 60 is under How it is decided.",
    () => { $("how").open = true; $("how").scrollIntoView({ behavior: "smooth" }); }],
];
let step = 0;

function showStep() {
  $("tour").hidden = false;
  $("tourtext").textContent = TOUR[step][0];
  $("tournext").textContent = step === TOUR.length - 1 ? "Show it and close" : "Next";
}

function reset() {
  previous = null;
  $("fault").value = "1";
  $("reader").value = "small";
  $("result").hidden = true;
  $("error").hidden = true;
  $("empty").hidden = false;
  $("how").open = false;
  $("asked").open = false;
}

$("form").addEventListener("submit", (event) => { event.preventDefault(); find(); });
$("reset").addEventListener("click", () => { $("tour").hidden = true; $("source").close(); reset(); window.scrollTo(0, 0); });
$("tourstart").addEventListener("click", () => { step = 0; showStep(); });
$("tourclose").addEventListener("click", () => { $("tour").hidden = true; $("source").close(); });
$("tournext").addEventListener("click", async () => {
  $("tournext").disabled = true;
  await TOUR[step][1]();
  $("tournext").disabled = false;
  step += 1;
  if (step === TOUR.length) $("tour").hidden = true;
  else showStep();
});

(async () => {
  start = await (await fetch("/api/start")).json();
  const prepared = el("optgroup", undefined, { label: "Eight prepared faults" });
  const rest = el("optgroup", undefined, { label: "The other test faults" });
  for (const f of start.faults) {
    (f.prepared ? prepared : rest).append(el("option", `${f.prepared ? "" : f.n + ". "}${f.label}`, { value: f.n }));
  }
  $("fault").replaceChildren(prepared, rest);
  howItIsDecided();
  reset();
  $("find").disabled = false;
})();
