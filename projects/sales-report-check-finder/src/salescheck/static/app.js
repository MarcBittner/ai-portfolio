const $ = (id) => document.getElementById(id);
const usd = (c) => (c / 100).toLocaleString("en-US", { style: "currency", currency: "USD" });
const signed = (c) => (c < 0 ? "\u2212" : "+") + usd(Math.abs(c));
const el = (tag, props = {}, ...kids) => {
  const node = Object.assign(document.createElement(tag), props);
  node.append(...kids);
  return node;
};
const plural = (n, word) => `${n.toLocaleString("en-US")} ${word}${n === 1 ? "" : "s"}`;

let result = null;
let keep = null; // null: the server's default, every check that never rang on a clean day
let tourStep = 0;

const TOUR = [
  "Step 1 of 4. Press \u201cFind the checks for November\u201d.",
  "Step 2 of 4. Compare the totals. Each caught error shows what it moved.",
  "Step 3 of 4. Untick \u201cKeep\u201d on the check about a product\u2019s price.",
  "Step 4 of 4. Press \u201cRun the checks again\u201d. The pesos are back in the total.",
];

function showTour() {
  $("tour").hidden = !tourStep;
  if (tourStep) {
    $("tour-text").textContent = TOUR[tourStep - 1];
    $("tour-next").textContent = tourStep === TOUR.length ? "Close" : "Next";
  }
  $("dock").hidden = !result && !tourStep;
}

async function run() {
  $("go").disabled = true;
  $("error").hidden = true;
  try {
    const response = await fetch("/api/run", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ keep }),
    });
    if (!response.ok) throw new Error();
    result = await response.json();
    keep = result.checks.filter((c) => c.kept).map((c) => c.id);
    render();
    $("results").scrollIntoView();
    if (tourStep === 1) tourStep = 2;
    showTour();
  } catch {
    $("error").textContent = "The checks could not be run. Press the button to try again.";
    $("error").hidden = false;
  } finally {
    $("go").disabled = false;
  }
}

function total(title, cents, cls, foot) {
  return el("div", { className: cls }, title, el("b", { textContent: usd(cents) }), el("small", { textContent: foot }));
}

function render() {
  const r = result.report;
  const right = r.after_cents === r.true_cents;
  $("totals").replaceChildren(
    total("As sent", r.before_cents, "off", "with all three errors"),
    total("With the kept checks", r.after_cents, right ? "match" : "off",
      right ? "equals what the tills sold" : `${signed(r.after_cents - r.true_cents)} from what the tills sold`),
    total("What the tills really sold", r.true_cents, "", "known because we made the data"),
  );
  $("errors").replaceChildren(...r.errors.map((e) =>
    el("li", { className: e.caught ? "" : "in" },
      el("b", { textContent: `${e.name}: moved the report by ${signed(e.moved_cents)}` }),
      el("br"),
      e.caught ? `Caught by: ${e.by}` : "Still in the report: no kept check catches it.")));
  $("checks").replaceChildren(...result.checks.map(card));
  $("results").hidden = false;
  $("reset").hidden = false;
  $("stale").hidden = true;
  $("go").textContent = "Run the checks again";
  $("dock-slot").append($("stale"), $("go"));
}

function badge(c) {
  if (c.useless) return ["useless", `Useless: rang on ${c.false_alarm_days} of ${c.clean_days} clean days`];
  if (c.caught) {
    return c.kept ? ["caught", `Caught: ${c.caught}`] : ["missed", `Dropped: \u201c${c.caught}\u201d stays in`];
  }
  return ["quiet", c.flagged ? `Rang on ${plural(c.flagged, "day")}` : "No alarm in November"];
}

function card(c) {
  const box = el("input", { type: "checkbox", checked: c.kept });
  box.addEventListener("change", () => {
    keep = box.checked ? [...keep, c.id] : keep.filter((id) => id !== c.id);
    $("stale").hidden = false;
    $("dock").hidden = false;
    if (tourStep === 3 && c.id === "price" && !box.checked) { tourStep = 4; showTour(); }
  });
  const [cls, text] = badge(c);
  const node = el("article", { id: `check-${c.id}`, className: c.useless ? "useless" : "" },
    el("div", { className: "head" },
      el("label", { className: "keep" }, box, "Keep"),
      el("span", { className: `badge ${cls}`, textContent: text })),
    el("h3", { textContent: c.sentence }),
    el("p", {}, el("b", { textContent: "Learned: " }), c.learned),
    el("p", {}, el("b", { textContent: "False alarms on clean days: " }),
      `${c.false_alarm_days} of ${c.clean_days}`),
  );
  if (c.flagged) {
    const unit = c.id === "lines" || c.id === "takings" ? "day" : c.id === "quiet" ? "store-day" : "row";
    const more = c.flagged - c.examples.length;
    node.append(
      el("p", {}, el("b", { textContent: "Flagged in November: " }), plural(c.flagged, unit)),
      el("ul", {}, ...c.examples.map((x) => el("li", { textContent: x })),
        ...(more > 0 ? [el("li", { textContent: `and ${more.toLocaleString("en-US")} more` })] : [])),
    );
  }
  if (c.useless) {
    node.append(el("p", { className: "note", textContent:
      "Not kept at first: it rings on clean days too, so its alarm cannot be trusted. It also points at whole days, not rows, so keeping it changes no total."
      + (c.sale_day_alarms ? ` It also rang on ${plural(c.sale_day_alarms, "holiday sale day")} in November.` : "") }));
  }
  if (c.series) node.append(...chart(c));
  node.append(el("details", {}, el("summary", { textContent: "Show the query" }),
    el("div", { className: "box" }, el("pre", { textContent: c.query }))));
  return node;
}

function chart(c) {
  const { days, lowest, highest } = c.series;
  const top = Math.max(highest, ...days.map((d) => d.lines)) * 1.05;
  const W = 910, H = 150, step = W / days.length;
  const y = (v) => H - (v / top) * (H - 8);
  const ns = "http://www.w3.org/2000/svg";
  const shape = (tag, attrs) => {
    const n = document.createElementNS(ns, tag);
    for (const [k, v] of Object.entries(attrs)) n.setAttribute(k, v);
    return n;
  };
  const svg = shape("svg", { viewBox: `0 0 ${W} ${H}`, role: "img",
    "aria-label": "Sale lines per day, September to November, against the learned range" });
  svg.append(shape("rect", { x: 0, y: y(highest), width: W, height: y(lowest) - y(highest), fill: "#dbe8fb" }));
  days.forEach((d, i) => svg.append(shape("rect", { x: i * step + 1, y: y(d.lines), width: step - 2,
    height: y(0) - y(d.lines), fill: d.sale ? "#d97706" : "#5b6b7d" })));
  const sale = c.sale_day_alarms ? `rang on ${plural(c.sale_day_alarms, "sale day")}` : "no alarm";
  const months = el("div", { className: "months" },
    ...["September", "October", "November"].map((m) => el("span", { textContent: m })));
  return [svg, months, el("p", { className: "note", textContent:
    `Sale lines per day. Blue band: the learned range. Orange: holiday sale days, a real jump. November\u2019s sale: ${sale}.` })];
}

$("go").addEventListener("click", run);
$("reset").addEventListener("click", () => location.assign("/"));
$("tour-start").addEventListener("click", () => { tourStep = result ? 2 : 1; showTour(); });
$("tour-next").addEventListener("click", () => {
  tourStep = tourStep === TOUR.length ? 0 : tourStep + 1;
  // Steps after the first need results on screen.
  if (tourStep === 2 && !result) run();
  showTour();
  if (tourStep === 3) document.querySelector("#check-price").scrollIntoView();
});

fetch("/api/data").then((r) => r.json()).then((d) => {
  $("rows").textContent = d.rows.toLocaleString("en-US");
  $("sent").textContent = usd(d.november_cents);
});
