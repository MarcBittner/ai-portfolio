import Database from "better-sqlite3";
import type { Comic } from "./model";
import { SAMPLE } from "./sample";
import { parseComic, review, type Issue } from "./validate";

export interface Draft { revision: number; comic: Comic }
export interface Episode { number: number; sourceRevision: number; publishedAt: string; comic: Comic }

export class StaleRevision extends Error {
  constructor(public current: Draft) {
    super(`Someone else saved revision ${current.revision}`);
  }
}
export class NotPublishable extends Error {
  constructor(public issues: Issue[]) {
    super("Fix the errors before publishing");
  }
}

export function openStore(path: string) {
  const db = new Database(path);
  db.pragma("journal_mode = WAL");
  db.exec(`
    CREATE TABLE IF NOT EXISTS draft (id INTEGER PRIMARY KEY CHECK (id = 1), revision INTEGER NOT NULL, doc TEXT NOT NULL);
    CREATE TABLE IF NOT EXISTS episode (number INTEGER PRIMARY KEY, source_revision INTEGER NOT NULL UNIQUE, published_at TEXT NOT NULL, doc TEXT NOT NULL);
  `);
  db.prepare("INSERT OR IGNORE INTO draft VALUES (1, 1, ?)").run(JSON.stringify(SAMPLE));

  const draft = (): Draft => {
    const row = db.prepare("SELECT revision, doc FROM draft WHERE id = 1").get() as { revision: number; doc: string };
    return { revision: row.revision, comic: JSON.parse(row.doc) };
  };
  const toEpisode = (r: { number: number; source_revision: number; published_at: string; doc: string }): Episode => ({
    number: r.number, sourceRevision: r.source_revision, publishedAt: r.published_at, comic: JSON.parse(r.doc),
  });
  const episodes = (): Episode[] => (db.prepare("SELECT * FROM episode ORDER BY number").all() as Parameters<typeof toEpisode>[0][]).map(toEpisode);

  return {
    draft,
    episodes,
    save(baseRevision: unknown, input: unknown): Draft {
      const comic = parseComic(input);
      const done = db.prepare("UPDATE draft SET revision = revision + 1, doc = ? WHERE id = 1 AND revision = ?")
        .run(JSON.stringify(comic), Number(baseRevision));
      if (!done.changes) throw new StaleRevision(draft());
      return draft();
    },
    /** Publishing the same revision twice returns the episode that already exists. */
    publish(revision: unknown): { episode: Episode; created: boolean } {
      return db.transaction(() => {
        const current = draft();
        if (Number(revision) !== current.revision) throw new StaleRevision(current);
        const existing = episodes().find((e) => e.sourceRevision === current.revision);
        if (existing) return { episode: existing, created: false };
        const errors = review(current.comic).filter((i) => i.level === "error");
        if (errors.length) throw new NotPublishable(errors);
        db.prepare("INSERT INTO episode (source_revision, published_at, doc) VALUES (?, ?, ?)")
          .run(current.revision, new Date().toISOString(), JSON.stringify(current.comic));
        return { episode: episodes().at(-1)!, created: true };
      }).immediate();
    },
    reset(): Draft {
      db.transaction(() => {
        db.prepare("DELETE FROM episode").run();
        db.prepare("UPDATE draft SET revision = revision + 1, doc = ? WHERE id = 1").run(JSON.stringify(SAMPLE));
      })();
      return draft();
    },
  };
}

let shared: ReturnType<typeof openStore> | undefined;
export const store = () => (shared ??= openStore(process.env.COMIC_DB ?? "comic.db"));
