const $ = (id) => document.getElementById(id);
const TEAMS = { finance: "Finance", sales: "Sales", engineering: "Engineering", hr: "HR", everyone: "Everyone" };
let report = null;
let tourStep = 0;
let ticket = 0;

function el(tag, text, className) {
  const node = document.createElement(tag);
  if (text !== undefined) node.textContent = text;
  if (className) node.className = className;
  return node;
}

async function get(url, as = "json") {
  const answer = await fetch(url);
  if (!answer.ok) throw new Error(url);
  return answer[as]();
}

const plural = (n, word) => `${n} ${word}${n === 1 ? "" : "s"}`;

async function run(updated) {
  const mine = ++ticket;
  const change = $("change").value;
  $("problem").hidden = true;
  $("run").disabled = $("update").disabled = true;
  try {
    const [result, importFile, terraform] = await Promise.all([
      get(`api/check?change=${change}&updated=${updated}`),
      get(`api/import-file?change=${change}`, "text"),
      get("api/terraform", "text"),
    ]);
    if (mine !== ticket) return false;
    report = result;
    draw(importFile, terraform);
    $("verdict").scrollIntoView({ behavior: "smooth" });
    return true;
  } catch {
    if (mine === ticket) {
      $("problem").textContent = "The test did not run. Check the connection and press the button again.";
      $("problem").hidden = false;
    }
    return false;
  } finally {
    if (mine === ticket) {
      $("run").disabled = false;
      $("update").disabled = Boolean(report && report.updated);
    }
  }
}

function scoreCard(title, result) {
  const open = result.seen_closed.length;
  const card = el("li", undefined, open || result.right < result.total ? "bad" : "good");
  card.append(el("h2", title));
  const counts = el("div", undefined, "count");
  const right = el("p", "answers correct");
  right.prepend(el("b", `${result.right} of ${result.total}`));
  const leak = el("p", `${open === 1 ? "file" : "files"} shown that she may not open`, "leak");
  leak.prepend(el("b", String(open)));
  counts.append(right, leak);
  card.append(counts);
  return card;
}

function draw(importFile, terraform) {
  const { before, stale, current, updated } = report;
  const open = current.seen_closed;
  $("result").hidden = false;
  $("verdict").textContent = open.length
    ? `Yes. Ana is still shown ${plural(open.length, "file")} she may no longer open.`
    : "No. After the import, Ana is shown no file she may not open.";
  const cards = [scoreCard("Before the change", before), scoreCard("After it, readers not updated", stale)];
  if (updated) cards.push(scoreCard("Readers brought up to date", current));
  $("scores").replaceChildren(...cards);

  const box = el("div", undefined, `box ${open.length ? "bad" : "good"}`);
  if (open.length) {
    box.append(el("h2", "Ana may no longer open these, but the search still shows them"));
    const list = el("ul");
    list.append(...open.map((f) => el("li", f.title)));
    box.append(list);
  } else {
    const sales = current.rows.filter((r) => r.about === "sales" && r.outcome === "answered").length;
    const gone = stale.seen_closed.map((f) => f.title);
    const which = gone.length === 1 ? gone[0] : `All ${gone.length} of them`;
    box.append(el("p", `${which} ${gone.length === 1 ? "is" : "are"} no longer shown.` +
      (sales ? ` Sales questions answered from Sales files: ${sales}.` : "")));
  }
  $("closed").replaceChildren(box);

  $("update").disabled = updated;
  $("update-note").textContent = updated
    ? `Done: ${plural(report.changed_files, "changed file")} imported again. To start over, press Reset sample data.`
    : `The shared drive already has the new readers. The search's saved list for ${plural(report.changed_files, "file")} does not.`;

  const rows = [...current.rows].sort((a, b) => a.right - b.right);
  $("rows").replaceChildren(...rows.map((r) => {
    const item = el("li");
    const head = el("p");
    head.append(el("span", r.outcome, r.right ? "tag" : "tag bad"), el("strong", r.question));
    item.append(head);
    const lead = r.outcome === "kept hidden" ? "The file with the answer stayed hidden. The search showed: " : "";
    if (r.file) item.append(el("p", `${lead}${r.sentence} (from: ${r.file}${r.closed ? ", which Ana may not open" : ""})`));
    else item.append(el("p", `${lead}Nothing was found.`.replace("showed: Nothing was found.", "found nothing.")));
    return item;
  }));

  $("terraform").textContent = terraform;
  $("import-file").textContent = importFile;
  $("import-link").href = `api/import-file?change=${$("change").value}`;
  $("request").textContent = [
    "POST https://discoveryengine.googleapis.com/v1/projects/PROJECT_ID/locations/global/",
    "  collections/default_collection/dataStores/company-files/branches/0/documents:import",
    JSON.stringify({
      gcsSource: { inputUris: ["gs://YOUR_BUCKET/metadata-changes.jsonl"], dataSchema: "document" },
      reconciliationMode: "INCREMENTAL",
    }, null, 2),
  ].join("\n");
  showTour();
}

function clearResult() {
  ticket++;
  report = null;
  $("result").hidden = true;
  $("problem").hidden = true;
  $("run").disabled = false;
  for (const id of ["questions", "cloud", "company"]) $(id).open = false;
}

const TOUR = [
  { text: "Pick the change, then ask the 30 questions as Ana.", button: "Ask them", act: () => run(false) },
  { text: "Each number is counted from that run. Ana may not open the listed files, yet the search shows them.",
    button: "Next", act: () => $("closed").scrollIntoView({ behavior: "smooth" }) },
  { text: "Import the changed files again, so the search gets the new readers.", button: "Bring the readers up to date",
    act: () => run(true) },
  { text: "The same 30 questions ran again. Ana is shown no file she may not open.", button: "Close the tour", act: () => {} },
];

function showTour() {
  if ($("tour").hidden) return;
  if (!report) tourStep = 0;
  else if (report.updated) tourStep = 3;
  else if (tourStep === 0 || tourStep === 3) tourStep = 1;
  const step = TOUR[tourStep];
  $("tour-count").textContent = `Step ${tourStep + 1} of ${TOUR.length}.`;
  $("tour-text").textContent = step.text;
  $("tour-next").textContent = step.button;
  $("tour-end").hidden = tourStep === TOUR.length - 1;
}

function endTour() {
  $("tour").hidden = true;
}

$("run").addEventListener("click", () => run(false));
$("update").addEventListener("click", () => run(true));
$("change").addEventListener("change", () => { clearResult(); showTour(); });
$("reset").addEventListener("click", () => {
  clearResult();
  endTour();
  $("change").value = "move";
  window.scrollTo({ top: 0 });
});
$("tour-start").addEventListener("click", () => {
  clearResult();
  tourStep = 0;
  $("tour").hidden = false;
  showTour();
});
$("tour-end").addEventListener("click", endTour);
$("tour-next").addEventListener("click", async () => {
  const at = tourStep;
  if (at === TOUR.length - 1) return endTour();
  if (at === 1) {
    TOUR[1].act();
    tourStep = 2;
    return showTour();
  }
  await TOUR[at].act();
});

get("api/company").then((company) => {
  document.querySelector("#company tbody").replaceChildren(...company.files.map((file) => {
    const row = el("tr");
    row.append(el("td", file.title), el("td", TEAMS[file.team]), el("td", file.readers.join(", ")));
    return row;
  }));
}).catch(() => {
  document.querySelector("#company tbody").replaceChildren(el("tr", "The list did not load. Reload the page."));
});
