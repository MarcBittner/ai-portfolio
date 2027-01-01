import pg from "pg";

export const databaseUrl = () => process.env.DATABASE_URL ?? "postgresql://postgres:postgres@127.0.0.1:5432/app";
export const pool = (max: number) => new pg.Pool({ connectionString: databaseUrl(), max });

export const SCHEMA = `
CREATE TABLE IF NOT EXISTS run (
  id text PRIMARY KEY, visitor text NOT NULL, threshold int NOT NULL, plan jsonb NOT NULL, state text NOT NULL,
  workers int NOT NULL DEFAULT 0, stops jsonb NOT NULL DEFAULT '[]', reviews jsonb NOT NULL DEFAULT '{}',
  packet jsonb, result jsonb, created timestamptz NOT NULL DEFAULT now());
CREATE TABLE IF NOT EXISTS attempt (
  seq bigserial PRIMARY KEY, run text NOT NULL REFERENCES run ON DELETE CASCADE, position int NOT NULL, worker int NOT NULL,
  reader text NOT NULL, source text NOT NULL, tokens_in int NOT NULL, tokens_out int NOT NULL, ms int NOT NULL,
  finished boolean NOT NULL DEFAULT false, accepted boolean NOT NULL DEFAULT false, lost boolean NOT NULL DEFAULT false, note text);`;
