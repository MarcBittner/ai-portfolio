const $ = (id) => document.getElementById(id);
let start;

const el = (tag, text, cls) => {
  const node = document.createElement(tag);
  if (text !== undefined) node.textContent = text;
  if (cls) node.className = cls;
  return node;
};
const day = (iso) => new Date(iso + "T12:00:00Z").toLocaleDateString("en-GB",
  { day: "numeric", month: "long", year: "numeric", timeZone: "UTC" });

function table(head, rows) {
  const box = el("div", undefined, "scroll");
  const t = el("table");
  const first = t.insertRow();
  head.forEach((h) => first.append(el("th", h)));
  rows.forEach((cells) => {
    const row = t.insertRow();
    cells.forEach((c) => row.insertCell().append(c));
  });
  box.append(t);
  return box;
}

function showError(text) {
  $("error").textContent = text;
  $("error").hidden = !text;
}

function showRecord(record) {
  const body = $("record-body");
  body.replaceChildren(
    el("p", `Asked by: ${record.asked_by}. When: ${record.asked_at}.`),
    el("p", `Night of ${day(record.night)}. Goes back: ${record.goes_back.toLowerCase()}. ` +
      `MLflow ${record.library.mlflow}, scikit-learn ${record.library.scikit_learn}.`),
    el("h3", "What the data feed has changed since version 1"),
    table(["Since", "Change"], record.feed_changes.map((c) => [day(c.date), c.text])));
  record.versions.forEach((v) => {
    body.append(el("h3", `Version ${v.version}: ${v.passed ? "allowed" : "passed over"}`),
      el("p", `Released ${day(v.released)}. Approved by: ${v.approved_by}, ${day(v.approved_on)}.`, "small"),
      table(["Check", "Result", "Fingerprint"], v.checks.map((c) => {
        const what = el("div");
        what.append(el("div", c.name), el("div", c.detail, "small"));
        const print = el("code", c.fingerprint ? c.fingerprint.slice(7, 19) : "none");
        print.title = c.fingerprint;
        const word = { pass: "passed", fail: "failed", note: "noted", skipped: "not run" }[c.result];
        return [what, el("span", word, c.result), print];
      })));
  });
}

function show(found) {
  $("headline").textContent = found.headline;
  $("sentence").textContent = found.sentence;
  $("truth").textContent = found.truth &&
    `Checked afterwards against the made-up full year, which the checker never sees: ${found.truth}`;
  $("truth").hidden = !found.truth;
  $("passed").replaceChildren(...found.passed_over.map((p) => {
    const item = el("li");
    item.append(el("b", `Version ${p.version}: ${p.status}`), el("p", p.reason),
      el("p", `In the made-up full year, ${p.truth}`, "small"));
    return item;
  }));
  $("command-box").hidden = !found.command;
  $("command").textContent = found.command || "";
  $("result").classList.toggle("none", !found.chosen);
  showRecord(found.record);
  $("result").hidden = false;
}

function showQuality() {
  const c = start.count;
  const body = $("quality-body");
  body.replaceChildren(
    el("p", `Five nights, 12 earlier versions and three ways of going back make ${c.cases} cases. ` +
      "The truth of each was found by scoring the whole made-up year, apart from the checker."),
    el("p", `MLflow loads and scores ${c.loads_without_error} of ${c.cases} without an error. ` +
      `Only ${c.loaded_and_scores_the_same} of those would give every patient the same risk as before.`),
    el("p", `The checker allows ${c.checker_allows}. It lets ${c.lets_through_wrongly} through wrongly and ` +
      `stops ${c.stops_without_need} that would in fact have scored the same (an expired approval, an incident mark or a file saved again).`),
    el("p", `All ${c.lets_through_wrongly} are one kind of miss: a very high heart-strain result, too rare to be ` +
      "among the stored examples. A larger stored set, measured on the same cases:"),
    table(["Records stored per version", "Let through wrongly", "Size per version", "Time per check"],
      start.sizes.map((s) => [String(s.size), String(s.lets_through_wrongly), `${s.kilobytes_per_version} kB`,
        `${s.milliseconds_per_check} ms`])),
    el("p", `A risk counts as the same within ${start.tolerance}. The same pieces give the same number up to ` +
      "rounding noise far below that; any real difference in what was computed lies far above it.", "small"));
}

function reset() {
  $("night").value = start.default_night;
  $("way").value = start.default_way;
  $("result").hidden = true;
  $("record").open = false;
  $("quality").open = false;
  showError("");
  tour(-1);
  window.scrollTo(0, 0);
}

const STEPS = [
  ["find", "Press “Find the way back”. One night is already chosen."],
  ["result", "Read the version that can return, then why each newer one cannot."],
  ["way", "Change “What goes back” and press the button again. The answer moves."],
  ["night", "Pick night 5 and press again. No version fits, and the page says what happens instead."],
];
let step = -1;

function tour(n) {
  document.querySelectorAll(".here").forEach((node) => node.classList.remove("here"));
  step = n < STEPS.length ? n : -1;
  $("tour").hidden = step < 0;
  if (step < 0) return;
  const [id, text] = STEPS[step];
  $("tour-text").textContent = `${step + 1} of ${STEPS.length}. ${text}`;
  $("tour-next").textContent = step === STEPS.length - 1 ? "Done" : "Next";
  const target = $(id);
  if (!target.hidden) {
    target.classList.add("here");
    target.scrollIntoView({ block: "nearest" });
  }
}

$("ask").addEventListener("submit", async (event) => {
  event.preventDefault();
  $("find").disabled = true;
  showError("");
  try {
    const reply = await fetch("/api/way-back", {
      method: "POST",
      headers: { "content-type": "application/json" },
      body: JSON.stringify({ night: $("night").value, way: $("way").value }),
    });
    if (!reply.ok) throw new Error();
    show(await reply.json());
    $("result").scrollIntoView({ behavior: "smooth" });
  } catch {
    $("result").hidden = true;
    showError("The answer could not be fetched. Press the button again.");
  } finally {
    $("find").disabled = false;
  }
});
$("reset").addEventListener("click", reset);
$("tour-start").addEventListener("click", () => tour(0));
$("tour-next").addEventListener("click", () => tour(step + 1));
$("tour-close").addEventListener("click", () => tour(-1));

fetch("/api/start").then((r) => r.json()).then((data) => {
  start = data;
  data.nights.forEach((n) => $("night").add(new Option(`Night ${n.number}: ${day(n.date)}`, n.id)));
  Object.entries(data.ways).forEach(([id, text]) => $("way").add(new Option(text, id)));
  $("run-note").textContent = "The checks were run with real MLflow and scikit-learn when this app was built; " +
    "the button shows that run. Nothing is deployed to a cloud.";
  showQuality();
  reset();
}).catch(() => showError("The page could not load its data. Reload to try again."));
