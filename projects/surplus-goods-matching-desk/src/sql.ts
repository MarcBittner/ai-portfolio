import { DatabaseSync } from "node:sqlite";

export type Rows<T> = { rows: T[]; affectedRows: number };

/** Embedded SQL database with a small async surface. Transactions run one at a time. */
export class Db {
  private raw = new DatabaseSync(":memory:");
  private tail: Promise<unknown> = Promise.resolve();

  constructor() {
    this.raw.exec("pragma foreign_keys = on");
  }

  exec(sql: string) {
    this.raw.exec(sql);
  }

  async query<T = Record<string, any>>(sql: string, params: unknown[] = []): Promise<Rows<T>> {
    const stmt = this.raw.prepare(sql.replace(/\$(\d+)/g, "?$1"));
    const args = params.map((p) => (typeof p === "boolean" ? Number(p) : p)) as any[];
    if (/^\s*select/i.test(sql) || /\breturning\b/i.test(sql)) return { rows: stmt.all(...args) as T[], affectedRows: 0 };
    return { rows: [], affectedRows: Number(stmt.run(...args).changes) };
  }

  transaction<T>(fn: (tx: Db) => Promise<T>): Promise<T> {
    const run = async () => {
      this.raw.exec("begin immediate");
      try {
        const out = await fn(this);
        this.raw.exec("commit");
        return out;
      } catch (e) {
        this.raw.exec("rollback");
        throw e;
      }
    };
    const next = this.tail.then(run);
    this.tail = next.catch(() => {});
    return next;
  }
}
