import { execFile } from "node:child_process";
import { fileURLToPath } from "node:url";
import type { Check, Preview, RunResult } from "../shared/types.js";
import type { SqlJob, SqlOutcome } from "./sqlrun.js";

const RUNNER = fileURLToPath(new URL("./sqlrun.js", import.meta.url));

// Visitor SQL runs in a separate process so a runaway query can be killed.
function runSql(job: SqlJob): Promise<SqlOutcome> {
  return new Promise((resolve) => {
    const child = execFile(
      process.execPath,
      ["--max-old-space-size=48", "--no-warnings", RUNNER, "--job"],
      { timeout: 3000, killSignal: "SIGKILL" },
      (error, stdout) => {
        if (error) resolve({ ok: false, error: "The query ran too long and was stopped." });
        else resolve(JSON.parse(stdout) as SqlOutcome);
      },
    );
    child.stdin?.end(JSON.stringify(job));
  });
}

const BOOKINGS = `
CREATE TABLE bookings(client_id INTEGER, client TEXT, service TEXT, starts_at TEXT);
INSERT INTO bookings VALUES
 (1,'Ana Ruiz','Cut and colour','2030-03-04 10:00'),
 (2,'Ben Okafor','Beard trim','2030-03-04 11:30'),
 (1,'Ana Ruiz','Blow dry','2030-03-11 09:00'),
 (3,'Cleo Park','Manicure','2030-03-05 15:00'),
 (2,'Ben Okafor','Cut','2030-03-18 16:00');`;

const invoices = (rows: string, payments: string) => `
CREATE TABLE invoices(id INTEGER PRIMARY KEY, client TEXT, amount INTEGER);
CREATE TABLE payments(invoice_id INTEGER, amount INTEGER);
INSERT INTO invoices VALUES ${rows};
INSERT INTO payments VALUES ${payments};`;

const INVOICES_A = invoices(
  "(1,'Harbor Cafe',900),(2,'Harbor Cafe',300),(3,'Lumen Yoga',500)",
  "(1,400),(1,500),(3,200)",
);
const INVOICES_B = invoices("(1,'Kite Labs',1000),(2,'Moss Books',250)", "(1,100),(1,100),(1,100)");

const TASKS = `
CREATE TABLE tasks(title TEXT, status TEXT, due TEXT);
INSERT INTO tasks VALUES
 ('Confirm caterer','doing','2030-05-01'),
 ('Print badges','todo','2030-05-02'),
 ('Book venue','done','2030-04-01'),
 ('Send run sheet','todo','2030-05-03');`;

const check = (name: string, pass: boolean, ok: string, bad: string): Check => ({
  name,
  pass,
  detail: pass ? ok : bad,
});

const table = (title: string, out: SqlOutcome): Preview =>
  out.ok
    ? { type: "table", title, columns: out.columns, rows: out.rows }
    : { type: "error", title, message: out.error };

const column = (out: SqlOutcome, name: string): unknown[] => {
  if (!out.ok) return [];
  const i = out.columns.indexOf(name);
  return i < 0 ? [] : out.rows.map((r) => r[i]);
};

const same = (a: unknown[], b: unknown[]) => JSON.stringify(a) === JSON.stringify(b);

const COLOURS = { paid: "green", pending: "amber", overdue: "red" } as const;

function styling(source: string): RunResult {
  const built = /(bg|text)-\$\{|["'](bg|text)-["']\s*\+/.test(source);
  const checks: Check[] = [
    check(
      "No class name is assembled at run time",
      !built,
      "Every class name is written out.",
      "A class name is built from pieces, so Tailwind cannot see it.",
    ),
  ];
  const badges = Object.entries(COLOURS).map(([status, colour]) => {
    const wanted = `bg-${colour}-100 text-${colour}-800`;
    const found = new RegExp(`\\b${status}["']?\\s*:\\s*["'\`]${wanted}["'\`]`).test(source);
    checks.push(
      check(`${status} is ${colour}`, found, `"${wanted}" is in the source.`, `No "${wanted}" set for ${status}.`),
    );
    return { label: status, classes: found && !built ? wanted : "bg-slate-200 text-slate-700" };
  });
  return {
    passed: checks.every((c) => c.pass),
    checks,
    preview: { type: "badges", title: "Published site", badges },
  };
}

export async function runChecks(ticketId: string, source: string): Promise<RunResult> {
  if (ticketId === "T-1044") return styling(source);
  if (!/^\s*(--[^\n]*\n\s*)*(select|with)\b/i.test(source)) {
    const message = "Only a SELECT query can be run here.";
    return {
      passed: false,
      checks: [{ name: "Query runs", pass: false, detail: message }],
      preview: { type: "error", title: "Query", message },
    };
  }
  const run = (setup: string, userId = 1) => runSql({ setup, query: source, userId });
  let checks: Check[];
  let preview: Preview;
  if (ticketId === "T-1041") {
    const [ana, ben] = await Promise.all([run(BOOKINGS, 1), run(BOOKINGS, 2)]);
    const only = (out: SqlOutcome, name: string) =>
      same(column(out, "client"), [name, name]);
    checks = [
      check("Query runs", ana.ok, "No SQL errors.", ana.ok ? "" : ana.error),
      check("Ana sees only her 2 bookings", only(ana, "Ana Ruiz"), "2 rows, all hers.",
        `Ana sees ${column(ana, "client").join(", ") || "nothing"}.`),
      check("Ben sees only his 2 bookings", only(ben, "Ben Okafor"), "2 rows, all his.",
        `Ben sees ${column(ben, "client").join(", ") || "nothing"}.`),
    ];
    preview = table("My bookings, signed in as Ana Ruiz", ana);
  } else if (ticketId === "T-1042") {
    const [a, b] = await Promise.all([run(INVOICES_A), run(INVOICES_B)]);
    const money = (out: SqlOutcome, billed: number[], paid: number[]) =>
      same(column(out, "billed"), billed) && same(column(out, "paid").map((v) => v ?? 0), paid);
    const shown = (out: SqlOutcome) =>
      out.ok ? `Billed ${column(out, "billed").join(", ")}; paid ${column(out, "paid").join(", ")}.` : out.error;
    checks = [
      check("Query runs", a.ok, "No SQL errors.", a.ok ? "" : a.error),
      check("Totals match Marco's invoices", money(a, [1200, 500], [900, 200]),
        "Billed 1200 and 500, paid 900 and 200.", `${shown(a)} Expected billed 1200, 500; paid 900, 200.`),
      check("Holds for an invoice with three payments", money(b, [1000, 250], [300, 0]),
        "Billed 1000 and 250, paid 300 and 0.", `${shown(b)} Expected billed 1000, 250; paid 300, 0.`),
    ];
    preview = table("Revenue by client", a);
  } else {
    const out = await run(TASKS);
    const titles = column(out, "title");
    const want = ["Confirm caterer", "Print badges", "Send run sheet"];
    checks = [
      check("Query runs against the new schema", out.ok, "No SQL errors.", out.ok ? "" : out.error),
      check("All 3 open tasks show, soonest first", same(titles, want), want.join(", ") + ".",
        `Shows ${titles.join(", ") || "nothing"}.`),
      check("Finished tasks stay hidden", out.ok && !titles.includes("Book venue") && titles.length > 0,
        "Book venue is not listed.", "The list is empty or includes a finished task."),
    ];
    preview = table("Open tasks", out);
  }
  return { passed: checks.every((c) => c.pass), checks, preview };
}
