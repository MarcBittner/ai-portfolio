const $ = (s) => document.querySelector(s);
const state = { decisions: {}, rules: {}, extra_csv: "" };
const open = new Set();
let data = null;

function el(tag, attrs = {}, ...kids) {
  const node = document.createElement(tag);
  for (const [k, v] of Object.entries(attrs)) {
    if (k.startsWith("on")) node.addEventListener(k.slice(2), v);
    else node.setAttribute(k, v);
  }
  node.append(...kids.filter((k) => k !== null && k !== undefined));
  return node;
}
const money = (v) => "$" + Math.round(v).toLocaleString("en-US");

async function run() {
  $("#summary").textContent = "Working…";
  try {
    const res = await fetch("/api/run", { method: "POST", headers: { "content-type": "application/json" }, body: JSON.stringify(state) });
    if (!res.ok) throw new Error("The run was refused. Check the rule values, then press Start over.");
    data = await res.json();
  } catch (err) {
    $("#summary").textContent = err.message;
    return;
  }
  draw();
}

function record(r, label) {
  const figures = r.orders !== null ? `${r.orders.toLocaleString("en-US")} orders × ${money(r.avg_price)}`
    : r.reported !== null ? `reported ${money(r.reported)}` : "licence only, no figures";
  return el("div", { class: "rec" },
    el("b", {}, `${r.id} · ${r.name}`),
    el("div", {}, [r.person, r.address, r.phone, r.domain].filter(Boolean).join(" · ") || "no contact details"),
    el("div", { class: "muted" }, `${label[r.source]}, line ${r.line} · ${figures}`));
}

function note(c) {
  return [`Finding: ${c.name} (${data.year})`, ...c.signals.map((s) => `- ${s.signal} [${s.cites.join(", ")}]`),
    "", "What the data supports:", ...c.supports.map((s) => "- " + s), "",
    "What it cannot support:", ...c.limits.map((s) => "- " + s), "", "Source rows:",
    ...c.records.map((r) => `- ${r.id} ${r.name}, line ${r.line} of ${r.source}`)].join("\n");
}

function drawCases(label) {
  const cards = data.cases.map((c) => {
    const key = c.records[0].id;
    const body = el("div", {});
    if (open.has(key)) {
      const out = el("pre", { hidden: "" });
      body.append(
        el("h3", {}, "Why it was raised"),
        el("ul", {}, ...c.signals.map((s) => el("li", {}, `${s.signal} (${s.cites.join(", ")})`))),
        el("h3", {}, "What the data supports"), el("ul", {}, ...c.supports.map((s) => el("li", {}, s))),
        el("h3", {}, "What it cannot support"), el("ul", {}, ...c.limits.map((s) => el("li", {}, s))),
        el("h3", {}, "Source rows"), ...c.records.map((r) => record(r, label)),
        el("div", { class: "row" }, el("button", { onclick: () => { out.textContent = note(c); out.hidden = false; } }, "Write the finding note")),
        out);
    }
    return el("div", { class: "card case" },
      el("div", { class: "head" }, el("h3", {}, c.name), el("span", { class: "tag" }, `priority ${c.score}`)),
      el("div", {}, c.registered ? `Seen ${money(c.observed)} · reported ${money(c.reported)}` : `Seen ${money(c.observed)} · no registration matched`),
      c.waiting.length ? el("span", { class: "tag warn" }, "a match is waiting for you") : null,
      el("div", { class: "row" }, el("button", { onclick: () => { open.has(key) ? open.delete(key) : open.add(key); draw(); } },
        open.has(key) ? "Close the finding" : "Open the finding")),
      body);
  });
  $("#cases").replaceChildren(...(cards.length ? cards : [el("p", {}, "No case under these rules.")]));
}

function decide(key, value) {
  if (value) state.decisions[key] = value;
  else delete state.decisions[key];
  run();
}

function drawMatches(label) {
  $("#matches").replaceChildren(el("p", { class: "muted" }, "Records from different files that may be one business. The unsure ones come first."),
    ...data.pairs.map((p) => el("div", { class: "card pair", "data-key": p.key },
      el("div", { class: "head" }, el("h3", {}, `score ${p.score}`), el("span", { class: p.status === "needs a person" ? "tag warn" : "tag" }, p.status)),
      el("div", { class: "muted" }, p.reasons.map((r) => `${r.why} +${r.points}`).join(", ")),
      el("div", { class: "two" }, record(p.left, label), record(p.right, label)),
      el("div", { class: "row" },
        el("button", { onclick: () => decide(p.key, "same") }, "Same business"),
        el("button", { onclick: () => decide(p.key, "different") }, "Not the same"),
        state.decisions[p.key] ? el("button", { onclick: () => decide(p.key, null) }, "Undo") : null))));
}

function draw() {
  const label = Object.fromEntries(data.sources.map((s) => [s.source, s.label]));
  const waiting = data.pairs.filter((p) => p.status === "needs a person").length;
  $("#summary").textContent = `${data.records} records → ${data.entities} businesses · ${data.cases.length} cases · ${waiting} ${waiting === 1 ? "match needs" : "matches need"} a person · ${data.rejected.length} rows rejected`;
  drawCases(label);
  drawMatches(label);
  $("#source-list").replaceChildren(
    ...data.sources.map((s) => el("div", { class: "card" }, el("h3", {}, s.label), el("div", {}, `${s.loaded} rows loaded, ${s.rejected} rejected`))),
    el("h2", {}, "Rejected rows"),
    el("ul", {}, ...data.rejected.map((r) => el("li", {}, `${label[r.source]} line ${r.line} (${r.id || "no id"}): ${r.reason}`))));
  for (const [k, v] of Object.entries(data.rules)) $(`#rule-form [name=${k}]`).value = v;
  $("#sql").replaceChildren(el("h2", {}, "The SQL behind it"),
    ...Object.entries(data.sql).flatMap(([name, q]) => [el("h3", {}, name), el("pre", {}, q)]));
}

function show(tab) {
  for (const b of document.querySelectorAll("#tabs button")) b.classList.toggle("on", b.dataset.tab === tab);
  for (const s of document.querySelectorAll("main section")) s.hidden = s.id !== tab;
  window.scrollTo(0, 0);
}
for (const b of document.querySelectorAll("#tabs button")) b.addEventListener("click", () => show(b.dataset.tab));

$("#rule-form").addEventListener("submit", (e) => {
  e.preventDefault();
  state.rules = Object.fromEntries([...new FormData(e.target)].filter(([, v]) => v !== "").map(([k, v]) => [k, Number(v)]));
  run();
});
$("#example").addEventListener("click", () => {
  $("#extra").value = "M-20,Lantern Noodles,,418 Lantern Street,555-207-3000,,800,30\nM-21,Pop Up Stall,,,,,many,12";
});
$("#add").addEventListener("click", () => { state.extra_csv = $("#extra").value; run(); });
$("#reset").addEventListener("click", () => {
  Object.assign(state, { decisions: {}, rules: {}, extra_csv: "" });
  open.clear();
  $("#extra").value = "";
  run();
});

const steps = [
  ["cases", "Four files that do not share an ID were joined. Each card is a business whose sales do not fit what the tax registry says. Open one to see its source rows and what they cannot prove."],
  ["matches", "The rules join clear matches alone. The unsure ones wait here. Try Fernhill: press Same business, and a false case disappears from Cases."],
  ["matches", "Saltbox Kitchen and Saltbox Mobile Catering share a street address. Say they are one business, and the two cases become one."],
  ["sources", "Outside data is imperfect. Bad rows are rejected with a reason. You can add rows of your own and watch them get matched."],
  ["rules", "Each agency draws its lines differently. Change them here and run again. The SQL that picks candidate pairs is below."],
];
let step = 0;
function tour(i) {
  step = i;
  $("#tour").hidden = false;
  show(steps[i][0]);
  $("#tour-text").textContent = steps[i][1];
  $("#tour-count").textContent = `${i + 1} of ${steps.length}`;
  $("#tour-next").textContent = i === steps.length - 1 ? "Done" : "Next";
}
$("#tour-start").addEventListener("click", () => tour(0));
$("#tour-end").addEventListener("click", () => { $("#tour").hidden = true; });
$("#tour-next").addEventListener("click", () => {
  if (step === steps.length - 1) { $("#tour").hidden = true; show("cases"); } else tour(step + 1);
});
run();
