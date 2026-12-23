import type { AddressInfo } from "node:net";
import { afterAll, beforeAll, describe, expect, it } from "vitest";
import { Ledger } from "../src/core/attribution.js";
import { offers } from "../src/core/catalog.js";
import { compare, decide, offline } from "../src/core/experiment.js";
import { search } from "../src/core/search.js";
import { createApp } from "../src/server/app.js";

const byId = (id: string) => offers.find((o) => o.id === id)!;

describe("search", () => {
  it("finds an offer by a word that appears only in the shopper search log", () => {
    expect(search("thermos", "guest", "A")).toHaveLength(0);
    expect(search("thermos", "guest", "B")[0].offer.id).toBe("k1");
  });
  it("personalizes only offers that already match", () => {
    const ids = search("coffee", "runner", "B").map((h) => h.offer.id);
    expect(ids.some((id) => id.startsWith("r"))).toBe(false);
    expect(search("shoes", "runner", "B")[0].boost).toBeGreaterThan(0);
  });
  it("ranks the judged searches better in B", () => {
    expect(offline("B").ndcg).toBeGreaterThan(offline("A").ndcg);
  });
  it("returns nothing for a blank or unknown query", () => {
    expect(search("  ", "guest", "B")).toHaveLength(0);
    expect(search("zzzz", "guest", "B")).toHaveLength(0);
  });
});

describe("attribution", () => {
  it("credits once, expires after the window and rejects unknown clicks", () => {
    const ledger = new Ledger(byId);
    const click = ledger.click("r1", "B");
    const order = { orderId: "o1", clickId: click.id, amount: 100, day: 7 };
    expect(ledger.postback(order)).toMatchObject({ status: "credited", cashback: 6, commission: 9 });
    expect(ledger.postback(order)).toMatchObject({ status: "duplicate", commission: 0 });
    expect(ledger.postback({ ...order, orderId: "o2", day: 8 }).status).toBe("expired");
    expect(ledger.postback({ ...order, clickId: "nope" }).status).toBe("unknown click");
  });
});

describe("verdict", () => {
  const arm = (clicks: number) => ({ sessions: 4000, clicks, orders: 100, commission: 0 });
  const orders = compare(arm(1), arm(1), "orders");
  it("waits for the planned sample and for more than chance", () => {
    const big = compare(arm(400), arm(600), "clicks");
    expect(decide(big, orders, 5, 1000, 4000).call).toBe("Keep running");
    expect(decide(big, orders, 5, 4000, 4000).call).toBe("Ship B");
    expect(decide(compare(arm(400), arm(405), "clicks"), orders, 5, 4000, 4000).call).toBe("Keep running");
    expect(decide(big, orders, 1500, 4000, 4000).call).toBe("Stop B");
  });
});

describe("api", () => {
  const server = createApp("dist/web");
  let base = "";
  beforeAll(async () => {
    await new Promise<void>((done) => server.listen(0, done));
    base = `http://127.0.0.1:${(server.address() as AddressInfo).port}`;
  });
  afterAll(() => void server.close());
  const post = (path: string, body: unknown) => fetch(base + path, { method: "POST", body: JSON.stringify(body) }).then((r) => r.json());

  it("runs the test to its planned size and reaches a verdict", async () => {
    let data;
    for (let i = 0; i < 4; i++) data = await post("/api/experiment/run", {});
    expect(data.arms.A.sessions).toBe(4000);
    expect(data.verdict.call).toBe("Ship B");
  });
  it("follows a click to a credited order", async () => {
    const click = await post("/api/click", { offerId: "r1", variant: "B" });
    expect((await post("/api/postback", { clickId: click.id })).status).toBe("credited");
    expect((await post("/api/postback", { clickId: click.id })).status).toBe("duplicate");
  });
  it("answers bad input without a server error", async () => {
    expect((await fetch(`${base}/api/click`, { method: "POST", body: "{" })).status).toBe(400);
    expect((await fetch(`${base}/api/click`, { method: "POST", body: '{"offerId":"x"}' })).status).toBe(404);
    expect((await fetch(`${base}/health`)).status).toBe(200);
  });
});
