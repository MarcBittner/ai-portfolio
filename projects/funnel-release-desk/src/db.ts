import Database from "better-sqlite3";
import { START_GUARDRAILS, START_PAGE, type Guardrails, type PageSpec } from "./domain.js";

export interface Version { n: number; by: string; page: PageSpec; note: string; live: boolean }
export const MAX_WORKSPACES = 500;

export class Store {
  private db = new Database(":memory:");

  constructor() {
    this.db.exec(`
      CREATE TABLE workspace (id TEXT PRIMARY KEY, guardrails TEXT NOT NULL, seen INTEGER NOT NULL);
      CREATE TABLE version (workspace TEXT NOT NULL, n INTEGER NOT NULL, by TEXT NOT NULL, page TEXT NOT NULL, note TEXT NOT NULL, live INTEGER NOT NULL, PRIMARY KEY (workspace, n));
      CREATE TABLE orders (workspace TEXT NOT NULL, key TEXT NOT NULL, body TEXT NOT NULL, PRIMARY KEY (workspace, key));
    `);
  }

  private tick = 0;

  open(id: string): void {
    const seen = ++this.tick;
    if (this.db.prepare("UPDATE workspace SET seen = ? WHERE id = ?").run(seen, id).changes) return;
    const old = this.db.prepare("SELECT id FROM workspace ORDER BY seen DESC LIMIT -1 OFFSET ?").all(MAX_WORKSPACES - 1) as { id: string }[];
    for (const o of old) this.drop(o.id);
    this.db.prepare("INSERT INTO workspace VALUES (?, ?, ?)").run(id, JSON.stringify(START_GUARDRAILS), seen);
    this.addVersion(id, "Merchant", START_PAGE, "Starting page", true);
  }

  drop(id: string): void {
    for (const t of ["version", "orders"]) this.db.prepare(`DELETE FROM ${t} WHERE workspace = ?`).run(id);
    this.db.prepare("DELETE FROM workspace WHERE id = ?").run(id);
  }

  guardrails(id: string): Guardrails {
    return JSON.parse((this.db.prepare("SELECT guardrails FROM workspace WHERE id = ?").get(id) as { guardrails: string }).guardrails);
  }

  setGuardrails(id: string, g: Guardrails): void {
    this.db.prepare("UPDATE workspace SET guardrails = ? WHERE id = ?").run(JSON.stringify(g), id);
  }

  versions(id: string): Version[] {
    const rows = this.db.prepare("SELECT n, by, page, note, live FROM version WHERE workspace = ? ORDER BY n DESC").all(id) as { n: number; by: string; page: string; note: string; live: number }[];
    return rows.map((r) => ({ ...r, page: JSON.parse(r.page), live: !!r.live }));
  }

  live(id: string): Version {
    return this.versions(id).find((v) => v.live)!;
  }

  addVersion(id: string, by: string, page: PageSpec, note: string, live: boolean): number {
    return this.db.transaction(() => {
      const { n } = this.db.prepare("SELECT COALESCE(MAX(n), 0) + 1 AS n FROM version WHERE workspace = ?").get(id) as { n: number };
      this.db.prepare("INSERT INTO version VALUES (?, ?, ?, ?, ?, 0)").run(id, n, by, JSON.stringify(page), note);
      if (live) this.setLive(id, n);
      return n;
    })();
  }

  setLive(id: string, n: number): boolean {
    if (!this.db.prepare("SELECT 1 FROM version WHERE workspace = ? AND n = ?").get(id, n)) return false;
    this.db.prepare("UPDATE version SET live = (n = ?) WHERE workspace = ?").run(n, id);
    return true;
  }

  order<T extends object>(id: string, key: string, make: () => T): T & { replayed: boolean } {
    const hit = this.db.prepare("SELECT body FROM orders WHERE workspace = ? AND key = ?").get(id, key) as { body: string } | undefined;
    if (hit) return { ...JSON.parse(hit.body), replayed: true };
    const body = make();
    const { c } = this.db.prepare("SELECT COUNT(*) AS c FROM orders WHERE workspace = ?").get(id) as { c: number };
    if (c < 200) this.db.prepare("INSERT INTO orders VALUES (?, ?, ?)").run(id, key, JSON.stringify(body));
    return { ...body, replayed: false };
  }
}
