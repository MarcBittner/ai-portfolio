const $ = (id) => document.getElementById(id);
const SAVED = "tieout-state";

function el(tag, props = {}, ...children) {
  const node = document.createElement(tag);
  for (const [name, value] of Object.entries(props)) {
    if (name === "class") node.className = value;
    else if (name.startsWith("on")) node.addEventListener(name.slice(2), value);
    else if (name === "style") Object.assign(node.style, value);
    else if (value !== undefined && value !== false) node.setAttribute(name, value === true ? "" : value);
  }
  node.append(...children.flat().filter((c) => c !== null && c !== undefined));
  return node;
}

const signed = (n) => (n > 0 ? `+${n}` : n < 0 ? `\u2212${-n}` : "0");
const pct = (t) => (t.rate === null ? "none" : `${t.rate.toFixed(1)}%`);
const stays = (n) => `${n} ${n === 1 ? "stay" : "stays"}`;

async function send(path, body) {
  let reply;
  try {
    reply = await fetch(path, body && {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(body),
      signal: AbortSignal.timeout(45000),
    });
  } catch {
    throw new Error("The server did not answer. Wait a few seconds and try again.");
  }
  const data = await reply.json().catch(() => ({ detail: `The server answered ${reply.status}.` }));
  if (!reply.ok) throw new Error(data.detail);
  return data;
}

let sample;
let result = null;
let repairs = [];
let openCause = null;
let openRow = 0;
let showAll = false;
let turn = 0;

// A second press while the first is still running does nothing.
function once(action) {
  let working = false;
  return async (...args) => {
    if (working) return;
    working = true;
    document.body.classList.add("busy");
    try { await action(...args); } finally {
      working = false;
      document.body.classList.remove("busy");
    }
  };
}

const question = () => ({
  sql: $("sql").value,
  month: $("month").value,
  window_days: Number($("window").value),
  planned_count: $("planned").value === "yes",
  repairs,
});

function save() {
  try {
    sessionStorage.setItem(SAVED, JSON.stringify({ ...question(), goal: $("goal").value }));
  } catch { /* Storage can be switched off. The page works without it. */ }
}

function fail(error) {
  $("error").textContent = error ? error.message : "";
  $("error").hidden = !error;
  if (error) $("error").scrollIntoView({ block: "nearest" });
}

async function run() {
  const mine = ++turn;
  save();
  fail(null);
  $("files").hidden = true;
  $("main").classList.add("busy");
  try {
    const answer = await send("/api/reconcile", question());
    if (mine !== turn) return;
    result = answer;
    $("dirty").hidden = true;
    if (!result.causes.some((c) => c.id === openCause)) openCause = null;
    openRow = 0;
    showAll = false;
    draw();
  } catch (error) {
    if (mine !== turn) return;
    result = null;
    draw();
    fail(error);
  } finally {
    if (mine === turn) $("main").classList.remove("busy");
  }
}

const fixSql = once(async (causes) => {
  try {
    const answer = await send("/api/fix", { ...question(), causes });
    $("sql").value = answer.sql;
    await run();
    $("verdict").scrollIntoView({ block: "nearest" });
  } catch (error) {
    fail(error);
  }
});

async function repair(step) {
  if (!repairs.includes(step)) repairs = [...repairs, step];
  await run();
  $("verdict").scrollIntoView({ block: "nearest" });
}

const releaseReport = once(async () => {
  // The banner must speak about the same SQL as the files.
  if (!$("dirty").hidden) await run();
  if (!result) return;
  fail(null);
  try {
    const mine = turn;
    const answer = await send("/api/release", question());
    if (mine === turn) drawFiles(answer);
  } catch (error) {
    const known = result && error.message.endsWith(result.verdict.text);
    fail(known ? new Error("No release files were made. The reason is below.") : error);
  }
});

function drawFiles(answer) {
  const links = answer.files.map((f) =>
    el("button", {
      onclick: () => {
        const url = URL.createObjectURL(new Blob([f.text], { type: "text/plain" }));
        el("a", { href: url, download: f.name }).click();
        setTimeout(() => URL.revokeObjectURL(url), 1000);
      },
    }, `Download ${f.label}`));
  $("files").replaceChildren(
    el("h2", {}, "Release files"),
    el("p", { class: "note" }, `Download them and publish them yourself. Nothing is sent to Snowflake or Tableau from here. View fingerprint: ${answer.fingerprint}, also written in the tie-out record.`),
    el("div", { class: "actions" }, links),
    ...answer.files.filter((f) => !f.name.endsWith(".csv")).map((f) =>
      el("details", {}, el("summary", {}, f.name), el("pre", {}, f.text))),
  );
  $("files").hidden = false;
  $("verdict").querySelector(".next").textContent = "The release files are below.";
  $("files").scrollIntoView({ block: "nearest" });
}

const HEADLINE = { blocked: "Do not publish", too_early: "Too early to publish", ready: "Safe to publish" };

function nextStep() {
  const { status } = result.verdict;
  if (status === "ready") return "Next: press Create release files.";
  if (status === "too_early") return "Next: wait until that day, or choose a shorter return window.";
  const fixable = result.causes.find((c) => c.patch);
  if (fixable) return `Next: open the reason \u201c${fixable.title}\u201d below to see its stays, or press its Fix in SQL.`;
  const load = result.causes.find((c) => c.repair);
  const byHand = result.causes.find((c) => !c.repair);
  if (byHand) return `Next: open the reason \u201c${byHand.title}\u201d below and change the report SQL by hand.`;
  return `Next: the report SQL is right now. What is left is the nightly load. Press ${load.repair === "replay" ? "Replay missed load" : "Remove deleted stays"}.`;
}

function drawVerdict() {
  const box = $("verdict");
  if (!result) {
    box.className = "verdict blocked";
    box.replaceChildren(el("div", { class: "say" }, el("strong", {}, "No comparison"), "The report did not run. The reason is above."));
    return;
  }
  const { report, clarity, verdict } = result;
  const figure = (name, t) =>
    el("div", { class: "figure" }, el("span", {}, name), el("b", {}, pct(t)), el("span", {}, `${t.num} of ${t.den} discharges`));
  box.className = `verdict ${verdict.status}`;
  box.replaceChildren(
    figure("Tableau dashboard", report),
    figure("Epic Clarity", clarity),
    el("div", { class: "say" }, el("strong", {}, HEADLINE[verdict.status]), verdict.text, el("p", { class: "next" }, nextStep())),
    el("button", { class: verdict.status === "ready" ? "primary" : "", onclick: releaseReport }, "Create release files"),
  );
}

function actionFor(c) {
  if (c.repair === "replay") return el("button", { onclick: () => repair("replay") }, "Replay missed load");
  if (c.repair === "purge") return el("button", { onclick: () => repair("purge") }, "Remove deleted stays");
  if (c.patch) return el("button", { onclick: () => fixSql([c.id]) }, "Fix in SQL");
  return el("span", { class: "note" }, "Change by hand");
}

function drawCauses() {
  const rows = result.causes.map((c) =>
    el("tr", { class: c.id === openCause ? "open" : "" },
      el("td", { class: "full" }, el("button", {
        class: "link",
        "aria-expanded": String(c.id === openCause),
        onclick: () => {
          openCause = openCause === c.id ? null : c.id;
          openRow = 0;
          showAll = false;
          draw();
          if (openCause) $("detail").scrollIntoView({ block: "start" });
        },
      }, c.title)),
      el("td", {}, el("span", { class: `tag ${c.repair ? "load" : ""}` }, c.owner)),
      el("td", { class: "n", "data-l": "Stays" }, String(c.stays)),
      el("td", { class: "n", "data-l": "Discharges" }, signed(c.den)),
      el("td", { class: "n", "data-l": "Returned" }, signed(c.num)),
      el("td", { class: "n", "data-l": "Rate after" }, pct(c.after)),
      el("td", { class: "full" }, actionFor(c))));
  const sum = (name, t) =>
    el("tr", { class: "sum" }, el("td", { colspan: 3, class: "full" }, name), el("td", { class: "n", "data-l": "Discharges" }, String(t.den)),
      el("td", { class: "n", "data-l": "Returned" }, String(t.num)), el("td", { class: "n", "data-l": "Rate" }, pct(t)), el("td"));
  $("causes").replaceChildren(
    el("thead", {}, el("tr", {}, ["Reason", "Fixed in", "Stays", "Discharges", "Returned", "Rate after", ""].map((t, i) =>
      el("th", { class: i > 1 && i < 6 ? "n" : "" }, t)))),
    el("tbody", {}, sum("Tableau dashboard", result.report), rows, sum("Epic Clarity", result.clarity)));
  const done = { replay: "missed load replayed", purge: "deleted stays removed" };
  const ran = result.repairs.length ? ` Load repairs run: ${result.repairs.map((r) => done[r]).join(", ")}.` : "";
  $("causes-note").textContent = (rows.length
    ? "Open a reason to see its stays. A stay with two faults is listed under one and shows the other once that is fixed."
    : "Every stay is in both, once, with the same unit and the same flag.") + ran;
  const patchable = result.causes.filter((c) => c.patch).map((c) => c.id);
  $("fix-all").hidden = patchable.length < 2;
  $("fix-all").textContent = `Fix all ${patchable.length} in SQL`;
  $("fix-all").onclick = () => fixSql(patchable);
}

function closeDetail() {
  openCause = null;
  draw();
  $("h-causes").scrollIntoView({ block: "nearest" });
}

function drawDetail() {
  const c = result.causes.find((x) => x.id === openCause);
  $("detail").hidden = !c;
  if (!c) return;
  const shown = showAll ? c.rows : c.rows.slice(0, 6);
  const effect = (r) => [r.den && `${signed(r.den)} discharge`, r.num && `${signed(r.num)} returned`].filter(Boolean).join(", ") || "unit only";
  const picked = shown[openRow] || shown[0];
  $("detail").replaceChildren(
    el("div", { class: "head" }, el("h2", {}, `${c.title}: ${stays(c.stays)}`),
      el("div", { class: "actions" }, actionFor(c), el("button", { onclick: closeDetail }, "Close"))),
    el("p", {}, c.what),
    el("p", {}, el("b", {}, "Fix: "), c.fix),
    el("div", { class: "scroll" }, el("table", { class: "stack" },
      el("thead", {}, el("tr", {}, ["PAT_ENC_CSN_ID", "Unit", "Correction", "Evidence"].map((t) => el("th", {}, t)))),
      el("tbody", {}, shown.map((r, i) =>
        el("tr", { class: r === picked ? "open" : "" },
          el("td", {}, el("button", { class: "link", onclick: () => { openRow = i; drawDetail(); } }, String(r.csn))),
          el("td", { class: "nowrap" }, r.unit), el("td", { class: "nowrap" }, effect(r)), el("td", { class: "why full" }, r.why)))))),
    c.rows.length > 6 ? el("div", { class: "actions" }, el("button", { onclick: () => { showAll = !showAll; openRow = 0; drawDetail(); } }, showAll ? "Show fewer" : `Show all ${c.rows.length} rows`)) : "",
    el("div", { class: "cols even" },
      el("div", {}, el("h3", {}, `${picked.compared === picked.csn ? "Encounter" : "Return encounter"} ${picked.compared} on both sides`),
        el("div", { class: "scroll" }, el("table", { class: "stack" },
          el("thead", {}, el("tr", {}, ["Column", "Clarity", "Warehouse"].map((t) => el("th", {}, t)))),
          el("tbody", {}, picked.fields.map((f) => el("tr", {}, el("td", { class: "full" }, f.field), el("td", { class: "nowrap", "data-l": "Clarity" }, f.clarity),
            el("td", { class: `nowrap ${f.differs ? "wrong" : ""}`, "data-l": "Warehouse" }, f.warehouse, f.differs ? " \u2260" : ""))))))),
      el("div", {}, el("h3", {}, c.patch ? "Change in the report SQL" : "Where the fix goes"),
        c.patch
          ? c.patch.flatMap((p) => [el("pre", { class: "before" }, p.before), p.after ? el("pre", { class: "after" }, p.after) : el("p", { class: "note" }, "Remove this line.")])
          : el("p", {}, c.repair ? "In the load, not in the report. Report SQL cannot see that the warehouse is wrong." : "Your SQL is written differently from the sample, so there is no ready change. Follow the fix above."))),
  );
}

function drawUnits() {
  const goal = Number($("goal").value);
  const known = $("goal").value !== "" && goal >= 0 && goal <= 100;
  const top = Math.max(goal, 5, ...result.units.flatMap((u) => [u.report.rate || 0, u.clarity.rate || 0])) * 1.08;
  const at = (v) => `${(100 * v) / top}%`;
  let flipped = 0;
  const rows = result.units.map(({ unit, report, clarity }) => {
    const [t, c] = [report.rate, clarity.rate];
    const both = t !== null && c !== null;
    const flip = known && both && t > goal !== c > goal;
    if (flip) flipped += 1;
    const same = report.num === clarity.num && report.den === clarity.den;
    const verdict = flip ? `${c > goal ? "Really over goal" : "Really within goal"}` : same ? "Ties" : "Off";
    const strip = el("div", { class: "strip", title: `Tableau ${pct(report)}, Clarity ${pct(clarity)}` },
      el("i", { class: "rail" }),
      both ? el("i", { class: "gap", style: { left: at(Math.min(t, c)), width: at(Math.abs(t - c)) } }) : null,
      known ? el("i", { class: "goal", style: { left: at(goal) } }) : null,
      t !== null ? el("i", { class: "t", style: { left: at(t) } }) : null,
      c !== null ? el("i", { class: "c", style: { left: at(c) } }) : null);
    return el("tr", {}, el("td", { class: "full" }, unit), el("td", { class: "n", "data-l": "Tableau" }, pct(report)), el("td", { class: "n", "data-l": "Clarity" }, pct(clarity)), el("td", {}, strip),
      el("td", { class: flip ? "wrong" : same ? "right" : "" }, verdict));
  });
  $("units").replaceChildren(
    el("thead", {}, el("tr", {}, ["Unit", "Tableau", "Clarity", "", "Check"].map((t, i) => el("th", { class: i === 1 || i === 2 ? "n" : "" }, t)))),
    el("tbody", {}, rows));
  $("units-note").textContent = !known ? "Enter a goal between 0 and 100."
    : flipped ? `${flipped} ${flipped === 1 ? "unit is" : "units are"} shown on the wrong side of the ${goal}% goal.`
    : `No unit is shown on the wrong side of the ${goal}% goal.`;
}

function draw() {
  drawVerdict();
  for (const id of ["causes", "units"]) $(id).closest(".panel").hidden = !result;
  if (!result) { $("detail").hidden = true; return; }
  drawCauses();
  drawDetail();
  drawUnits();
}

// The screen is in the address, so back and reload keep it.
function show() {
  const own = location.hash === "#own";
  $("own").hidden = !own;
  $("main").hidden = own;
  $("tab-own").setAttribute("aria-pressed", String(own));
  $("tab-main").setAttribute("aria-pressed", String(!own));
}

const compareOwn = once(async () => {
  $("own-error").hidden = true;
  try {
    const r = await send("/api/compare", { source: $("own-source").value, report: $("own-report").value, key: $("own-key").value, value: $("own-value").value });
    const sum = (n) => (r.value ? `, ${r.value} adds up to ${n.toLocaleString("en-US")}` : "");
    const head = r.tied ? "Every row ties out" : r.source_rows === r.report_rows ? "The row counts match, the rows do not" : "The extracts do not match";
    $("own-result").replaceChildren(
      el("h2", { class: r.tied ? "right" : "wrong" }, head),
      el("p", {}, `Matched on ${r.key}. Source: ${r.source_rows} rows${sum(r.source_sum)}. Dashboard: ${r.report_rows} rows${sum(r.report_sum)}.`),
      el("div", { class: "scroll" }, r.tied ? null : el("table", { class: "stack" },
        el("thead", {}, el("tr", {}, ["What", "Keys", "Row correction", `${r.value || "Sum"} correction`, "What they have in common"].map((t, i) => el("th", { class: i === 2 || i === 3 ? "n" : "" }, t)))),
        el("tbody", {}, r.groups.map((g) => el("tr", {}, el("td", { class: "full" }, g.title),
          el("td", { class: "full", "data-l": "Keys" }, `${g.stays}: ${g.keys.slice(0, 5).join(", ")}${g.stays > 5 ? " ..." : ""}`),
          el("td", { class: "n", "data-l": "Rows" }, signed(g.rows)), el("td", { class: "n", "data-l": r.value && `${r.value}` }, r.value ? signed(g.effect) : ""),
          el("td", { class: "why full" }, g.clues.length ? el("ul", {}, g.clues.map((c) => el("li", {}, c))) : "No single column explains them."))))))
    );
    $("own-result").hidden = false;
  } catch (error) {
    $("own-result").hidden = true;
    $("own-error").textContent = error.message;
    $("own-error").hidden = false;
  }
  $(`own-${$("own-error").hidden ? "result" : "error"}`).scrollIntoView({ block: "nearest" });
});

function fill(state) {
  $("sql").value = state.sql ?? sample.sql;
  $("month").value = state.month ?? "2026-10";
  $("window").value = String(state.window_days ?? 30);
  $("planned").value = state.planned_count ? "yes" : "no";
  $("goal").value = state.goal ?? "15";
  repairs = state.repairs ?? [];
}

function fillOwn() {
  for (const name of ["source", "report", "key", "value"]) $(`own-${name}`).value = sample.extracts[name];
  $("own-result").hidden = true;
  $("own-error").hidden = true;
}

async function start() {
  sample = await send("/api/sample");
  $("month").replaceChildren(...sample.months.map((m) => el("option", { value: m.id }, m.label)));
  $("control").textContent = sample.control;
  $("tables").textContent = Object.entries(sample.tables).map(([t, cols]) => `${t}\n  ${cols.join(", ")}`).join("\n");
  let saved = {};
  try {
    saved = JSON.parse(sessionStorage.getItem(SAVED)) || {};
  } catch { /* Unreadable saved state is the same as none. */ }
  fill(saved);
  fillOwn();
  for (const id of ["source", "report", "key", "value"]) $(`own-${id}`).oninput = () => { $("own-result").hidden = true; };
  $("reset").onclick = () => {
    openCause = null;
    fill({});
    fillOwn();
    run();
  };
  for (const id of ["month", "window", "planned"]) $(id).onchange = run;
  $("goal").oninput = () => { save(); if (result) drawUnits(); };
  $("sql").oninput = () => { $("dirty").hidden = false; $("files").hidden = true; save(); };
  $("run").onclick = run;
  $("own-run").onclick = compareOwn;
  await run();
}

$("tab-main").onclick = () => { location.hash = ""; };
$("tab-own").onclick = () => { location.hash = "own"; };
window.onhashchange = show;
show();
start().catch(() => fail(new Error("The page could not load its data. Reload the page.")));
