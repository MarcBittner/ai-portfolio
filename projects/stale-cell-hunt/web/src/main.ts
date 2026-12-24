import { size, type Cost, type Finding, type Report } from "./hunt";
import { testFile } from "./regression";
import { SAMPLES, type Sample, type TestResult } from "./samples";
import { parseSchema, type Schema } from "./schema";
import { SHEETS, type Reply, type Request } from "./worker-types";
import type { Case, Cell, Change, Edit, Rows, Value } from "./types";

const KEY = "stale-cell-hunt";
const SILENCE = 10_000;

type State = { sample: string; code: string; tables: string; kept: Case[] };

const $ = <T extends HTMLElement>(id: string) => document.getElementById(id) as T;
const code = $<HTMLTextAreaElement>("code");
const tables = $<HTMLTextAreaElement>("tables");

type Child = Node | string | null | false;
function h<K extends keyof HTMLElementTagNameMap>(tag: K, props: Record<string, unknown> = {}, ...children: Child[]): HTMLElementTagNameMap[K] {
  const el = Object.assign(document.createElement(tag), props);
  el.append(...children.filter((c): c is Node | string => c !== null && c !== false));
  return el;
}

const sampleOf = (s: State) => SAMPLES.find((x) => x.id === s.sample)!;
const fresh = (s: Sample): State => ({ sample: s.id, code: s.versions[0]!.code, tables: s.schema, kept: [] });

function load(): State {
  try {
    const s = JSON.parse(localStorage.getItem(KEY) ?? "") as State;
    const known = SAMPLES.some((x) => x.id === s.sample);
    if (known && typeof s.code === "string" && typeof s.tables === "string" && Array.isArray(s.kept)) return { ...s, kept: s.kept.filter((c) => c?.rows && Array.isArray(c.edits)) };
  } catch {
    // Nothing saved, or not readable: start with the sample.
  }
  return fresh(SAMPLES[0]!);
}
function save() {
  try {
    localStorage.setItem(KEY, JSON.stringify(state));
  } catch {
    // Without storage the page works until it is closed.
  }
}

let state = load();
let tests: TestResult[] | null = null;
let report: Report | null = null;
let problem: { where: string; message: string } | null = null;
let sheets: number | null = null;
let frame = 0;
let seed = 1;

let pressed = -1000;
/** A second press within half a second is part of the first one: the button may have changed under the finger. */
const once = (act: () => void) => () => {
  if (performance.now() - pressed < 500) return;
  pressed = performance.now();
  act();
};

let worker: Worker | null = null;
let silence = 0;
let typing = 0;

function stop() {
  worker?.terminate();
  worker = null;
  clearTimeout(silence);
  sheets = null;
}

/** Runs the rule outside the page. A rule that loops for ever is ended from here. */
function send(hunt: boolean) {
  stop();
  clearTimeout(typing);
  report = null;
  problem = null;
  tests = null;
  if (hunt) sheets = 0;
  const w = new Worker(new URL("./worker.ts", import.meta.url), { type: "module" });
  worker = w;
  const fail = (message: string) => {
    stop();
    problem = { where: "hunt", message };
    draw();
  };
  const wait = () => {
    clearTimeout(silence);
    silence = window.setTimeout(() => fail("The rule did not come back within 10 seconds, so it was stopped. It may be stuck in an endless loop."), SILENCE);
  };
  w.onerror = () => fail("The hunt could not start, because a part of this page did not load. Check your connection and load the page again.");
  w.onmessage = ({ data }: MessageEvent<Reply>) => {
    if (w !== worker) return;
    wait();
    if (data.type === "tests") tests = data.results;
    if (data.type === "progress") sheets = data.sheets;
    if (data.type === "problem") problem = data;
    if (data.type === "report") {
      report = data.report;
      if (report.result === "found") {
        frame = report.finding.frames.length - 1;
        const text = JSON.stringify(report.finding.case);
        if (!state.kept.some((c) => JSON.stringify(c) === text)) state.kept = [...state.kept, report.finding.case].slice(-20);
        save();
      }
    }
    if (data.type === "done") stop();
    draw();
  };
  wait();
  w.postMessage({ hunt, code: state.code, tables: state.tables, sample: state.sample, seed, kept: state.kept } satisfies Request);
  draw();
}

const n = (x: number) => x.toLocaleString("en-US");
const count = (x: number, one: string, many = `${one}s`) => `${n(x)} ${x === 1 ? one : many}`;
const show = (v: Value) => (v === null ? "empty" : typeof v === "number" ? v.toLocaleString("en-US", { maximumFractionDigits: 4 }) : v);

/** "Customers 3 (Cove)": a row with the first text a person typed in it. */
function rowName(schema: Schema, rows: Rows[], table: string, id: number) {
  const text = schema.tables.find((t) => t.name === table)?.columns.find((c) => c.type === "text" && !c.formula)?.name;
  const label = text && rows.map((r) => r[table]?.[id]?.[text]).find((v) => v);
  return `${table} ${id}${label ? ` (${label})` : ""}`;
}

function valueName(schema: Schema, rows: Rows[], table: string, column: string, value: Value) {
  const type = schema.column(table, column)?.type ?? "";
  return type.startsWith("→") && value !== null ? rowName(schema, rows, type.slice(1), value as number) : show(value);
}

function describe(schema: Schema, before: Rows, after: Rows, edit: Edit): string {
  const both = [before, after];
  return edit
    .map((s) => {
      const row = rowName(schema, both, s.table, s.row);
      if (s.do === "add") return `add ${row}`;
      if (s.do === "remove") return `delete ${row}`;
      const from = valueName(schema, both, s.table, s.column, before[s.table]?.[s.row]?.[s.column] ?? null);
      return `change ${s.column} of ${row} from ${from} to ${valueName(schema, both, s.table, s.column, s.value)}`;
    })
    .join(", ");
}

const upper = (s: string) => s.charAt(0).toUpperCase() + s.slice(1);

function sheetView(schema: Schema, finding: Finding) {
  const now = finding.frames[frame]!;
  const before = finding.frames[frame - 1];
  const stale = new Set(now.stale.map((c) => `${c.table}.${c.column}.${c.row}`));
  const used = schema.tables.filter((t) => finding.frames.some((f) => Object.keys(f.rows[t.name] ?? {}).length));
  return h("div", { className: "sheets" }, ...used.map((t) => {
    const ids = [...new Set([...Object.keys(before?.rows[t.name] ?? {}), ...Object.keys(now.rows[t.name] ?? {})])].map(Number).sort((a, b) => a - b);
    const body = ids.map((id) => {
      const row = now.rows[t.name]?.[id];
      const old = before?.rows[t.name]?.[id];
      const tr = h("tr", { className: row ? "" : "gone" }, h("th", { scope: "row" }, String(id)));
      for (const c of t.columns) {
        const v = (row ?? old)![c.name] ?? null;
        const was = old?.[c.name] ?? null;
        const td = h("td", { className: c.type === "number" ? "num" : "" }, v === null ? "" : valueShort(schema, now, c.type, v));
        if (stale.has(`${t.name}.${c.name}.${id}`)) {
          td.classList.add("stale");
          td.append(h("small", {}, `should be ${show(now.right[t.name]![id]![c.name] ?? null)}`));
        } else if (row && old && was !== v) {
          td.classList.add("moved");
          td.append(h("small", {}, `was ${was === null ? "empty" : valueShort(schema, before!, c.type, was)}`));
        }
        tr.append(td);
      }
      if (!row) tr.lastElementChild!.append(h("small", {}, "row deleted"));
      return tr;
    });
    const headRow = h("tr", {}, h("th", { scope: "col" }, "id"), ...t.columns.map((c) => h("th", { scope: "col", className: c.formula ? "calc" : "", title: c.source ? `= ${c.source}` : "" }, c.name)));
    return h("div", {}, h("h3", {}, t.name), h("div", { className: "scroll" }, h("table", {}, h("thead", {}, headRow), h("tbody", {}, ...body))));
  }));
}

function valueShort(schema: Schema, f: Finding["frames"][0], type: string, v: Value) {
  if (!type.startsWith("→")) return show(v);
  return rowName(schema, [f.rows], type.slice(1), v as number).slice(type.length);
}

const cellName = (schema: Schema, rows: Rows[], c: Cell) => `${rowName(schema, rows, c.table, c.row)} ${c.column}`;

function whyView(schema: Schema, f: Finding) {
  const { cell } = f.failure;
  const rows = [f.frames.at(-1)!.rows, f.frames.at(-2)!.rows];
  if (!cell) return null;
  const touches = (c: Change) => {
    const columns = c.kind === "cell" ? [c.column] : schema.tables.find((t) => t.name === c.table)!.columns.map((x) => x.name);
    return columns.some((col) => schema.uses(c.table, col).some((u) => u.table === cell.table && u.column === cell.column));
  };
  const relevant = f.asked.filter((a) => touches(a.change));
  const told = (c: Change) =>
    c.kind === "row added" ? `${rowName(schema, rows, c.table, c.row)} was added.`
    : c.kind === "row removed" ? `${rowName(schema, rows, c.table, c.row)} was deleted.`
    : `${rowName(schema, rows, c.table, c.row)}: ${c.column} went from ${valueName(schema, rows, c.table, c.column, c.before)} to ${valueName(schema, rows, c.table, c.column, c.after)}.`;
  const answered = (cells: Cell[]) => [...new Set(cells.map((c) => cellName(schema, rows, c)))].slice(0, 6).join(", ") || "nothing";
  return h("div", { className: "why" }, h("h2", {}, "Why it is stale"),
    h("dl", {}, h("dt", {}, "The formula"), h("dd", {}, h("code", {}, `${cell.column} = ${schema.column(cell.table, cell.column)!.source}`)), ...relevant.slice(0, 4).flatMap((a) => [
      h("dt", {}, "The sheet told the rule"), h("dd", {}, told(a.change)),
      h("dt", {}, "The rule answered"), h("dd", {}, `${upper(answered(a.answer))}.`),
    ]), h("dt", {}, "Left out"), h("dd", { className: "bad" }, `${cellName(schema, rows, cell)}, so it keeps its old value.`)),
    h("details", {}, h("summary", {}, `How SQLite gets ${show(f.failure.right ?? null)}`), h("pre", {}, f.sql)));
}

function foundView(schema: Schema, r: Report & { result: "found" }) {
  const f = r.finding;
  const s = size(f.case);
  const text = f.case.edits.length === 1
    ? `${upper(describe(schema, f.frames[0]!.rows, f.frames[1]!.rows, f.case.edits[0]!))}.`
    : "The edits, in order:";
  const steps = f.case.edits.length === 1 ? null
    : h("ol", {}, ...f.case.edits.map((e, i) => h("li", {}, `${upper(describe(schema, f.frames[i]!.rows, f.frames[i + 1]!.rows, e))}.`)));
  const from = f.sheet
    ? `Found on random sheet ${n(f.sheet)}, then cut from ${count(f.from.edits, "edit")} and ${count(f.from.rows, "row")} to ${count(s.edits, "edit")} and ${count(s.rows, "row")}.`
    : "This is a case from an earlier hunt. It still fails.";
  const picks = h("div", { className: "steps", role: "group", ariaLabel: "Step" }, ...f.frames.map((_, i) =>
    h("button", { type: "button", ariaPressed: String(i === frame), onclick: () => { frame = i; draw(); } },
      i === 0 ? "Before" : f.frames.length === 2 ? "After the edit" : `After edit ${i}`)));
  return [
    h("h2", {}, s.edits === 1 ? "One edit is enough" : `${s.edits} edits are enough`),
    h("p", { className: "edit" }, text), steps, h("p", { className: "hint" }, from),
    picks, sheetView(schema, f), whyView(schema, f),
    h("p", {}, h("button", { type: "button", onclick: () => download(f) }, "Download this case as a test")),
    h("p", { className: "hint" }, "A Vitest file for this project's web/tests folder. It checks the project's own rule against SQLite's values."),
  ];
}

function download(f: Finding) {
  const url = URL.createObjectURL(new Blob([testFile(state.tables, f)], { type: "text/plain" }));
  h("a", { href: url, download: "stale-cell.test.ts" }).click();
  setTimeout(() => URL.revokeObjectURL(url), 10_000);
}

function priceView(r: Report & { result: "clean" }) {
  const { price } = r;
  const row = (e: Cost) => h("tr", { className: e === price.worst || (price.worst && e.edit === price.worst.edit) ? "worst" : "" },
    h("td", {}, e.edit), h("td", { className: "num" }, n(e.recalculated)), h("td", { className: "num" }, n(e.needed)));
  return [
    h("h2", {}, "What one edit costs"),
    h("p", { className: "hint" }, `Measured on a sheet with ${n(price.rows)} rows in each table and ${n(price.cells)} formula cells. Five edits of each kind were made and one is shown: one with waste, if there was any. "Needed" counts the cells that read a changed value, as found by this project's own repaired rule.`),
    h("div", { className: "scroll" }, h("table", { className: "price" },
      h("thead", {}, h("tr", {}, h("th", { scope: "col" }, "Edit"), h("th", { scope: "col", className: "num" }, "Recalculated"), h("th", { scope: "col", className: "num" }, "Needed"))),
      h("tbody", {}, ...price.edits.map(row)))),
  ];
}

function testsView() {
  if (!tests) return [h("p", { className: "hint" }, state.tables === sampleOf(state).schema ? "" : "The tests that came with the patch belong to the sample tables. These tables are yours, so only the hunt can judge the rule.")];
  return [h("h2", {}, "The tests that came with the patch"), h("ul", { className: "tests" }, ...tests.map((t) =>
    h("li", { className: t.passed ? "pass" : "fail" }, h("b", {}, t.passed ? "pass" : "FAIL"), ` ${t.name}`)))];
}

const lines = (s: string) => s.split("\n");

/** Line numbers of `now` that are not in `before`, by the longest common run of lines. */
function newLines(before: string, now: string): Set<number> {
  const a = lines(before);
  const b = lines(now);
  if (a.length * b.length > 250_000) return new Set();
  const best = Array.from({ length: a.length + 1 }, () => new Uint16Array(b.length + 1));
  for (let i = a.length - 1; i >= 0; i--) for (let j = b.length - 1; j >= 0; j--) {
    best[i]![j] = a[i] === b[j] ? best[i + 1]![j + 1]! + 1 : Math.max(best[i + 1]![j]!, best[i]![j + 1]!);
  }
  const out = new Set<number>();
  for (let i = 0, j = 0; j < b.length; ) {
    if (i < a.length && a[i] === b[j]) { i++; j++; }
    else if (i < a.length && best[i + 1]![j]! >= best[i]![j + 1]!) i++;
    else out.add(j++);
  }
  return out;
}

const version = () => sampleOf(state).versions.findIndex((v) => v.code === state.code);

function drawGutter() {
  const v = version();
  const sample = sampleOf(state);
  const added = v > 0 ? newLines(sample.versions[v - 1]!.code, state.code) : new Set<number>();
  $("gutter").replaceChildren(...lines(state.code).map((_, i) => h("span", { className: added.has(i) ? "new" : "" }, `${added.has(i) ? "+" : " "}${String(i + 1).padStart(3)}\n`)));
  $("rule-hint").textContent = v > 0 ? `Repair ${v}. ${sample.versions[v]!.note}`
    : v === 0 ? "Which formula cells does the sheet work out again after a change? You can edit the code."
    : "This is your version of the rule.";
}

function headline(schema: Schema | null): [string, string, string] {
  if (sheets !== null) return ["", `Hunting: ${n(sheets)} of ${n(SHEETS)} sheets`, "Each sheet gets random edits. After every edit, SQLite works out all formulas from nothing and the two are compared."];
  if (problem) return ["bad", problem.where === "rule" ? "The rule cannot run" : problem.where === "tables" ? "The tables cannot be read" : "The hunt stopped", problem.message];
  const passed = tests?.filter((t) => t.passed).length ?? 0;
  const own = tests ? `${passed} of ${tests.length} tests that came with the patch pass.` : "";
  if (report?.result === "found" && schema) {
    const { cell, shown, right, message } = report.finding.failure;
    if (!cell) return ["bad", "The rule stopped the sheet", `${message} ${own}`];
    const rows = [report.finding.frames.at(-1)!.rows];
    return ["bad", `Stale cell: ${cellName(schema, rows, cell)} shows ${show(shown ?? null)}. It should be ${show(right ?? null)}.`, own];
  }
  if (report?.result === "clean") {
    const { worst } = report.price;
    const kept = report.keptPassed ? ` ${count(report.keptPassed, "case")} from earlier hunts ${report.keptPassed === 1 ? "passes" : "pass"} too.` : "";
    const done = `${n(report.sheets)} random sheets with ${n(report.edits)} edits agree with SQLite.${kept}`;
    if (worst) return ["warn", `No stale cell found, but "${worst.edit}" recalculates ${count(worst.recalculated, "cell")} instead of ${n(worst.needed)}.`, done];
    return ["good", "No stale cell found, and no cell recalculated for nothing.", done];
  }
  const what = "This rule decides which cells a spreadsheet works out again after an edit. If it forgets one, that cell is stale: people read an old total.";
  if (tests && passed < tests.length) return ["bad", `The rule fails ${tests.length - passed} of its own ${tests.length} tests.`, what];
  if (tests && version() === 0) return ["", `A coding assistant's recalculation patch passes its ${tests.length} tests. Can a cell still go stale?`, what];
  return ["", tests ? `The rule passes the ${tests.length} tests of the patch. Can a cell still go stale?` : "Can this rule leave a stale cell?", what];
}

function draw() {
  let schema: Schema | null = null;
  try {
    schema = parseSchema(state.tables);
  } catch {
    // The worker reports what is wrong with the tables.
  }
  const [tone, title, sub] = headline(schema);
  $("head").className = tone;
  $("title").textContent = title;
  $("sub").textContent = sub;

  const v = version();
  const next = state.tables === sampleOf(state).schema && v >= 0 ? sampleOf(state).versions[v + 1] : undefined;
  const needsRepair = report && (report.result === "found" || report.price.worst);
  const again = () => { if (report?.result === "clean") seed++; send(true); };
  const busy = sheets !== null;
  const buttons: Child[] = [];
  if (busy) buttons.push(h("button", { type: "button", onclick: once(() => { send(false); }) }, "Stop"));
  else if (needsRepair && next) {
    buttons.push(h("button", { type: "button", className: "main", onclick: once(() => { state.code = next.code; code.value = next.code; pick("rule"); save(); send(true); }) }, `Apply repair: ${next.repair.charAt(0).toLowerCase()}${next.repair.slice(1)}`));
    buttons.push(h("span", { className: "hint" }, "This is the assistant's next repair. The hunt then runs again."));
  } else {
    buttons.push(h("button", { type: "button", className: "main", disabled: problem !== null && problem.where !== "hunt", onclick: once(again) }, report?.result === "clean" ? `Try ${n(SHEETS)} other sheets` : "Hunt for a stale cell"));
    if (state.kept.length && !report) buttons.push(h("span", { className: "hint" }, `${count(state.kept.length, "case")} from earlier hunts will be tried first.`));
  }
  // The progress comes many times a second. A button that is still the same stays, so it can be pressed.
  const action = $("action");
  const wanted = h("div", {}, ...buttons);
  if (wanted.innerHTML !== action.innerHTML) {
    const focused = action.contains(document.activeElement);
    action.replaceChildren(...wanted.childNodes);
    if (focused) action.querySelector("button")?.focus({ preventScroll: true });
  }

  const parts = !schema || busy ? [] : report?.result === "found" ? foundView(schema, report) : report?.result === "clean" ? [...priceView(report), ...testsView()] : testsView();
  $("result").replaceChildren(...parts.filter((p): p is NonNullable<typeof p> => p !== null));
  $("result").classList.toggle("busy", busy);
  $("problem").textContent = problem && problem.where !== "hunt" ? problem.message : "";
  drawGutter();
}

function pick(tab: "rule" | "tables") {
  for (const t of ["rule", "tables"] as const) {
    $(`pane-${t}`).hidden = t !== tab;
    $(`tab-${t}`).setAttribute("aria-selected", String(t === tab));
  }
}

function open(next: State) {
  state = next;
  code.value = state.code;
  tables.value = state.tables;
  seed = 1;
  $<HTMLSelectElement>("sample").value = state.sample;
  pick("rule");
  save();
  send(false);
}

function typed() {
  if (tables.value !== state.tables) state.kept = [];
  state.code = code.value;
  state.tables = tables.value;
  save();
  stop();
  report = null;
  drawGutter();
  clearTimeout(typing);
  typing = window.setTimeout(() => send(false), 400);
}

$("sample").append(...SAMPLES.map((s) => h("option", { value: s.id }, s.title)));
$("sample").onchange = (e) => open(fresh(SAMPLES.find((s) => s.id === (e.target as HTMLSelectElement).value)!));
$("reset").onclick = () => open(fresh(sampleOf(state)));
$("tab-rule").onclick = () => pick("rule");
$("tab-tables").onclick = () => pick("tables");
code.oninput = typed;
tables.oninput = typed;
code.onscroll = () => { $("gutter").scrollTop = code.scrollTop; };
open(state);
