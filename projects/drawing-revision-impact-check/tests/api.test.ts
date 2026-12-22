import pg from "pg";
import type { AddressInfo } from "node:net";
import { afterAll, beforeAll, describe, expect, it } from "vitest";
import { createApp, schema } from "../src/app.js";
import { Store } from "../src/store.js";

const url = process.env.DATABASE_URL;

describe.skipIf(!url)("API on PostgreSQL", () => {
  const pool = new pg.Pool({ connectionString: url });
  const store = new Store(pool);
  let base = "";
  let close = () => {};
  beforeAll(async () => {
    await store.reset(schema());
    const server = createApp(store, undefined, () => undefined).listen(0);
    base = `http://127.0.0.1:${(server.address() as AddressInfo).port}`;
    close = () => server.close();
  });
  afterAll(async () => { close(); await pool.end(); });
  const post = (path: string, body: object) => fetch(base + path, { method: "POST", headers: { "content-type": "application/json" }, body: JSON.stringify(body) });
  const analysis = async () => (await fetch(base + "/api/analysis")).json() as Promise<any>;

  it("loads readings once, and re-sending the file changes nothing", async () => {
    const csv = "TS-1045,GROOVE_DEPTH,5.22";
    expect(await (await post("/api/measurements", { csv })).json()).toMatchObject({ accepted: 1, inserted: 0, updated: 1 });
    expect(await (await post("/api/measurements", { csv })).json()).toMatchObject({ updated: 0 });
    expect((await analysis()).parts.find((p: any) => p.serial === "TS-1045").disposition).toBe("pass");
  });

  it("refuses a bad drawing and keeps the stored one", async () => {
    const res = await post("/api/drawings/b", { dxf: "junk" });
    expect(res.status).toBe(422);
    expect((await analysis()).revB).toBe("B");
  });

  it("answers health and writes the template note without a model", async () => {
    expect((await fetch(base + "/health")).status).toBe(200);
    expect(await (await post("/api/note", {})).json()).toMatchObject({ source: "template" });
  });
});
