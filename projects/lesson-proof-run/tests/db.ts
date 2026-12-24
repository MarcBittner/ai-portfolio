import pg from "pg";
import { type Db, connect, migrate } from "../src/pipeline/db.ts";
import type { WriterRequest } from "../src/pipeline/writer.ts";
import { answerStored } from "../src/pipeline/writer-endpoint.ts";

export const root = new URL("..", import.meta.url).pathname;

/** A fresh database on the server that DATABASE_URL names. */
export async function freshDb(): Promise<{ db: Db; url: string; drop: () => Promise<void> }> {
  const base = process.env.DATABASE_URL;
  if (!base) throw new Error("These tests need a Postgres: set DATABASE_URL");
  const name = `proof_test_${process.pid}_${Math.random().toString(36).slice(2, 8)}`;
  const admin = new pg.Client({ connectionString: base });
  await admin.connect();
  await admin.query(`create database ${name}`);
  await admin.end();
  const u = new URL(base);
  u.pathname = `/${name}`;
  const db = connect(u.toString(), 12);
  await migrate(db, root);
  return { db, url: u.toString(), drop: async () => {
    await db.end();
    const c = new pg.Client({ connectionString: base });
    await c.connect();
    await c.query(`drop database if exists ${name} with (force)`);
    await c.end();
  } };
}

/** The same writer endpoint that the web app serves, on a free port. */
export function writerServer(db: Db, waitMs: number) {
  const server = Bun.serve({ port: 0, async fetch(req) {
    const { status, body } = await answerStored(db, (await req.json()) as WriterRequest, waitMs);
    return Response.json(body, { status });
  } });
  return { url: `http://127.0.0.1:${server.port}/`, stop: () => server.stop(true) };
}

export async function until(f: () => Promise<boolean>, ms: number, what: string) {
  const end = Date.now() + ms;
  while (Date.now() < end) {
    if (await f()) return;
    await Bun.sleep(40);
  }
  throw new Error(`timed out: ${what}`);
}
