import type { AddressInfo } from "node:net";
import pg from "pg";
import { afterAll, beforeAll, describe, expect, it } from "vitest";
import { createApp, schema } from "../src/app.js";
import { shopOrders } from "../src/connectors.js";
import { Store } from "../src/store.js";

const url = process.env.DATABASE_URL;

describe.skipIf(!url)("API against PostgreSQL", () => {
  const pool = new pg.Pool({ connectionString: url });
  const store = new Store(pool);
  const total = shopOrders(Date.now()).length;
  let base = "";
  let close = () => {};

  beforeAll(async () => {
    await store.reset(schema());
    const server = createApp(store).listen(0);
    base = `http://127.0.0.1:${(server.address() as AddressInfo).port}`;
    close = () => server.close();
  });
  afterAll(async () => {
    close();
    await pool.end();
  });

  const post = async (path: string) => {
    const res = await fetch(base + path, { method: "POST" });
    return { status: res.status, body: (await res.json()) as any };
  };

  it("resumes an import that stopped, without losing or repeating orders", async () => {
    const real = store.shop.orders.bind(store.shop);
    let calls = 0;
    store.shop.orders = async (cursor) => {
      if (++calls === 2) throw new Error("connection dropped");
      return real(cursor);
    };
    await expect(store.syncShop(async () => {})).rejects.toThrow("connection dropped");
    store.shop.orders = real;
    const out = await store.syncShop(async () => {});
    expect(out.added).toBe(total - 50);
    expect(out.retries).toBe(1);
    expect((await pool.query("SELECT count(*)::int AS n FROM orders")).rows[0].n).toBe(total);
  });

  it("adds nothing when Shopify is synced again", async () => {
    expect((await post("/api/connect/shopify")).body.result.added).toBe(0);
  });

  it("replaces restated ad spend instead of adding it twice", async () => {
    expect((await post("/api/connect/ads")).body.result).toMatchObject({ read: 150, added: 150, restated: 0 });
    expect((await post("/api/connect/ads")).body.result).toMatchObject({ added: 0, restated: 10 });
    expect((await pool.query("SELECT count(*)::int AS n FROM ad_spend")).rows[0].n).toBe(150);
  });

  it("reports a verdict per campaign and applies each action once", async () => {
    const before = (await (await fetch(`${base}/api/overview`)).json()) as any;
    expect(Object.fromEntries(before.report.campaigns.map((c: any) => [c.id, c.verdict]))).toEqual({
      "S-101": "keep", "S-102": "losing", "S-103": "out-of-stock", "G-201": "keep", "G-202": "untracked",
    });
    let last: any;
    for (const id of ["S-102", "S-103", "G-202", "winback"]) {
      last = await post(`/api/actions/${id}`);
      expect(last.status).toBe(200);
    }
    expect(last.body.overview.report.actions).toEqual([]);
    expect(store.ads.status("S-102")).toBe("paused");
    expect((await post("/api/actions/S-102")).status).toBe(409);
    const resynced = (await post("/api/connect/ads")).body.overview.report.campaigns;
    expect(resynced.find((c: any) => c.id === "G-202").verdict).toBe("waiting");
  });
});
