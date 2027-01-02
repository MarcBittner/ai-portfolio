import { randomUUID } from 'node:crypto';
import { rmSync } from 'node:fs';
import { DatabaseSync } from 'node:sqlite';
import type { Run } from '../core/run.js';
import type { Ms, Split } from '../core/types.js';

const KEPT_RUNS = 2000;

export interface StoredRun {
  runId: string;
  split: Split;
  stoppedAt: Ms | null;
  sentAt: string | null;
  record: string | null;
}

/** Runs and the bid log. The file is a throwaway: it is emptied at every start. */
export function openStore(file: string) {
  if (file !== ':memory:') rmSync(file, { force: true });
  const db = new DatabaseSync(file);
  db.exec(`
    CREATE TABLE runs (run_id TEXT PRIMARY KEY, split TEXT NOT NULL, stopped_at INTEGER, sent_at TEXT, record TEXT);
    CREATE TABLE bid_log (split TEXT NOT NULL, bid INTEGER NOT NULL, house INTEGER NOT NULL, bidder INTEGER NOT NULL,
      amount INTEGER NOT NULL, door_ms INTEGER NOT NULL, answered_ms INTEGER NOT NULL, accepted INTEGER NOT NULL,
      version INTEGER NOT NULL, PRIMARY KEY (split, bid));
  `);
  const logged = new Set<Split>();

  return {
    add(split: Split, stoppedAt: Ms | null): string {
      const runId = randomUUID();
      db.prepare('INSERT INTO runs (run_id, split, stopped_at) VALUES (?, ?, ?)').run(runId, split, stoppedAt);
      db.prepare('DELETE FROM runs WHERE rowid <= (SELECT MAX(rowid) FROM runs) - ?').run(KEPT_RUNS);
      return runId;
    },
    logBids(run: Run): void {
      if (logged.has(run.split)) return;
      const entries = new Map(run.log.map((e) => [e.id, e]));
      const insert = db.prepare('INSERT INTO bid_log VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)');
      db.exec('BEGIN');
      for (const a of run.answers) {
        const e = entries.get(a.id)!;
        insert.run(run.split, a.id, e.house, e.bidder, e.amount, e.stamp, a.answeredAt, a.accepted ? 1 : 0, a.version);
      }
      db.exec('COMMIT');
      logged.add(run.split);
    },
    get(runId: string): StoredRun | null {
      const row = db.prepare('SELECT * FROM runs WHERE run_id = ?').get(runId);
      if (!row) return null;
      return {
        runId,
        split: row.split as Split,
        stoppedAt: row.stopped_at as Ms | null,
        sentAt: row.sent_at as string | null,
        record: row.record as string | null,
      };
    },
    /** Only the first send is kept. */
    send(runId: string, sentAt: string, record: string): void {
      db.prepare('UPDATE runs SET sent_at = ?, record = ? WHERE run_id = ? AND sent_at IS NULL').run(sentAt, record, runId);
    },
    sentCount: (): number => db.prepare('SELECT COUNT(*) AS n FROM runs WHERE sent_at IS NOT NULL').get()!.n as number,
  };
}

export type Store = ReturnType<typeof openStore>;
