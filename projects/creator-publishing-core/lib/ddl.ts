// DDL matching lib/schema.ts, applied once on an empty in-process SQLite database.
// Timestamps are integer milliseconds; booleans are integer 0/1 (Drizzle boolean mode).
export const DDL = `
CREATE TABLE IF NOT EXISTS workspaces (
  id text PRIMARY KEY,
  name text NOT NULL,
  plan text NOT NULL DEFAULT 'starter',
  plan_started_at integer NOT NULL
);
CREATE TABLE IF NOT EXISTS members (
  id text PRIMARY KEY,
  workspace_id text NOT NULL,
  name text NOT NULL,
  email text NOT NULL,
  role text NOT NULL
);
CREATE TABLE IF NOT EXISTS sessions (
  token text PRIMARY KEY,
  member_id text NOT NULL,
  created_at integer NOT NULL,
  expires_at integer NOT NULL
);
CREATE TABLE IF NOT EXISTS channels (
  id text PRIMARY KEY,
  workspace_id text NOT NULL,
  platform text NOT NULL,
  handle text NOT NULL,
  connected integer NOT NULL DEFAULT 1
);
CREATE TABLE IF NOT EXISTS posts (
  id text PRIMARY KEY,
  workspace_id text NOT NULL,
  author_id text NOT NULL,
  title text NOT NULL,
  brief text NOT NULL DEFAULT '',
  caption text NOT NULL DEFAULT '',
  status text NOT NULL DEFAULT 'draft',
  scheduled_for integer,
  created_at integer NOT NULL,
  month_key text NOT NULL
);
CREATE TABLE IF NOT EXISTS post_targets (
  id text PRIMARY KEY,
  post_id text NOT NULL,
  channel_id text NOT NULL,
  platform text NOT NULL,
  status text NOT NULL DEFAULT 'pending',
  attempts integer NOT NULL DEFAULT 0,
  last_error text,
  published_at integer
);
CREATE TABLE IF NOT EXISTS invoices (
  id text PRIMARY KEY,
  workspace_id text NOT NULL,
  from_plan text NOT NULL,
  to_plan text NOT NULL,
  amount_cents integer NOT NULL,
  status text NOT NULL DEFAULT 'due',
  created_at integer NOT NULL,
  paid_at integer
);
CREATE TABLE IF NOT EXISTS billing_events (
  id text PRIMARY KEY,
  type text NOT NULL,
  workspace_id text NOT NULL,
  payload text NOT NULL,
  received_at integer NOT NULL
);
CREATE TABLE IF NOT EXISTS notifications (
  id text PRIMARY KEY,
  workspace_id text NOT NULL,
  member_id text NOT NULL,
  event text NOT NULL,
  title text NOT NULL,
  body text NOT NULL,
  channel text NOT NULL,
  read integer NOT NULL DEFAULT 0,
  dedupe_key text NOT NULL,
  created_at integer NOT NULL
);
CREATE UNIQUE INDEX IF NOT EXISTS notifications_dedupe ON notifications (dedupe_key);
CREATE TABLE IF NOT EXISTS notification_prefs (
  member_id text NOT NULL,
  event text NOT NULL,
  in_app integer NOT NULL DEFAULT 1,
  email integer NOT NULL DEFAULT 0,
  PRIMARY KEY (member_id, event)
);
CREATE TABLE IF NOT EXISTS job_runs (
  id integer PRIMARY KEY AUTOINCREMENT,
  workspace_id text NOT NULL,
  post_id text NOT NULL,
  target_id text NOT NULL,
  attempt integer NOT NULL,
  status text NOT NULL,
  error text,
  started_at integer NOT NULL
);
CREATE UNIQUE INDEX IF NOT EXISTS job_runs_target_attempt ON job_runs (target_id, attempt);
CREATE TABLE IF NOT EXISTS audit_log (
  id integer PRIMARY KEY AUTOINCREMENT,
  workspace_id text NOT NULL,
  member_id text,
  action text NOT NULL,
  detail text NOT NULL,
  created_at integer NOT NULL
);
`;

export const CLEAR_TABLES = `
DELETE FROM workspaces;
DELETE FROM members;
DELETE FROM sessions;
DELETE FROM channels;
DELETE FROM posts;
DELETE FROM post_targets;
DELETE FROM invoices;
DELETE FROM billing_events;
DELETE FROM notifications;
DELETE FROM notification_prefs;
DELETE FROM job_runs;
DELETE FROM audit_log;
`;
