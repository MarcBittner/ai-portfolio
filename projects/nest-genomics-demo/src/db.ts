import { Injectable, OnModuleDestroy, OnModuleInit } from '@nestjs/common';
import { Pool, PoolClient, QueryResultRow } from 'pg';

const SCHEMA = `
CREATE TABLE IF NOT EXISTS sessions (
  sid text PRIMARY KEY, created_at timestamptz NOT NULL DEFAULT now(), lab_fail_next int NOT NULL DEFAULT 0);
CREATE TABLE IF NOT EXISTS patients (
  sid text NOT NULL, id text NOT NULL, name text NOT NULL, age int NOT NULL, sex text NOT NULL,
  reasons jsonb NOT NULL, consented_at timestamptz, consented_by text, PRIMARY KEY (sid, id));
CREATE TABLE IF NOT EXISTS orders (
  sid text NOT NULL, id text NOT NULL, patient_id text NOT NULL, lab_code text NOT NULL, status text NOT NULL,
  idempotency_key text NOT NULL, lab_ref text, attempts int NOT NULL DEFAULT 0, last_error text,
  outbox_status text NOT NULL DEFAULT 'pending', created_at timestamptz NOT NULL,
  PRIMARY KEY (sid, id), UNIQUE (sid, idempotency_key));
CREATE UNIQUE INDEX IF NOT EXISTS orders_lab_ref ON orders (sid, lab_ref);
CREATE TABLE IF NOT EXISTS order_events (
  seq bigserial PRIMARY KEY, sid text NOT NULL, order_id text NOT NULL, at timestamptz NOT NULL,
  from_status text, to_status text NOT NULL, note text NOT NULL);
CREATE INDEX IF NOT EXISTS order_events_order ON order_events (sid, order_id);
CREATE TABLE IF NOT EXISTS results (
  sid text NOT NULL, id text NOT NULL, lab_code text NOT NULL, external_id text NOT NULL, lab_ref text NOT NULL,
  order_id text, patient_hint text, summary text NOT NULL, payload jsonb NOT NULL, received_at timestamptz NOT NULL,
  PRIMARY KEY (sid, id), UNIQUE (sid, lab_code, external_id));
CREATE TABLE IF NOT EXISTS webhook_log (
  seq bigserial PRIMARY KEY, sid text NOT NULL, at timestamptz NOT NULL, lab_code text NOT NULL,
  external_id text, http_status int NOT NULL, outcome text NOT NULL);
CREATE INDEX IF NOT EXISTS webhook_log_sid ON webhook_log (sid);
CREATE SEQUENCE IF NOT EXISTS result_seq START 1000;
CREATE TABLE IF NOT EXISTS ehr_reports (
  sid text NOT NULL, id text NOT NULL, patient_id text NOT NULL, order_id text NOT NULL, result_id text NOT NULL,
  report jsonb NOT NULL, delivered_at timestamptz NOT NULL, PRIMARY KEY (sid, id), UNIQUE (sid, result_id));
`;

export const SESSION_TABLES = ['patients', 'orders', 'order_events', 'results', 'webhook_log', 'ehr_reports'];

@Injectable()
export class DbService implements OnModuleInit, OnModuleDestroy {
  readonly pool = new Pool(process.env.DATABASE_URL ? { connectionString: process.env.DATABASE_URL, max: 10 } : { max: 10 });

  async onModuleInit(): Promise<void> {
    const c = await this.pool.connect();
    try {
      await c.query('SELECT pg_advisory_lock(727001)');
      if (process.env.DEMO_RESET_DB === '1') await c.query('DROP SCHEMA public CASCADE; CREATE SCHEMA public');
      await c.query(SCHEMA);
      await c.query('SELECT pg_advisory_unlock(727001)');
    } finally {
      c.release();
    }
  }

  async onModuleDestroy(): Promise<void> {
    await this.pool.end();
  }

  async q<T extends QueryResultRow = any>(text: string, params: unknown[] = []): Promise<T[]> {
    return (await this.pool.query<T>(text, params)).rows;
  }

  async tx<T>(fn: (c: PoolClient) => Promise<T>): Promise<T> {
    const c = await this.pool.connect();
    try {
      await c.query('BEGIN');
      const out = await fn(c);
      await c.query('COMMIT');
      return out;
    } catch (e) {
      await c.query('ROLLBACK');
      throw e;
    } finally {
      c.release();
    }
  }
}
