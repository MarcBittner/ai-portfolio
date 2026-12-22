import { DatabaseSync } from "node:sqlite";

export interface SqlJob {
  setup: string;
  query: string;
  userId: number;
}

export type SqlOutcome =
  | { ok: true; columns: string[]; rows: (string | number | null)[][] }
  | { ok: false; error: string };

export function execute(job: SqlJob): SqlOutcome {
  const db = new DatabaseSync(":memory:");
  try {
    db.exec(job.setup);
    db.exec("PRAGMA hard_heap_limit = 30000000");
    const statement = db.prepare(job.query);
    const found = /:user_id\b/.test(job.query)
      ? statement.iterate({ user_id: job.userId })
      : statement.iterate();
    const rows: (string | number | null)[][] = [];
    let columns: string[] = [];
    for (const row of found as Iterable<Record<string, string | number | null>>) {
      columns = Object.keys(row);
      rows.push(Object.values(row).map((v) => (typeof v === "string" ? v.slice(0, 80) : v)));
      if (rows.length >= 50) break;
    }
    return { ok: true, columns, rows };
  } catch (error) {
    return { ok: false, error: (error as Error).message };
  } finally {
    db.close();
  }
}

if (process.argv[2] === "--job") {
  let input = "";
  process.stdin.on("data", (chunk) => (input += chunk));
  process.stdin.on("end", () => process.stdout.write(JSON.stringify(execute(JSON.parse(input)))));
}
