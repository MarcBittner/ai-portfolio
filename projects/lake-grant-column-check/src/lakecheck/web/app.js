"use strict";
const $ = (id) => document.getElementById(id);
let ran = false;
let latest = 0;
let scored = false;

function el(tag, text, cls) {
  const node = document.createElement(tag);
  if (text !== undefined) node.textContent = text;
  if (cls) node.className = cls;
  return node;
}

async function get(url) {
  const response = await fetch(url);
  if (!response.ok) throw new Error(String(response.status));
  return response.json();
}

function fail() {
  $("error").textContent = "The server did not answer. Reload the page and try again.";
  $("error").hidden = false;
  $("result").hidden = true;
}

const words = (name) => name.replaceAll("_", " ");

function preview(data) {
  const table = $("rows");
  table.replaceChildren();
  $("norows").hidden = data.columns.length > 0;
  $("sql").textContent = data.sql ? "Query run on the made-up rows: " + data.sql : "";
  if (!data.columns.length) return;
  // The id first, then the personal columns, so a phone shows them without scrolling sideways.
  const order = data.columns.map((_, i) => i).sort((a, b) =>
    (a > 0 && !data.columns[a].personal) - (b > 0 && !data.columns[b].personal));
  const head = table.insertRow();
  for (const column of order.map((i) => data.columns[i])) {
    const th = el("th", words(column.name), column.personal ? "personal" : "");
    if (column.personal) th.prepend(el("span", "PERSONAL", "tag"));
    head.append(th);
  }
  for (const row of data.rows) {
    const tr = table.insertRow();
    for (const i of order) tr.append(el("td", String(row[i]), data.columns[i].personal ? "personal" : ""));
  }
  table.parentElement.scrollLeft = 0;
}

function change(data) {
  $("change").replaceChildren(...data.lines.map((line, i) =>
    el("span", "+ " + line, data.marks.includes(i + 1) ? "mark" : "")));
  $("also").textContent = data.also;
}

function report(findings, readers) {
  const out = $("report-body");
  out.replaceChildren();
  if (findings.length) {
    const list = el("ul", undefined, "findings");
    for (const f of findings) list.append(el("li", `${f.reader}: ${words(f.what)}. ${f.why}`));
    out.append(el("h3", "What stops this change"), list);
  }
  out.append(el("h3", "Every reader, before and after"));
  readers.forEach((reader, index) => {
    const columns = reader.tables.flatMap((t) => t.columns);
    const reads = columns.filter((c) => c.after === "reads it");
    const section = el("details", undefined, "reader");
    section.open = index === 0;
    section.append(el("summary", `${reader.reader}: reads ${reads.length} columns after, ` +
      `${reads.filter((c) => c.personal).length} of them personal`), el("p", reader.how, "small"));
    for (const table of reader.tables) {
      section.append(el("h4", table.table));
      const grid = el("table", undefined, "report");
      const head = grid.insertRow();
      for (const name of ["Column", "Before", "After", "Why, and the line or old grant that opens it"]) {
        head.append(el("th", name));
      }
      for (const column of table.columns) {
        const tr = grid.insertRow();
        const name = el("td", words(column.column), column.personal ? "personal" : "");
        if (column.personal) name.prepend(el("span", "PERSONAL", "tag"));
        const why = el("td", column.reason);
        for (const source of column.sources) why.append(el("span", source, "source"));
        tr.append(name, el("td", column.before), el("td", column.after,
          column.before === column.after ? "" : "changed"), why);
      }
      const box = el("div", undefined, "scroll");
      box.append(grid);
      section.append(box);
    }
    if (reader.silent) {
      section.append(el("p", `Other tables with nothing before and after: ${reader.silent}.`, "small"));
    }
    out.append(section);
  });
}

async function score() {
  if (scored) return;
  const s = await get("/api/score");
  $("score").textContent = `The same checker on ${s.faults + s.clean} made-up changes of our own: it found ` +
    `${s.found} of ${s.faults} planted faults with the right column and reason, and stopped ${s.stopped} of ` +
    `${s.clean} clean ones. We wrote the cases and the rules, so this is not what a real account answers.` +
    (s.missed.length ? " Missed: " + s.missed.join("; ") : "");
  scored = true;
}

async function show(move) {
  const mine = ++latest;
  $("show").disabled = true;
  try {
    const data = await get("/api/review?choice=" + encodeURIComponent($("choice").value));
    if (mine !== latest) return;
    $("error").hidden = true;
    $("result").hidden = false;
    $("sentence").textContent = data.sentence;
    $("sentence").className = "banner " + data.state;
    const f = data.figures;
    $("got").textContent = `${f.got} of ${f.needed}`;
    $("personal").textContent = f.personal;
    $("extra").textContent = f.extra;
    $("extra-names").textContent = f.extra_tables.length ? "Not asked for: " + f.extra_tables.join(", ") : "";
    $("checked").textContent = data.checked;
    $("unchanged").textContent = data.unchanged.length ?
      "Not part of this change: an old grant made by hand still shows personal columns to " +
      data.unchanged.join(", ") + ". See the full report." : "";
    preview(data.preview);
    change(data.change);
    report(data.findings, data.report);
    ran = true;
    if (move) $("sentence").scrollIntoView({ behavior: "smooth", block: "start" });
    await score();
  } catch {
    fail();
  } finally {
    if (mine === latest) $("show").disabled = false;
  }
}

const STEPS = [
  ["ask", "choice", "1 of 4. The menu holds four ways a team could write this change. The second one is chosen."],
  ["run", "show", "2 of 4. The button works out what every reader could read once the change is merged."],
  ["run", "sentence", "3 of 4. Read the sentence, the rows and the figures. Then try the other choices in the menu."],
  ["report", "report", "4 of 4. The full report shows each reader, table and column, and what opens it."],
];
let step = -1;

function unspot() {
  document.querySelectorAll(".spot").forEach((n) => n.classList.remove("spot"));
}

async function tour(next) {
  unspot();
  step = next;
  if (step < 0 || step >= STEPS.length) {
    step = -1;
    $("tour").hidden = true;
    document.body.classList.remove("touring");
    return;
  }
  const [need, target, text] = STEPS[step];
  if (need !== "ask" && target !== "show" && !ran) await show(false);
  if (need === "report") $("report").open = true;
  $(target).classList.add("spot");
  $(target).scrollIntoView({ behavior: "smooth", block: target === "report" ? "start" : "center" });
  $("tour-text").textContent = text;
  $("tour-next").textContent = step === STEPS.length - 1 ? "Close" : "Next";
  $("tour").hidden = false;
  document.body.classList.add("touring");
}

async function begin() {
  const data = await get("/api/start");
  $("wanted").textContent = `The platform, an outside service that shows which pumps are due, asks for: ` +
    `${data.label}, ${data.needed} columns it needs, ${data.forbidden.length} it must not get ` +
    `(${data.forbidden.join(", ")}).`;
  Object.entries(data.choices).forEach(([key, label], i) => {
    const option = el("option", `(${"abcd"[i]}) ${label}`);
    option.value = key;
    $("choice").append(option);
  });
  const first = () => {
    $("choice").value = data.default;
  };
  first();
  $("choice").disabled = false;
  $("show").disabled = false;
  $("choice").addEventListener("change", () => { if (ran) show(false); });
  $("show").addEventListener("click", () => show(true));
  $("reset").addEventListener("click", () => {
    latest += 1;
    ran = false;
    first();
    tour(-1);
    $("result").hidden = true;
    $("report").open = false;
    $("show").disabled = false;
    window.scrollTo(0, 0);
  });
  $("tour-start").addEventListener("click", () => tour(0));
  $("tour-next").addEventListener("click", () => tour(step + 1));
}

begin().catch(fail);
