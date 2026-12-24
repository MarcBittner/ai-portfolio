import type pg from "pg";
import { inTransaction } from "../db.ts";
import { Changes, Platform, type Actor, type AuditEntry, type AuditRow, type Store, type Write } from "./store.ts";

type Q = pg.Pool | pg.PoolClient;

export async function loadPlatform(q: Q, org: string): Promise<Platform> {
  const { rows } = await q.query(`select
    (select coalesce(json_agg(id), '[]') from graph where org = $1) graphs,
    (select coalesce(json_agg(json_build_array(graph, name, routing)), '[]') from environment where org = $1) environments,
    (select coalesce(json_agg(json_build_array(graph, environment, name, version, schema)), '[]') from part where org = $1) parts,
    (select coalesce(json_agg(email), '[]') from member where org = $1) members,
    (select coalesce(json_agg(id), '[]') from api_key where org = $1 and revoked_at is null) keys,
    (select coalesce(json_agg(json_build_array(graph, environment, n)), '[]') from (select graph, environment, sum(requests)::bigint n from reported_usage where org = $1 group by 1, 2) u) usage`, [org]);
  const r = rows[0], p = new Platform();
  for (const g of r.graphs) p.graphs.set(g, new Map());
  for (const [g, e, routing] of r.environments) p.graphs.get(g)!.set(e, { routing, parts: new Map() });
  for (const [g, e, n, version, schema] of r.parts) p.graphs.get(g)!.get(e)!.parts.set(n, { version, schema });
  p.members = new Set(r.members); p.keys = new Set(r.keys);
  for (const [g, e, n] of r.usage) p.usage.set(`${g}/${e}`, n);
  return p;
}

function save(c: Q, org: string, w: Write, now: Date) {
  switch (w.t) {
    case "part": return c.query(`insert into part values ($1,$2,$3,$4,$5,$6,$7) on conflict (org, graph, environment, name) do update set version = $5, schema = $6, changed_at = $7`, [org, w.graph, w.environment, w.part, w.version, w.schema, now]);
    case "environment+": return c.query("insert into environment values ($1,$2,$3,$4)", [org, w.graph, w.environment, w.routing]);
    case "environment-": return c.query("delete from environment where org = $1 and graph = $2 and name = $3", [org, w.graph, w.environment]);
    case "routing": return c.query("update environment set routing = $4 where org = $1 and graph = $2 and name = $3", [org, w.graph, w.environment, w.routing]);
    case "member": return c.query("insert into member values ($1,$2) on conflict do nothing", [org, w.email]);
    // Nobody is shown the secret of a key made in this demo, so no usable hash is kept.
    case "key+": return c.query("insert into api_key (id, org, name, secret_hash, customer) values ($1,$2,$3,'none',false)", [w.id, org, w.name]);
    case "key-": return c.query("with k as (update api_key set revoked_at = now(), changed_at = now() where id = $1 and org = $2 returning id) select pg_notify('key_changed', id) from k", [w.id, org]);
    case "usage": return c.query(`insert into reported_usage values ($1,$2,$3,date_trunc('hour', $5::timestamptz),$4)
      on conflict (org, graph, environment, hour) do update set requests = reported_usage.requests + excluded.requests`, [org, w.graph, w.environment, w.requests, now]);
  }
}

export const writeAudit = (c: Q, org: string, a: AuditRow) =>
  c.query("insert into audit (org, at, action, resource_type, resource_id, actor_type, key_id, graph_id) values ($1,$2,$3,$4,$5,$6,$7,$8)",
    [org, new Date(a.at), a.action, a.resourceType, a.resourceId, a.actorType, a.keyId, a.graphId]);

export class PgStore implements Store {
  private pool: pg.Pool;
  constructor(pool: pg.Pool) { this.pool = pool; }
  read(org: string) { return loadPlatform(this.pool, org); }
  async auditLog(org: string, first: number): Promise<AuditEntry[]> {
    const { rows } = await this.pool.query("select at, action, resource_id, key_id from audit where org = $1 order by id desc limit $2", [org, first]);
    return rows.map((r) => ({ at: r.at.toISOString(), action: r.action, resource: r.resource_id, actor: r.key_id }));
  }
  /** The change and its audit rows are one transaction: if a row cannot be written, the change did not happen. */
  change<T>(actor: Actor, work: (c: Changes) => Promise<{ keep: boolean; value: T }>): Promise<T> {
    return inTransaction(this.pool, async (c) => {
      await c.query("select pg_advisory_xact_lock(hashtext($1))", [actor.org]);
      const changes = new Changes(await loadPlatform(c, actor.org), actor);
      const { keep, value } = await work(changes);
      if (keep) {
        for (const w of changes.writes) await save(c, actor.org, w, new Date(actor.now));
        for (const a of changes.audit) await writeAudit(c, actor.org, a);
      }
      return value;
    });
  }
}
