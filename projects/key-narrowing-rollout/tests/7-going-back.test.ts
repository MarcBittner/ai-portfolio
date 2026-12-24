import { afterAll, beforeAll, describe, expect, it } from "vitest";
import { createGateway } from "../src/gateway/server.ts";
import { SYNC_JOB_CHANGED } from "../src/callers/programs.ts";
import { keyRows, watch } from "../src/control/rollout.ts";
import { freshDatabase } from "./pg.ts";
import { listen, smallOrg, TOKEN, until } from "./platform.ts";
import type { Grant } from "../src/grants.ts";

const narrow: Grant[] = [{ action: "schema.publish", kind: "list", resources: ["shop/staging/catalog", "shop/staging/search"] }];
const variables = { catalog: "type A { a: Int }", search: "type B { b: Int }" };

describe("7 and 8. going back, and the audit log", () => {
  let db: Awaited<ReturnType<typeof freshDatabase>>, a: Awaited<ReturnType<typeof createGateway>>, b: typeof a, urls: string[];
  const send = async (url: string, raw: string, query: string, vars: unknown = {}) => {
    const r = await fetch(`${url}/graphql`, { method: "POST", headers: { "content-type": "application/json", "x-api-key": raw }, body: JSON.stringify({ query, variables: vars }) });
    return { status: r.status, state: r.headers.get("x-key-state"), body: (await r.json()) as any };
  };
  const versions = async (org: string) => (await db.owner.query("select graph || '/' || environment || '/' || name as r, version from part where org = $1 and version > 1 order by 1", [org])).rows;
  const audit = async (org: string, action?: string) => (await db.owner.query("select count(*)::int n from audit where org = $1 and ($2::text is null or action = $2)", [org, action ?? null])).rows[0].n;
  beforeAll(async () => {
    db = await freshDatabase();
    await db.app.query("update revocation_feed set published_at = now() + interval '1 hour'");
    const o = { databaseUrl: db.appUrl, controlUrl: "http://127.0.0.1:1", internalToken: TOKEN };
    a = await createGateway({ name: "A", ...o }); b = await createGateway({ name: "B", ...o });
    urls = [await listen(a.app), await listen(b.app)];
  });
  afterAll(async () => { await a.stop(); await b.stop(); await db.drop(); });

  it("a refusal nobody expected puts the key back; the next call works, at both gateways", async () => {
    const k = await smallOrg(db.app, "back1", "sync", "narrowed", narrow);
    const first = await send(urls[0]!, k.raw, SYNC_JOB_CHANGED, variables);
    expect(first).toMatchObject({ status: 403, state: "went back" });
    expect(first.body.errors[0]).toMatchObject({ path: ["live"], extensions: { resource: "shop/prod/search", line: 4 } });
    expect(await versions("back1")).toEqual([]);
    expect(await audit("back1", "schema.publish")).toBe(0);

    expect((await send(urls[0]!, k.raw, SYNC_JOB_CHANGED, variables)).status).toBe(200);
    await until(async () => b.directory.applied.get(k.id)?.epoch !== 1);
    expect((await send(urls[1]!, k.raw, SYNC_JOB_CHANGED, variables)).status).toBe(200);
    expect(await versions("back1")).toEqual([{ r: "shop/prod/search", version: 3 }, { r: "shop/staging/catalog", version: 3 }, { r: "shop/staging/search", version: 3 }]);
    const { rows: [e] } = await db.owner.query("select detail from event where org = 'back1' and kind = 'went back'");
    expect(e.detail.refusals).toEqual([{ pair: ["schema.publish", "shop/prod/search"], path: ["live"], line: 4 }]);
    expect(e.detail.backAt - e.detail.refusedAt).toBeLessThan(2000);
  });

  it("many refusals at once, at both gateways, give one switch", async () => {
    const k = await smallOrg(db.app, "back2", "sync", "narrowed", narrow);
    await Promise.all(urls.map((u) => send(u, k.raw, `{ graph(id: "shop") { id } }`)));
    const all = await Promise.all(Array.from({ length: 12 }, (_, i) => send(urls[i % 2]!, k.raw, SYNC_JOB_CHANGED, variables)));
    expect(all.filter((r) => r.state === "went back" && r.status === 403)).toHaveLength(1);
    expect((await db.owner.query("select state, epoch from api_key where id = $1", [k.id])).rows).toEqual([{ state: "went back", epoch: 2 }]);
    expect((await db.owner.query("select count(*)::int n from event where org = 'back2' and kind = 'went back'")).rows[0].n).toBe(1);
    expect(await audit("back2", "key.went_back")).toBe(1);
  });

  it("a refused read puts the key back too, and the answer still has the rest", async () => {
    const k = await smallOrg(db.app, "back3", "sync", "narrowed", narrow);
    const r = await send(urls[0]!, k.raw, `{ graph(id: "shop") { id environment(name: "prod") { usage { requests } } } }`);
    expect(r).toMatchObject({ status: 200, state: "went back", body: { data: { graph: { id: "shop", environment: { usage: { requests: null } } } } } });
  });

  it("what the old key could not do either does not open it", async () => {
    const k = await smallOrg(db.app, "back4", "sync", "narrowed", narrow);
    expect((await send(urls[0]!, k.raw, `mutation { publishPart(graph: "shop", environment: "nowhere", part: "search", schema: "type A { a: Int }") { version } }`)).state).toBe("nothing to do");
  });

  it("a dangerous action the key never did keeps it narrow", async () => {
    const k = await smallOrg(db.app, "back5", "sync", "narrowed", narrow);
    expect(await send(urls[0]!, k.raw, `mutation { deleteEnvironment(graph: "shop", name: "prod") { deleted } }`)).toMatchObject({ status: 403, state: "kept narrow" });
    expect(await send(urls[0]!, k.raw, `mutation { deleteEnvironment(graph: "shop", name: "prod") { deleted } }`)).toMatchObject({ status: 403 });
    expect((await db.owner.query("select state from api_key where id = $1", [k.id])).rows[0].state).toBe("narrowed");
  });

  it("a key that deletes previews every day is not opened by an attempt to delete production", async () => {
    const mine: Grant[] = [{ action: "environment.delete", kind: "prefix", resources: ["shop/pr-"] }];
    const k = await smallOrg(db.app, "back6", "preview", "narrowed", mine), attack = `mutation { deleteEnvironment(graph: "shop", name: "prod") { deleted } }`;
    await db.app.query("insert into call_shape values ('back6', 's1', 'ClosePreview', 'mutation', 'mutation { x }', '[[\"environment.delete\", \"shop/pr-1\"]]')");
    await db.app.query("insert into usage_hourly values ('back6', 'preview', 'preview-bot/2.0', now(), 's1', 90)");
    expect(await send(urls[0]!, k.raw, attack)).toMatchObject({ status: 403, state: "kept narrow" });
    expect((await send(urls[1]!, k.raw, attack)).status).toBe(403);
    expect((await db.owner.query("select 1 from environment where org = 'back6' and graph = 'shop' and name = 'prod'")).rowCount).toBe(1);
  });

  it("a person can give a narrowed key its old rights back by hand", async () => {
    const k = await smallOrg(db.app, "back7", "sync", "narrowed", narrow), [row] = await keyRows(db.app, "back7", "sync");
    await watch(db.app, "back7", row!, { advice: "narrow", proposal: [], questions: [], offers: [] } as any);
    expect(await send(urls[0]!, k.raw, SYNC_JOB_CHANGED, variables)).toMatchObject({ status: 200, state: "watching" });
  });

  it("8. if the audit row cannot be written, the change does not happen", async () => {
    const k = await smallOrg(db.app, "audit1");
    const q = `mutation { publishPart(graph: "shop", environment: "prod", part: "orders", schema: "type A { a: Int }") { version } }`;
    await db.owner.query("alter table audit add constraint no_more check (org <> 'audit1') not valid");
    const r = await send(urls[0]!, k.raw, q);
    expect(r.status).toBe(500);
    expect(await versions("audit1")).toEqual([]);
    await db.owner.query("alter table audit drop constraint no_more");
    expect((await send(urls[0]!, k.raw, q)).body.data.publishPart.version).toBe(2);
    expect(await audit("audit1")).toBe(1);
  });

  it("8. the application's role cannot change, delete or empty the audit log", async () => {
    for (const sql of ["update audit set action = 'x'", "delete from audit", "truncate audit", "delete from org", "drop table audit", "alter table audit disable trigger all"]) {
      await expect(db.app.query(sql), sql).rejects.toThrow(/permission denied|must be owner/);
    }
    await db.app.query("select remove_org('audit1')");
    expect(await audit("audit1")).toBe(1);
  });
});
