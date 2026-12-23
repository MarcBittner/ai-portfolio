import { afterAll, beforeAll, beforeEach, describe, expect, it } from "vitest";
import { AddressInfo } from "node:net";
import { app } from "../server/app.js";
import { Store } from "../server/store.js";

const store = new Store();
const server = app(store, "/nonexistent");
let base = "";
beforeAll(async () => {
  await new Promise<void>((r) => server.listen(0, r));
  base = `http://127.0.0.1:${(server.address() as AddressInfo).port}`;
});
afterAll(() => { server.close(); });
beforeEach(() => store.reset());

const post = (path: string, body: unknown) => fetch(base + path, { method: "POST", body: JSON.stringify(body) });
const publish = (dealerId: string) => post("/api/release/publish", { dealerId, candidate: "2026.2" });

describe("release gate", () => {
  it("blocks a dealer until every breaking design is pinned, and leaves other dealers alone", async () => {
    expect((await publish("harbor")).status).toBe(409);
    const report = store.releaseCheck("2026.2").find((r) => r.dealer.id === "harbor")!;
    for (const row of report.rows.filter((r) => r.breaks.length)) await post("/api/release/pin", { dealerId: "harbor", id: row.id });
    expect((await publish("harbor")).status).toBe(200);
    expect(store.dealer("harbor").live).toBe("2026.2");
    expect(store.dealer("mesa").live).toBe("2026.1");
    for (const s of store.designs("harbor")) expect(s.quote.problems).toEqual([]);
  });
});

describe("tenants and privacy", () => {
  it("hides one dealer's design from another", async () => {
    expect((await fetch(`${base}/api/export?dealer=mesa&id=D-101`)).status).toBe(404);
    expect((await post("/api/erase", { dealerId: "mesa", id: "D-101" })).status).toBe(404);
  });
  it("erases the person and keeps the design", async () => {
    expect((await post("/api/erase", { dealerId: "harbor", id: "D-101" })).status).toBe(200);
    const after = store.design("harbor", "D-101");
    expect(after.homeowner).toBeNull();
    expect(after.design.sections.length).toBeGreaterThan(0);
    expect(JSON.stringify(store.audit)).not.toContain("Rivera");
  });
  it("refuses to save an unbuildable design", async () => {
    const design = { wallWidth: 72, height: 96, depth: 14, sections: [{ kind: "long-hang", width: 24 }] };
    expect((await post("/api/designs", { dealerId: "harbor", design })).status).toBe(422);
    expect((await post("/api/quote", { dealerId: "harbor", design: null })).status).toBe(422);
  });
});
