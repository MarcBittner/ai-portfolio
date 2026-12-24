import { PrismaPg } from '@prisma/adapter-pg';
import pg from 'pg';
import { PrismaClient } from './generated/client.js';

export type Db = PrismaClient;

/** One process's own connection. `kill` ends it the way a dead process does: PostgreSQL rolls back what was open. */
export interface Connection {
  db: Db;
  kill(): Promise<void>;
  giveBack(): void;
}

export class Connections {
  private readonly idle: Connection[] = [];
  constructor(private readonly url: string) {}

  take(): Connection {
    return this.idle.pop() ?? this.open();
  }
  private open(): Connection {
    // The breaker kills workers, never the database server, so a commit need not wait for the disk.
    const pool = new pg.Pool({ connectionString: this.url, max: 1, options: '-c synchronous_commit=off' });
    pool.on('error', () => {});
    const clients = new Set<pg.PoolClient>();
    pool.on('connect', (client) => {
      clients.add(client);
      client.on('error', () => {});
    });
    const db = new PrismaClient({ adapter: new PrismaPg(pool), transactionOptions: { maxWait: 10_000, timeout: 10_000 } });
    const connection: Connection = {
      db,
      // Resolves when the server has closed its side, which it does after the rollback.
      kill: async () => {
        await Promise.all([...clients].map((c) => c.end().catch(() => {})));
        // Only memory is left. Without this, timers keep each dead worker's client for ten seconds.
        void db.$disconnect().catch(() => {});
        void pool.end().catch(() => {});
      },
      giveBack: () => void this.idle.push(connection),
    };
    return connection;
  }
  async close(): Promise<void> {
    await Promise.all(this.idle.splice(0).map((c) => c.kill()));
  }
}

export const databaseUrl = () => {
  const url = process.env.DATABASE_URL;
  if (!url) throw new Error('Set DATABASE_URL to a PostgreSQL database with the migrations applied.');
  return url;
};

let shared: Connections | null = null;
export const sharedConnections = () => (shared ??= new Connections(databaseUrl()));
