import type { AddressInfo } from "node:net";
import pg from "pg";
import { afterAll, beforeAll, describe, expect, it } from "vitest";
import { createApp } from "../src/app.js";
import { orderPayload, sign } from "../src/shopify.js";
import { Store } from "../src/store.js";

const url = process.env.DATABASE_URL;

describe.skipIf(!url)("API against PostgreSQL", () => {
  const pool = new pg.Pool({ connectionString: url });
  const store = new Store(pool);
  let base = "";
  let close = () => {};

  beforeAll(async () => {
    await store.reset();
    const server = createApp(store, "test-secret").listen(0);
    base = `http://127.0.0.1:${(server.address() as AddressInfo).port}`;
    close = () => server.close();
  });
  afterAll(async () => {
    close();
    await pool.end();
  });

  const post = async (path: string, body: unknown, headers: Record<string, string> = {}) => {
    const res = await fetch(base + path, { method: "POST", headers: { "content-type": "application/json", ...headers }, body: JSON.stringify(body) });
    return { status: res.status, body: (await res.json()) as any };
  };
  const campaign = { category: "Bedding", minScore: 25, discountPct: 15, budgetUsd: 1500, holdoutPct: 20, channels: ["email", "app"] };

  it("previews, launches, simulates once and reports lift", async () => {
    const preview = await post("/api/preview", campaign);
    expect(preview.body.forecast.offered).toBeGreaterThan(20);
    expect(preview.body.forecast.held).toBeGreaterThan(5);
    const { body } = await post("/api/campaigns", campaign);
    expect((await post(`/api/campaigns/${body.id}/simulate`, {})).body.delivered).toBeGreaterThan(0);
    expect((await post(`/api/campaigns/${body.id}/simulate`, {})).status).toBe(409);
    const report = (await (await fetch(`${base}/api/campaigns/${body.id}`)).json()) as any;
    expect(report.report.offer.shoppers).toBe(preview.body.forecast.offered);
    expect(report.report.offer.orders).toBeGreaterThan(report.report.holdout.orders);
  });

  it("verifies the Shopify signature and stores a redelivered order once", async () => {
    const order = orderPayload({ id: 42, shopperId: 7, totalUsd: 50, discountUsd: 0, campaignId: null });
    const headers = { "x-shopify-webhook-id": "w-1", "x-shopify-hmac-sha256": sign(JSON.stringify(order), "test-secret") };
    const path = "/api/webhooks/shopify/orders-create";
    expect((await post(path, order, { ...headers, "x-shopify-hmac-sha256": "bad" })).status).toBe(401);
    expect((await post(path, order, headers)).body).toEqual({ stored: true });
    expect((await post(path, order, headers)).body).toEqual({ stored: false });
    expect((await pool.query("SELECT count(*)::int AS n FROM orders WHERE shopify_id = 42")).rows[0].n).toBe(1);
  });

  it("answers 400 for bad settings and 404 for a missing campaign", async () => {
    expect((await post("/api/preview", { category: "Cars" })).status).toBe(400);
    expect((await fetch(`${base}/api/campaigns/999999`)).status).toBe(404);
  });
});
