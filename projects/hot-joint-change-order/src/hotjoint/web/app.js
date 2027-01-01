const $ = (id) => document.getElementById(id);
let state, way = null, step = null;

function el(tag, attrs, ...kids) {
  const node = document.createElement(tag);
  for (const [k, v] of Object.entries(attrs || {})) {
    if (k.startsWith("on")) node.addEventListener(k.slice(2), v);
    else if (v !== false && v !== null) node.setAttribute(k, v === true ? "" : v);
  }
  node.append(...kids.flat(Infinity).filter((x) => x !== null && x !== false && x !== undefined));
  return node;
}
const table = (head, rows) => el("div", { class: "scroll" }, el("table", {},
  el("tr", {}, head.map((h) => el("th", {}, h))),
  rows.map((r) => el("tr", {}, r.map((c) => el("td", {}, c === null ? "" : c instanceof Node ? c : String(c)))))));
const money = (n) => "$" + Math.round(n).toLocaleString("en-US");

async function call(path, body) {
  $("error").hidden = true;
  try {
    const res = await fetch(path, body ? { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify(body) } : {});
    const data = await res.json();
    if (!res.ok) throw new Error(data.error);
    return data;
  } catch (err) {
    $("error").textContent = err.message || "The request did not get through. Try again.";
    $("error").hidden = false;
    $("error").scrollIntoView({ block: "center" });
    return null;
  }
}
async function act(path, body) {
  const data = await call(path, body);
  if (data) { state = data; render(); }
  return data;
}

const WASHER = { first: "First washer", second: "Second washer" };
const GROUPS = { customer: "At customers", ready: "Ready to ship", building: "Being built", kit: "Repaired with spare kits", may: "May have it, look first" };

function found(r) {
  const parts = [el("p", { class: "sentence" }, r.sentence)];
  if (r.may) parts.push(el("p", {}, r.may));
  if (r.by_date) parts.push(el("p", {}, el("b", {}, r.by_date)));
  const cell = (w, s) => { const g = r.groups.find((x) => x.washer === w && x.station === s); return g.checked ? `${g.hot} of ${g.checked} hot` : "none checked"; };
  parts.push(
    el("h3", {}, "Washer or tool? Most second washers went in at station 3, which has its own tightening tool."),
    table(["Checked cabinets", "Station 3", "Other stations"],
      ["first", "second"].map((w) => [WASHER[w], cell(w, "3"), cell(w, "other")])),
    el("p", {}, r.ruling),
    el("p", { class: "note" }, `${r.set_aside} heat readings taken below ${state.stated_load} % load were set aside as too little load to tell (this made-up product's own limit). ${r.mixed_checked} checked cabinets with both or unknown washers are left out of the four groups.`),
    el("details", {}, el("summary", { class: "note" }, "The exact test behind it"),
      el("p", { class: "note" }, "Fisher's exact test, two-sided. Under 0.05 counts as a real difference. " +
        [["washer_at_3", "Washers at station 3"], ["washer_elsewhere", "Washers elsewhere"], ["station_with_first", "Stations, first washer"], ["station_with_second", "Stations, second washer"]]
          .map(([k, n]) => `${n}: p = ${r.p_values[k] < 0.001 ? "under 0.001" : r.p_values[k].toFixed(3)}`).join(". ") + ".")));
  return el("section", { id: "found" }, parts);
}

function cabinets(r) {
  const groups = Object.keys(GROUPS).map((key) => {
    const list = r.cabinets.filter((c) => key === "kit" || key === "may" ? c.how === key : c.how === "built" && c.status === key);
    if (!list.length) return null;
    return [el("h3", {}, `${GROUPS[key]} (${list.length})`), el("div", { class: "chips" }, list.map((c) =>
      el("button", { class: c.how === "may" ? "may" : null, "aria-pressed": way?.serial === c.serial ? "true" : "false", onclick: async () => {
        const data = await call(`/api/cabinet?serial=${c.serial}`);
        if (data) { way = data; render(); $("way").scrollIntoView({ block: "nearest" }); }
      } }, c.serial)))];
  });
  return el("section", { id: "cabinets" }, el("h2", {}, "The cabinets. Press one to see how it got there."),
    way ? el("div", { id: "way" }, el("h3", {}, `How it reached ${way.serial}`),
      el("ol", { class: "way" }, way.steps.map((s) => el("li", {}, el("b", {}, s.title), s.text)))) : null,
    groups);
}

const CLASS = { "can be approved": "ok", refused: "refused", held: "held" };

function changeOrder() {
  const o = state.orders[state.repair];
  const choices = el("div", { class: "choices", id: "choices" }, Object.values(state.orders).map((d) =>
    el("button", { class: "choice", "data-repair": d.repair, "aria-pressed": d.repair === state.repair ? "true" : "false",
      onclick: () => act("/api/repair", { repair: d.repair }) },
      el("b", {}, d.title), el("span", {}, `${money(d.cost)}, ${d.weeks} weeks`),
      el("span", { class: CLASS[d.state] }, d.approval_line))));
  const signed = state.approved.some((a) => a.repair === o.repair);
  let sign = null;
  if (o.state === "can be approved" && !signed) {
    sign = el("form", { class: "sign", onsubmit: (e) => {
      e.preventDefault();
      act("/api/approve", { repair: o.repair, name: $("name").value, role: $("role").value, part: o.new_part, tightening: o.tightening });
    } },
      el("label", {}, "Your name", el("input", { id: "name", maxlength: "60", required: true, autocomplete: "off" })),
      el("label", {}, "Your role", el("select", { id: "role" }, state.roles.map((x) => el("option", {}, x)))),
      el("button", { class: "main" }, "Approve this order"));
  } else if (signed) {
    sign = el("p", {}, "You have approved this order. It is frozen below.");
  } else {
    sign = el("p", { class: CLASS[o.state] }, "No approval button: " + o.approval_line.replace("Approval: ", ""));
  }
  return el("section", { id: "order" },
    el("h2", {}, "The repair: choose one"), choices,
    el("h2", { style: "margin-top:1em" }, `Change order, draft: ${o.title}`),
    el("p", { class: "verdict " + CLASS[o.state], id: "verdict" }, o.reason),
    o.trade_off ? el("p", {}, o.trade_off) : null,
    el("details", {}, el("summary", {}, "The safety file of this cabinet (made up)"),
      table(["Line", "Subject", "Value"], state.result.safety_file.map((x) => [x.Line, x.Subject, x.Value]))),
    el("h3", {}, "Root cause: what fails and why"),
    el("p", {}, `${o.cause} ${state.result.ruling}`),
    el("h3", {}, "Corrective action: parts list, per cabinet"),
    table(["Old line", "New line", "Quantity", "Effective serial number"], o.lines.map((l) => [l.old, l.new, l.quantity, l.effective_serial])),
    el("h3", {}, "Containment: stock, cabinets being built, finished and at customers"),
    table(["Where", "Cabinets", "What happens"], o.fates.map((f) => [f.where, f.count, f.what])),
    el("p", {}, "Site work: power off, by a qualified person. The safety lab is asked before the first visit whether a repaired cabinet keeps its mark."),
    el("h3", {}, "Cost and time"),
    table(["Cost line (made-up prices)", "Quantity", "Each", "Total"],
      [...o.cost_lines.map((l) => [l.what, l.quantity, "$" + l.each.toLocaleString("en-US", { minimumFractionDigits: 2 }), money(l.total)]), ["All", null, null, money(o.cost)]]),
    el("p", {}, `${o.weeks} weeks: ${o.weeks_text}.`),
    el("h3", {}, "Verification: 200 warm and cold rounds on the bench"),
    el("p", {}, "Pass limit, set before the results: resistance may rise at most 10 % after 200 rounds, on every joint."),
    o.test ? [table(["After rounds", "Joints", "Worst rise", "Over the limit"], o.test.table.map((t) => [t.rounds, t.joints, t.worst + " %", t.over])),
      el("p", { class: o.test.passed ? "ok" : "refused" }, o.test.passed ? "Passed." : "Failed.")]
      : el("p", { class: "held" }, "No test record for this washer."),
    el("p", { class: "note" }, "Made-up bench record. First washer at 55 foot-pounds holds, second washer at 55 gets worse, second washer at 70 gets worse later."),
    el("h3", {}, "Approval"), el("p", {}, "The code drafts. A person decides. Nothing is sent to anybody."), sign,
    state.approved.map((a) => el("div", { class: "approved" },
      el("h3", {}, `Approved: ${a.number}, ${a.order.title}`),
      el("p", {}, `${a.name}, ${a.role}, ${a.date}. ${money(a.order.cost)}, ${a.order.weeks} weeks.`),
      el("p", { class: "finger" }, `Fingerprint ${a.fingerprint}`),
      el("p", {}, el("a", { href: `/order/${a.number}.csv` }, "Download parts list (CSV)"), " · ",
        el("a", { href: `/order/${a.number}/print` }, "One-page print")))));
}

function notYet(r) {
  return el("section", { id: "order" }, el("h2", {}, "No change order yet"),
    el("p", {}, "The cause is not shown, so nothing is drafted. Check these five next; they fill the empty group:"),
    table(["Cabinet", "Washer", "Station", "Where"], r.next_checks.map((c) => [el("span", { class: "nowrap" }, c.serial), WASHER[c.washer], c.station, c.status])));
}

function practiceLine(p) {
  return el("section", {}, el("h2", {}, "How often is this right?"),
    el("p", { id: "count" }, `${p.cases} made-up practice cases with a hidden cause: right cause ${p.right}, wrong cause ${p.wrong}, cannot tell yet ${p.cannot}. The trace list held every truly affected cabinet in ${p.complete} of the ${p.lists} cases that got a list.`),
    el("p", { class: "note" }, `${p.unanswerable} of the cases were built so the records cannot tell; ${p.unanswerable_named} of those were answered "cannot tell yet".`));
}

function render() {
  const select = $("report");
  if (!select.options.length) {
    for (const r of state.reports) select.append(el("option", { value: r.id }, `${r.number}: ${r.serial}, one joint ${r.above} °C too hot`));
    $("total").textContent = state.reports[0].cabinets;
  }
  const r = state.result;
  if (r) select.value = r.report;
  $("out").replaceChildren();
  if (r) {
    $("out").append(found(r));
    if (r.verdict === "washer") $("out").append(cabinets(r), changeOrder());
    else $("out").append(notYet(r));
    $("out").append(practiceLine(state.practice));
  }
  tour();
}

const TOUR = [
  ["#follow", "Step 1 of 4: press Follow this failure, with report 1 chosen."],
  ["#cabinets", "Step 2 of 4: press any cabinet to see how the washer got there."],
  ["#choices", "Step 3 of 4: choose Keep the washer, tighten harder. See why it is refused."],
  ["#order .sign", "Step 4 of 4: choose the first washer again, type a name and approve."],
];
function tour() {
  document.querySelectorAll(".lit").forEach((n) => n.classList.remove("lit"));
  $("tour").hidden = step === null;
  if (step === null) return;
  const [target, text] = TOUR[step];
  const node = document.querySelector(target) || (step === 3 ? document.querySelector("#order") : null);
  const last = step === TOUR.length - 1;
  $("tour-text").textContent = node ? text : "Report 1 has to be followed first: choose it and press Follow this failure.";
  $("tour-next").textContent = last ? "Finish the tour" : "Next";
  $("tour-next").disabled = !node;
  node?.classList.add("lit");
}
function go(to) {
  step = to;
  tour();
  document.querySelector(".lit")?.scrollIntoView({ block: "start", behavior: "smooth" });
}
$("tour-start").onclick = () => { $("report").value = "main"; go(0); };
$("tour-next").onclick = () => go(step === TOUR.length - 1 ? null : step + 1);
$("tour-close").onclick = () => go(null);
$("follow").onclick = async () => {
  way = null;
  if (await act("/api/follow", { report: $("report").value })) $("found").scrollIntoView({ behavior: "smooth" });
};
$("reset").onclick = async () => {
  way = null; step = null;
  if (await act("/api/reset", {})) { $("report").value = "main"; window.scrollTo(0, 0); }
};
act("/api/state");
