import { randomBytes } from "node:crypto";
import type pg from "pg";
import { inTransaction } from "../db.ts";
import { runHistory } from "../callers/history.ts";
import { KEYS } from "../callers/programs.ts";
import { noAnswers, WINDOW, type Shape, type UsageRow } from "../evidence.ts";
import type { Grant } from "../grants.ts";
import { hashSecret, secretFor } from "../tokens.ts";

export const TEMPLATE = "template";

/** Run the callers through 90 days once. Every visitor gets a copy of the rows. */
export async function ensureTemplate(pool: pg.Pool): Promise<boolean> {
  if ((await pool.query("select 1 from org where id = $1", [TEMPLATE])).rowCount) return false;
  const h = await runHistory(TEMPLATE), p = h.platform;
  const shapes = [...new Map(h.usage.map((u) => [u.shape.id, u.shape])).values()];
  await inTransaction(pool, async (c) => {
    await c.query("insert into org (id) values ($1)", [TEMPLATE]);
    const put = async (sql: string, rows: unknown[]) => {
      for (let i = 0; i < rows.length; i += 2000) await c.query(sql, [TEMPLATE, JSON.stringify(rows.slice(i, i + 2000))]);
    };
    await put("insert into graph select $1, x from jsonb_array_elements_text($2) x", [...p.graphs.keys()]);
    await put("insert into environment select $1, graph, name, routing from jsonb_to_recordset($2) as x(graph text, name text, routing text)",
      [...p.graphs].flatMap(([graph, es]) => [...es].map(([name, e]) => ({ graph, name, routing: e.routing }))));
    await put(`insert into part select $1, graph, environment, name, version, schema, to_timestamp(${WINDOW.end / 1000}) from jsonb_to_recordset($2) as x(graph text, environment text, name text, version int, schema text)`,
      [...p.graphs].flatMap(([graph, es]) => [...es].flatMap(([environment, e]) => [...e.parts].map(([name, s]) => ({ graph, environment, name, ...s })))));
    await put("insert into member select $1, x from jsonb_array_elements_text($2) x", [...p.members]);
    await put("insert into reported_usage select $1, graph, environment, date_trunc('hour', to_timestamp(hour / 1000.0)), n from jsonb_to_recordset($2) as x(graph text, environment text, hour float8, n bigint)",
      [...p.usage].map(([k, n]) => ({ graph: k.split("/")[0], environment: k.split("/")[1], hour: WINDOW.end - 1, n })));
    await put("insert into call_shape select $1, id, operation, kind, document, pairs from jsonb_to_recordset($2) as x(id text, operation text, kind text, document text, pairs jsonb)", shapes);
    await put("insert into usage_hourly select $1, key, agent, to_timestamp(hour / 1000.0), shape, calls from jsonb_to_recordset($2) as x(key text, agent text, hour float8, shape text, calls int)",
      h.usage.map((u) => ({ ...u, shape: u.shape.id })));
    await put(`insert into audit (org, at, action, resource_type, resource_id, actor_type, key_id, graph_id)
      select $1, to_timestamp(at / 1000.0), action, "resourceType", "resourceId", "actorType", "keyId", "graphId"
      from jsonb_to_recordset($2) as x(at float8, action text, "resourceType" text, "resourceId" text, "actorType" text, "keyId" text, "graphId" text) order by at`, h.audit);
    await c.query("insert into meta values ('history calls', $1) on conflict do nothing", [String(h.calls)]);
  });
  return true;
}

const newId = () => randomBytes(9).toString("hex");

async function copyPlatform(c: pg.PoolClient, from: string, to: string) {
  await c.query("insert into graph select $2, id from graph where org = $1", [from, to]);
  await c.query("insert into environment select $2, graph, name, routing from environment where org = $1", [from, to]);
  await c.query("insert into part select $2, graph, environment, name, version, schema, changed_at from part where org = $1", [from, to]);
}

export async function createOrg(pool: pg.Pool, demoSecret: string): Promise<string> {
  const id = newId();
  await inTransaction(pool, async (c) => {
    await c.query("insert into org (id) values ($1)", [id]);
    await copyPlatform(c, TEMPLATE, id);
    await c.query("insert into member select $2, email from member where org = $1", [TEMPLATE, id]);
    await c.query("insert into reported_usage select $2, graph, environment, hour, requests from reported_usage where org = $1", [TEMPLATE, id]);
    await c.query("insert into call_shape select $2, id, operation, kind, document, pairs from call_shape where org = $1", [TEMPLATE, id]);
    await c.query("insert into usage_hourly select $2, key, agent, hour, shape, calls from usage_hourly where org = $1", [TEMPLATE, id]);
    await c.query(`insert into audit (org, at, action, resource_type, resource_id, actor_type, key_id, graph_id)
      select $2, at, action, resource_type, resource_id, actor_type, replace(key_id, $1 || '.', $2 || '.'), graph_id from audit where org = $1 order by id`, [TEMPLATE, id]);
    for (const name of KEYS) {
      await c.query("insert into api_key (id, org, name, secret_hash) values ($1,$2,$3,$4)", [`${id}.${name}`, id, name, hashSecret(secretFor(demoSecret, `${id}.${name}`))]);
      await c.query("insert into rollout (org, key, answers) values ($1,$2,$3)", [id, name, noAnswers()]);
    }
  });
  return id;
}

/** A copy of the platform with one key, to attack. The visitor's own organisation is not touched. */
export async function practiceOrg(pool: pg.Pool, demoSecret: string, from: string, key: string, grants: Grant[] | null): Promise<{ org: string; keyId: string; secret: string }> {
  const org = newId(), keyId = `${org}.${key}`, secret = secretFor(demoSecret, keyId);
  await inTransaction(pool, async (c) => {
    await c.query("insert into org (id, practice) values ($1, true)", [org]);
    await copyPlatform(c, from, org);
    await c.query("insert into api_key (id, org, name, secret_hash, state, grants) values ($1,$2,$3,$4,$5,$6)", [keyId, org, key, hashSecret(secret), grants ? "narrowed" : "everything", JSON.stringify(grants ?? [])]);
    await c.query("insert into rollout (org, key, answers) values ($1,$2,$3)", [org, key, noAnswers()]);
    // What the key did decides whether a refusal opens it again, so the copy needs it too.
    await c.query("insert into call_shape select $2, id, operation, kind, document, pairs from call_shape s where org = $1 and exists (select 1 from usage_hourly u where u.org = $1 and u.key = $3 and u.shape = s.id)", [from, org, key]);
    await c.query("insert into usage_hourly select distinct on (shape) $2, key, agent, hour, shape, calls from usage_hourly where org = $1 and key = $3", [from, org, key]);
  });
  return { org, keyId, secret };
}
export const removeOrg = (pool: pg.Pool, org: string) => pool.query("select remove_org($1)", [org]);
export async function removeOld(pool: pg.Pool) {
  await pool.query("select remove_org(id) from org where id <> $1 and ((created_at < now() - interval '1 hour' and seen_at < now() - interval '1 hour') or (practice and created_at < now() - interval '5 minutes'))", [TEMPLATE]);
}

/** The 90 days of one organisation, a row per day: the search needs days, not hours. */
export async function loadHistory(pool: pg.Pool, org: string): Promise<UsageRow[]> {
  const [{ rows: shapes }, { rows }] = await Promise.all([
    pool.query("select id, operation, kind, document, pairs from call_shape where org = $1", [org]),
    pool.query("select key, agent, min(hour) as hour, shape, sum(calls)::int as calls from usage_hourly where org = $1 and hour < $2 group by key, agent, date_trunc('day', hour, 'UTC'), shape order by 3", [org, new Date(WINDOW.end)]),
  ]);
  const by = new Map<string, Shape>(shapes.map((s) => [s.id, s]));
  return rows.map((r) => ({ key: r.key, agent: r.agent, hour: r.hour.getTime(), calls: r.calls, shape: by.get(r.shape)! }));
}
