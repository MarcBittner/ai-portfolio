import { createHash } from "node:crypto";
import pg from "pg";

export const APP_ROLE = "narrow_app";
const appPassword = (ownerUrl: string) => createHash("sha256").update(`${APP_ROLE}:${new URL(ownerUrl).password}`).digest("hex").slice(0, 32);

/** The gateways and control work as a role that cannot change or delete an audit row. */
export function appUrl(ownerUrl: string): string {
  const u = new URL(ownerUrl);
  u.username = APP_ROLE; u.password = appPassword(ownerUrl);
  return u.toString();
}
export function pool(url: string, max: number) {
  const p = new pg.Pool({ connectionString: url, max, connectionTimeoutMillis: 4000, idleTimeoutMillis: 30_000 });
  p.on("error", (e) => console.error(`database connection lost: ${e.message}`));
  return p;
}
export async function inTransaction<T>(p: pg.Pool, work: (c: pg.PoolClient) => Promise<T>): Promise<T> {
  const c = await p.connect();
  let broken: Error | undefined;
  try {
    await c.query("begin");
    const r = await work(c);
    await c.query("commit");
    return r;
  } catch (e) {
    await c.query("rollback").catch((x: Error) => { broken = x; });
    throw e;
  } finally { c.release(broken); }
}

const TABLES = `
create table org (id text primary key, created_at timestamptz not null default now(), seen_at timestamptz not null default now(),
  practice boolean not null default false, job_changed boolean not null default false);
create table graph (org text not null references org on delete cascade, id text not null, primary key (org, id));
create table environment (org text not null references org on delete cascade, graph text not null, name text not null, routing text not null,
  primary key (org, graph, name));
create table part (org text not null, graph text not null, environment text not null, name text not null, version int not null, schema text not null,
  changed_at timestamptz not null default now(), primary key (org, graph, environment, name),
  foreign key (org, graph, environment) references environment on delete cascade);
create table member (org text not null references org on delete cascade, email text not null, primary key (org, email));
create table reported_usage (org text not null references org on delete cascade, graph text not null, environment text not null, hour timestamptz not null,
  requests bigint not null, primary key (org, graph, environment, hour));

create table api_key (id text primary key, org text not null references org on delete cascade, name text not null, secret_hash text not null,
  customer boolean not null default true, state text not null default 'everything' check (state in ('everything','watching','narrowed','went back')),
  epoch int not null default 1, grants jsonb not null default '[]', revoked_at timestamptz, changed_at timestamptz not null default now(), unique (org, name));
create index on api_key (changed_at);
create table rollout (org text not null references org on delete cascade, key text not null, answers jsonb not null, watch_from timestamptz, watched_ms int not null default 0,
  primary key (org, key));
create table event (id bigint generated always as identity primary key, org text not null references org on delete cascade, at timestamptz not null default now(),
  key text, kind text not null, detail jsonb not null default '{}');
create index on event (org, id);

create table audit (id bigint generated always as identity primary key, org text not null references org on delete cascade, at timestamptz not null,
  action text not null, resource_type text not null, resource_id text not null, actor_type text not null, key_id text not null, graph_id text not null);
create index on audit (org, id);

create table call_shape (org text not null references org on delete cascade, id text not null, operation text not null, kind text not null, document text not null, pairs jsonb not null,
  primary key (org, id));
create table usage_hourly (org text not null, key text not null, agent text not null, hour timestamptz not null, shape text not null, calls int not null,
  primary key (org, key, agent, hour, shape), foreign key (org, shape) references call_shape on delete cascade);
create table report_stream (org text not null references org on delete cascade, gateway text not null, boot text not null, started_at timestamptz not null default now(),
  handled int not null default 0, received int not null default 0, lost int not null default 0, last_report_at timestamptz not null default now(), closed boolean not null default false,
  primary key (org, gateway, boot));
create table report_batch (org text not null, gateway text not null, boot text not null, no int not null, from_call int not null, to_call int not null,
  status text not null check (status in ('received','lost')), primary key (org, gateway, boot, no), foreign key (org, gateway, boot) references report_stream on delete cascade);
create table live_call (org text not null, gateway text not null, boot text not null, n int not null, at timestamptz not null, key text not null, agent text not null,
  shape text not null, epoch int not null, refused jsonb not null, would_refuse jsonb not null, decide_us int not null,
  primary key (org, gateway, boot, n), foreign key (org, shape) references call_shape on delete cascade);
create index on live_call (org, key, epoch, at);

create table revocation_feed (one boolean primary key default true check (one), published_at timestamptz not null);
create table signing_key (kid text primary key, jwk jsonb not null, created_at timestamptz not null default now());
create table meta (name text primary key, value text not null);
insert into revocation_feed (published_at) values ('-infinity');

create function remove_org(target text) returns void language sql security definer set search_path = public as $$
  delete from org where id = target and id <> 'template'
    and (practice or (created_at < now() - interval '1 hour' and seen_at < now() - interval '1 hour'))
$$;

grant usage on schema public to ${APP_ROLE};
grant select on all tables in schema public to ${APP_ROLE};
grant insert on all tables in schema public to ${APP_ROLE};
grant update, delete on environment, part, member, reported_usage, api_key, rollout, event, call_shape, usage_hourly, report_stream, report_batch, live_call, signing_key to ${APP_ROLE};
grant update (seen_at, job_changed) on org to ${APP_ROLE};
grant update on revocation_feed to ${APP_ROLE};
`;

/** Runs as the owner of the tables. Returns true when it made them. */
export async function migrate(ownerUrl: string): Promise<boolean> {
  const c = new pg.Client({ connectionString: ownerUrl });
  await c.connect();
  try {
    await c.query("select pg_advisory_lock(4711)");
    if ((await c.query("select to_regclass('public.org') is not null as there")).rows[0].there) return false;
    await c.query(`do $$ begin create role ${APP_ROLE} login password '${appPassword(ownerUrl)}'; exception when duplicate_object or unique_violation then null; end $$`);
    await c.query(`begin; ${TABLES} commit;`);
    return true;
  } finally { await c.end(); }
}
