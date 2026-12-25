import { type Initiative, indexOf, type Option, type Plan, run, type Task } from "./engine";

const TASK_COLUMNS = ["initiative", "unit", "reported", "task", "team", "days", "first_days", "after", "promised", "week_costs_k", "update"];
const OPTION_COLUMNS = ["task", "action", "decision", "decider", "lead", "amount", "skips", "cost_k", "only_one"];
export const LIMIT = { initiatives: 20, tasks: 100, options: 8 };

function cells(text: string): { line: number; cells: string[] }[] {
  text = text.replace(/^\ufeff/, "").replace(/\r\n?/g, "\n");
  const head = text.split("\n", 1)[0];
  const sep = [",", ";", "\t"].sort((a, b) => head.split(b).length - head.split(a).length)[0];
  const rows: { line: number; cells: string[] }[] = [];
  let row: string[] = [], cell = "", quoted = false, line = 1, first = 1;
  const end = () => {
    row.push(cell.trim());
    if (row.some(Boolean)) rows.push({ line: first, cells: row });
    row = [];
    cell = "";
  };
  for (let i = 0; i < text.length; i++) {
    const c = text[i];
    if (c === "\n") line++;
    if (quoted) {
      if (c === '"' && text[i + 1] === '"') { cell += '"'; i++; }
      else if (c === '"') quoted = false;
      else cell += c;
    } else if (c === '"' && !cell.trim()) { quoted = true; cell = ""; }
    else if (c === sep) { row.push(cell.trim()); cell = ""; }
    else if (c === "\n") { end(); first = line; }
    else cell += c;
  }
  if (quoted) throw new Error(`Line ${first}: a quote is opened and not closed.`);
  end();
  return rows;
}

function table(text: string, known: string[], needed: string[], where: string): { at: string; get: (k: string) => string }[] {
  const [head, ...rows] = cells(text);
  if (!head) throw new Error("The table is empty.");
  const names = head.cells.map((h) => h.toLowerCase());
  const missing = needed.filter((n) => !names.includes(n));
  if (missing.length) throw new Error(`${where ? `${where}the` : "The"} first line must name the columns. Missing: ${missing.join(", ")}.`);
  const odd = names.filter((n) => n && !known.includes(n));
  if (odd.length) throw new Error(`${where}${where ? "unknown" : "Unknown"} column: ${odd[0].slice(0, 40)}.`);
  return rows.map((r) => {
    const at = where ? `${where}line ${r.line}` : `Line ${r.line}`;
    if (r.cells.length !== names.length) throw new Error(`${at} has ${r.cells.length} cells, the first line has ${names.length}.`);
    // A leading apostrophe was added on the way out, so that a spreadsheet does not run the cell.
    return { at, get: (k) => (r.cells[names.indexOf(k)] ?? "").replace(/^'(?=[=+\-@])/, "") };
  });
}

function amount(at: string, name: string, text: string, max: number, whole = true): number {
  const n = Number(text);
  if (text === "" || !Number.isFinite(n) || n < 0 || n > max || (whole && !Number.isInteger(n))) {
    throw new Error(`${at}: ${name} must be a ${whole ? "whole " : ""}number from 0 to ${max}, not '${text.slice(0, 20)}'.`);
  }
  return n;
}

function date(at: string, text: string): string {
  const d = /^\d{4}-\d\d-\d\d$/.test(text) ? new Date(text + "T00:00:00Z") : null;
  if (!d || Number.isNaN(+d) || d.toISOString().slice(0, 10) !== text) throw new Error(`${at}: promised must be a date like 2027-02-05, not '${text.slice(0, 20)}'.`);
  return text;
}

export function fromTables(taskText: string, optionText: string, start: string): Plan {
  const monday = new Date(start + "T00:00:00Z");
  if (Number.isNaN(+monday) || monday.getUTCDay() !== 1) throw new Error("The plan must start on a Monday.");
  const rows = table(taskText, TASK_COLUMNS, ["initiative", "task", "days"], "");
  if (!rows.length) throw new Error("The table is empty.");
  if (rows.length > LIMIT.tasks) throw new Error(`At most ${LIMIT.tasks} tasks fit.`);
  const ids = new Map<string, string>();
  for (const [n, r] of rows.entries()) {
    const name = r.get("task");
    if (!name || !r.get("initiative")) throw new Error(`${r.at}: initiative and task need a name.`);
    if (name.length > 120 || r.get("initiative").length > 120) throw new Error(`${r.at}: names can have at most 120 characters.`);
    if (ids.has(name.toLowerCase())) throw new Error(`${r.at}: the task '${name.slice(0, 60)}' is there twice.`);
    ids.set(name.toLowerCase(), `t${n + 1}`);
  }
  const find = (at: string, name: string) => {
    const id = ids.get(name.toLowerCase());
    if (!id) throw new Error(`${at}: there is no task '${name.slice(0, 60)}'.`);
    return id;
  };
  const initiatives = new Map<string, Initiative>();
  const tasks: Task[] = rows.map((r, n) => {
    const name = r.get("initiative");
    let i = initiatives.get(name.toLowerCase());
    if (!i) {
      i = { id: `i${initiatives.size + 1}`, name, unit: "", owner: `Lead, ${name}`, strand: "", reported: "green", launch: "", commit: "", weekly_k: 0, update: "" };
      initiatives.set(name.toLowerCase(), i);
    }
    i.unit ||= r.get("unit");
    i.update ||= r.get("update").slice(0, 4000);
    const reported = r.get("reported").toLowerCase();
    if (reported) {
      if (reported !== "green" && reported !== "amber" && reported !== "red") throw new Error(`${r.at}: reported must be green, amber or red.`);
      i.reported = reported;
    }
    const days = amount(r.at, "days", r.get("days"), 250);
    const task: Task = {
      id: `t${n + 1}`, initiative: i.id, name: r.get("task"), owner: r.get("team"), team: r.get("team") || i.unit || name, days,
      was: r.get("first_days") ? amount(r.at, "first_days", r.get("first_days"), 250) : days,
      after: r.get("after").split(";").map((s) => s.trim()).filter(Boolean).map((s) => find(r.at, s)),
    };
    if (r.get("promised")) {
      if (i.launch) throw new Error(`${r.at}: ${i.name} already has a promised date. Give it on its last task only.`);
      i.launch = task.id;
      i.commit = date(r.at, r.get("promised"));
      if (indexOf(start, i.commit) < 0) throw new Error(`${r.at}: the promised date is before the start of the plan.`);
      i.weekly_k = r.get("week_costs_k") ? amount(r.at, "week_costs_k", r.get("week_costs_k"), 1e6, false) : 0;
    }
    return task;
  });
  for (const i of initiatives.values()) if (!i.launch) throw new Error(`${i.name} has no line with a promised date.`);
  if (initiatives.size > LIMIT.initiatives) throw new Error(`At most ${LIMIT.initiatives} initiatives fit.`);

  const options: Option[] = !optionText.trim() ? [] : table(optionText, OPTION_COLUMNS, ["task", "action", "decision", "lead", "cost_k"], "Options, ").map((r, n) => {
    const kind = r.get("action").toLowerCase();
    if (kind !== "cut" && kind !== "help" && kind !== "skip") throw new Error(`${r.at}: action must be cut, help or skip.`);
    const task = find(r.at, r.get("task"));
    const o: Option = {
      id: `o${n + 1}`, task, kind, label: r.get("decision") || `${kind} ${r.get("task")}`, decider: r.get("decider") || "Owner not named",
      lead: amount(r.at, "lead", r.get("lead"), 100), cost_k: amount(r.at, "cost_k", r.get("cost_k"), 1e6, false),
      amount: kind === "skip" ? 0 : amount(r.at, "amount", r.get("amount"), 250, kind === "cut"),
    };
    if (kind === "help" && o.amount < 1) throw new Error(`${r.at}: help must make the work at least 1 time as fast.`);
    if (kind === "skip") {
      if (!r.get("skips")) throw new Error(`${r.at}: skip needs the task it does not wait for, in the column skips.`);
      o.skips = find(r.at, r.get("skips"));
      if (!tasks.find((t) => t.id === task)!.after.includes(o.skips)) throw new Error(`${r.at}: '${r.get("task")}' does not wait for '${r.get("skips")}'.`);
    }
    if (r.get("only_one")) o.uses = r.get("only_one");
    return o;
  });
  if (options.length > LIMIT.options) throw new Error(`At most ${LIMIT.options} options fit.`);
  const plan: Plan = { start, tasks, options, initiatives: [...initiatives.values()] };
  run(plan, []);
  return plan;
}

const cell = (v: unknown) => {
  let s = v === undefined || v === null ? "" : String(v);
  if (typeof v === "string" && /^[=+\-@]/.test(s)) s = "'" + s;
  return /[",;\n]/.test(s) ? `"${s.replace(/"/g, '""')}"` : s;
};
const lines = (head: string[], rows: unknown[][]) => [head, ...rows].map((r) => r.map(cell).join(",")).join("\n");

export function toTables(plan: Plan): [string, string] {
  const name = new Map(plan.tasks.map((t) => [t.id, t.name]));
  const by = new Map(plan.initiatives.map((i) => [i.id, i]));
  const told = new Set<string>();
  const tasks = plan.tasks.map((t) => {
    const i = by.get(t.initiative)!;
    const last = i.launch === t.id;
    const first = !told.has(i.id);
    told.add(i.id);
    return [i.name, i.unit, i.reported, t.name, t.team, t.days, t.was, t.after.map((a) => name.get(a)).join("; "), last ? i.commit : "", last ? i.weekly_k : "", first ? i.update : ""];
  });
  const options = plan.options.map((o) => [name.get(o.task), o.kind, o.label, o.decider, o.lead, o.kind === "skip" ? "" : o.amount, o.skips ? name.get(o.skips) : "", o.cost_k, o.uses]);
  return [lines(TASK_COLUMNS, tasks), lines(OPTION_COLUMNS, options)];
}
