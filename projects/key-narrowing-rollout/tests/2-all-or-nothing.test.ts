import { describe, expect, it } from "vitest";
import { call, credential, memory, one } from "./helpers.ts";

const three = `mutation Sync {
  a: publishPart(graph: "shop", environment: "staging", part: "catalog", schema: "type A { a: Int }") { version }
  b: publishPart(graph: "shop", environment: "staging", part: "search", schema: "type B { b: Int }") { version }
  c: publishPart(graph: "shop", environment: "prod", part: "search", schema: "type B { b: Int }") { version }
}`;

describe("2. all or nothing for changes, field by field for reads", () => {
  it("a forbidden third alias leaves everything unchanged", async () => {
    const store = memory(), before = store.dump("t");
    const r = await call(store, credential([one("schema.publish", "shop/staging/catalog", "shop/staging/search")]), three);
    expect(r.status).toBe(403);
    expect(r.body.data).toBeUndefined();
    expect(r.body.errors![0]).toMatchObject({ path: ["c"], extensions: { code: "FORBIDDEN", action: "schema.publish", resource: "shop/prod/search" } });
    expect(store.dump("t")).toEqual(before);
    expect(r.record!.refused).toEqual([["schema.publish", "shop/prod/search"]]);
  });

  it("the same operation runs when all three are allowed", async () => {
    const store = memory();
    const r = await call(store, credential([one("schema.publish", "shop/staging/catalog", "shop/staging/search", "shop/prod/search")]), three);
    expect(r.body).toEqual({ data: { a: { version: 2 }, b: { version: 2 }, c: { version: 2 } } });
  });

  it("a change that fails half way is undone, with its audit rows", async () => {
    const store = memory(), before = store.dump("t");
    const r = await call(store, credential(), `mutation {
      publishPart(graph: "shop", environment: "prod", part: "orders", schema: "type A { a: Int }") { version }
      deleteEnvironment(graph: "shop", name: "no-such") { deleted } }`);
    expect(r.body.errors).toHaveLength(1);
    expect(store.dump("t")).toEqual(before);
  });

  it("a forbidden field in a query is null, with its path, and the rest is answered", async () => {
    const r = await call(memory(), credential([one("usage.read", "shop/prod")]),
      `{ graph(id: "shop") { environment(name: "prod") { name usage { requests } part(name: "orders") { version schema } } } }`);
    expect(r.status).toBe(200);
    expect(r.body.data).toEqual({ graph: { environment: { name: "prod", usage: { requests: 0 }, part: { version: 1, schema: null } } } });
    expect(r.body.errors).toHaveLength(1);
    expect(r.body.errors![0]).toMatchObject({ path: ["graph", "environment", "part", "schema"], extensions: { code: "FORBIDDEN" } });
  });

  it("a list is decided item by item", async () => {
    const r = await call(memory(), credential([one("usage.read", "shop/prod")]), `{ graph(id: "shop") { environments { name usage { requests } } } }`);
    const envs = (r.body.data as any).graph.environments;
    expect(envs.find((e: any) => e.name === "prod").usage.requests).toBe(0);
    expect(envs.filter((e: any) => e.usage.requests === null)).toHaveLength(2);
    expect(r.record!.refused).toEqual([["usage.read", "shop/dev"], ["usage.read", "shop/staging"]]);
  });

  it("through a union and an interface the rule of the real type counts", async () => {
    const r = await call(memory(), credential([one("usage.read", "shop/prod")]), `{ find(text: "shop/prod") { __typename ... on Readable { ref document } } }`);
    const found = (r.body.data as any).find;
    expect(found.find((f: any) => f.ref === "usage:shop/prod").document).toMatch(/requests/);
    expect(found.filter((f: any) => f.__typename === "Part").every((f: any) => f.document === null)).toBe(true);
  });

  it("a change whose resource is known only while reading is refused before it starts", async () => {
    const store = memory(), before = store.dump("t");
    const r = await call(store, credential(), `mutation { createEnvironment(graph: "shop", name: "pr-9") { environment { graph { environments { usage { requests } } } } } }`);
    expect(r.status).toBe(403);
    expect(r.body.errors![0]!.extensions!.code).toBe("RESOURCE_UNKNOWN");
    expect(store.dump("t")).toEqual(before);
  });

  it("with an old list of revoked keys changes are refused and reads work", async () => {
    const store = memory();
    const { handleCall } = await import("../src/gateway/handle.ts");
    const base = { credential: credential(), variables: {}, agent: "t", now: 0 };
    expect((await handleCall({ ...base, listAgeMs: 31_000, query: three }, store)).body.errors![0]!.extensions!.code).toBe("REVOCATION_LIST_OLD");
    expect((await handleCall({ ...base, listAgeMs: 31_000, query: `{ graph(id: "shop") { id } }` }, store)).body.data).toBeTruthy();
    expect((await handleCall({ ...base, listAgeMs: 29_000, query: three }, store)).status).toBe(200);
    // A token ends after five minutes; a key without an end must not get longer.
    expect((await handleCall({ ...base, listAgeMs: 301_000, query: `{ graph(id: "shop") { id } }` }, store)).status).toBe(403);
  });
});
