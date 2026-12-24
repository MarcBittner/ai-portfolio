import { DatabaseSync } from "node:sqlite";

export interface Line {
  status: "started" | "done";
  key: string;
  result: string;
}

/** What a run has started and finished, on disk, so that the next worker can go on where a killed one stopped. */
export class Journal {
  private db: DatabaseSync;

  constructor(file: string) {
    this.db = new DatabaseSync(file);
    this.db.exec(`PRAGMA journal_mode = WAL; PRAGMA busy_timeout = 2000;
      CREATE TABLE IF NOT EXISTS steps (run TEXT, step TEXT, status TEXT NOT NULL, key TEXT NOT NULL, result TEXT NOT NULL DEFAULT '', PRIMARY KEY (run, step))`);
  }

  get(run: string, step: string): Line | undefined {
    return this.db.prepare("SELECT status, key, result FROM steps WHERE run = ? AND step = ?").get(run, step) as Line | undefined;
  }

  start(run: string, step: string, key: string): void {
    this.db.prepare("INSERT INTO steps (run, step, status, key) VALUES (?, ?, 'started', ?) ON CONFLICT DO UPDATE SET status = 'started', key = excluded.key, result = ''").run(run, step, key);
  }

  done(run: string, step: string, result: unknown): void {
    this.db.prepare("UPDATE steps SET status = 'done', result = ? WHERE run = ? AND step = ?").run(JSON.stringify(result ?? null), run, step);
  }

  forget(run: string): void {
    this.db.prepare("DELETE FROM steps WHERE run = ?").run(run);
  }

  close(): void {
    this.db.close();
  }
}
