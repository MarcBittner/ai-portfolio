import { afterAll, beforeAll, describe, expect, it } from "vitest";
import { startErp, type Erp } from "../src/erp.js";
import { AS_BUILT, HARDENED, type Settings } from "../src/node.js";
import { replay, runDay, view } from "../src/run.js";

let erp: Erp;
beforeAll(async () => { erp = await startErp({ slowMs: 600 }); });
afterAll(() => erp.close());

const run = async (s: Settings) => view(await runDay(erp, s, { timeoutMs: 200 }));
const row = (v: ReturnType<typeof view>, id: string) => v.orders.find((o) => o.id === id)!;

describe("the workflow as built", () => {
  it("bills twice after a timeout and after a resent webhook, and loses two orders", async () => {
    const v = await run(AS_BUILT);
    expect(row(v, "SO-1002").invoices).toBe(2);
    expect(row(v, "SO-1003").invoices).toBe(2);
    expect(row(v, "SO-1004").outcome).toBe("missing");
    expect(row(v, "SO-1005").outcome).toBe("missing");
    expect(v.verdict).toBe("unsafe");
    expect(v.billedExtra).toBe(1250 + 890);
  });
});

describe("the hardened node", () => {
  it("invoices every order once and parks the one with bad data", async () => {
    const v = await run(HARDENED);
    for (const id of ["SO-1001", "SO-1002", "SO-1003", "SO-1004", "SO-1006"]) expect(row(v, id).invoices).toBe(1);
    expect(row(v, "SO-1005").outcome).toBe("parked");
    expect(v.verdict).toBe("parked");
    expect(v.billedExtra).toBe(0);
  });

  it("keeps a parked order parked until the data is fixed, then creates it exactly once", async () => {
    const r = await runDay(erp, HARDENED, { timeoutMs: 200 });
    expect((await replay(r, "SO-1005", "")).status).toBe("parked");
    expect((await replay(r, "SO-1005", "US-47-2210")).status).toBe("created");
    await expect(replay(r, "SO-1005", "US-47-2210")).rejects.toThrow(/not in the error queue/);
    expect(row(view(r), "SO-1005").invoices).toBe(1);
    expect(view(r).verdict).toBe("ready");
  });

  it("does not let two clicks replay the same order at once", async () => {
    const r = await runDay(erp, { ...HARDENED, idempotencyKey: "none" }, { timeoutMs: 200 });
    const both = await Promise.allSettled([replay(r, "SO-1005", "US-47-2210"), replay(r, "SO-1005", "US-47-2210")]);
    expect(both.filter((b) => b.status === "rejected")).toHaveLength(1);
    expect(row(view(r), "SO-1005").invoices).toBe(1);
  });
});

describe("the error queue", () => {
  it("asks for a tax ID only where one is missing, and never overwrites one the shop has", async () => {
    const r = await runDay(erp, { ...HARDENED, retryWait: "immediate" }, { timeoutMs: 200 });
    expect(view(r).queue.map((q) => [q.orderId, q.needsTaxId])).toEqual([["SO-1004", false], ["SO-1005", true]]);
    await new Promise((done) => setTimeout(done, 1000));
    await replay(r, "SO-1004", "US-47-2210");
    expect(erp.invoices(r.id).find((i) => i.externalRef === "SO-1004")?.taxId).toBe("US-58-6630");
  });
});

describe("one setting wrong", () => {
  it("customer + amount as the key silently drops a real second order", async () => {
    const v = await run({ ...HARDENED, idempotencyKey: "customerAmount" });
    expect(row(v, "SO-1006").outcome).toBe("missing");
    expect(v.verdict).toBe("unsafe");
  });
  it("delivery id as the key misses a resent webhook", async () => {
    expect(row(await run({ ...HARDENED, idempotencyKey: "deliveryId" }), "SO-1003").invoices).toBe(2);
  });
  it("without a key, a lookup before retry does not stop two deliveries running at once", async () => {
    expect(row(await run({ ...HARDENED, idempotencyKey: "none" }), "SO-1003").invoices).toBe(2);
  });
  it("retrying a timeout without looking first bills twice", async () => {
    expect(row(await run({ ...HARDENED, onTimeout: "retry" }), "SO-1002").invoices).toBe(2);
  });
  it("retrying a rate limit at once loses the order", async () => {
    expect(row(await run({ ...HARDENED, retryWait: "immediate" }), "SO-1004").invoices).toBe(0);
  });
});
