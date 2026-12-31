import { DatabaseSync } from 'node:sqlite';
import { Cache } from './cache.ts';
import { GYM } from './clients.ts';
import type { ClientId, Member, Settings } from './types.ts';

export type Row = { row: number; line: string; status: 'taken' | 'joined' | 'held' | 'left_out'; reason: string; member: Member; held?: string };

export type Client = {
  settings: Settings;
  version: number;
  rows: Row[];
  ingested: boolean;
  released: { version: number; settings: Settings } | null;
};

const fresh = (s: Settings): Client => ({ settings: structuredClone(s), version: 1, rows: [], ingested: false, released: null });

export class Store {
  db = new DatabaseSync(':memory:');
  cache = new Cache<string>();
  clients: { gym: Client; spa: Client | null } = { gym: fresh(GYM), spa: null };

  constructor() {
    this.db.exec(`
      CREATE TABLE audit (seq INTEGER PRIMARY KEY, at TEXT, client TEXT, actor TEXT, event TEXT, detail TEXT);
      CREATE TABLE booking (client TEXT, member INTEGER, slot TEXT, PRIMARY KEY (client, member));
      CREATE TABLE freeze (client TEXT, member INTEGER, months INTEGER, PRIMARY KEY (client, member));
      CREATE TABLE refund (client TEXT, member INTEGER, amount INTEGER);
      CREATE TABLE outbox (client TEXT, member INTEGER, channel TEXT, body TEXT);
      CREATE TABLE approval (id INTEGER PRIMARY KEY, client TEXT, member INTEGER, tool TEXT, args TEXT, status TEXT);
    `);
  }

  startSpa(): Client {
    this.clients.spa ??= fresh(GYM);
    return this.clients.spa;
  }

  client(id: ClientId): Client {
    const c = this.clients[id];
    if (!c) throw new Fault('client', 'start the second client first');
    return c;
  }

  log(client: ClientId, actor: string, event: string, detail: unknown): void {
    this.db.prepare('INSERT INTO audit (at, client, actor, event, detail) VALUES (?,?,?,?,?)')
      .run(new Date().toISOString(), client, actor, event, JSON.stringify(detail));
    this.db.prepare('DELETE FROM audit WHERE seq <= (SELECT max(seq) - 3000 FROM audit)').run();
  }

  all<T>(sql: string, ...p: (string | number)[]): T[] {
    return this.db.prepare(sql).all(...p) as T[];
  }

  auditLines(): string {
    return this.all<{ seq: number; at: string; client: string; actor: string; event: string; detail: string }>('SELECT * FROM audit ORDER BY seq')
      .map((r) => JSON.stringify({ ...r, detail: JSON.parse(r.detail) })).join('\n') + '\n';
  }
}

export class Fault extends Error {
  field: string;
  constructor(field: string, message: string) { super(message); this.field = field; }
}
