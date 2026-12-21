import { totals } from "@/lib/domain";
import { validateOwnership, TABLES } from "@/lib/governance";
import { mergeInto } from "@/lib/merge";
import { normalizeDeal } from "@/lib/normalize";
import { newWarehouse, runBatch } from "@/lib/pipeline";
import { DashboardFilter } from "@/lib/schemas";
import { freshState } from "@/lib/store";
import { syncToReadModel } from "@/lib/sync";

describe("idempotent MERGE", () => {
  it("replaying an export changes nothing in any table or in the read model", () => {
    const s = freshState();
    runBatch(s.warehouse, "export-2", "mock");
    syncToReadModel(s.warehouse, s.readModel);
    const before = JSON.stringify(s.readModel.gold);
    const again = runBatch(s.warehouse, "export-2", "mock");
    const sync = syncToReadModel(s.warehouse, s.readModel);
    expect(again.changed).toBe(0);
    expect(again.replay).toBe(true);
    expect(sync.deals.inserted + sync.deals.updated + sync.gold.inserted + sync.gold.updated).toBe(0);
    expect(JSON.stringify(s.readModel.gold)).toBe(before);
  });

  it("export 2 updates changed deals, inserts new ones and quarantines the invalid row", () => {
    const w = newWarehouse();
    runBatch(w, "export-1", "mock");
    const second = runBatch(w, "export-2", "mock");
    const deals = second.steps.find((x) => x.table === "silver_deals")!.result;
    expect(deals.inserted).toBe(12);
    expect(deals.updated).toBeGreaterThan(0);
    expect(deals.quarantined).toBe(1);
    expect(w.deals.has("D-BAD")).toBe(false);
  });

  it("a stale duplicate row inside a batch never overwrites a newer one", () => {
    const t = new Map<string, { id: string; v: number; updated_at: string }>();
    mergeInto(t, [{ id: "a", v: 2, updated_at: "2026-02" }, { id: "a", v: 1, updated_at: "2026-01" }], (r) => r.id);
    expect(t.get("a")!.v).toBe(2);
  });
});

describe("mock and live-shaped paths share normalization", () => {
  it("produce identical silver and gold", () => {
    const a = freshState();
    const b = freshState();
    runBatch(a.warehouse, "export-2", "mock");
    runBatch(b.warehouse, "export-2", "live-shaped");
    expect([...a.warehouse.deals]).toEqual([...b.warehouse.deals]);
    expect([...a.warehouse.gold]).toEqual([...b.warehouse.gold]);
  });
});

describe("source ownership", () => {
  it("accepts the registry", () => expect(validateOwnership(TABLES)).toEqual([]));
  it("rejects a cross-source table with no documented decision", () => {
    const bad = [...TABLES, { ...TABLES[6], table: "gold_other", adr: undefined }];
    expect(validateOwnership(bad)).toEqual(["gold_other: cross-source table needs a documented decision"]);
  });
});

describe("boundaries", () => {
  it("normalizeDeal rejects an unknown stage", () => {
    expect(() => normalizeDeal({ "Deal ID": "x", Client: "a", Amount: "$1.00", Stage: "Pending", "Updated At": "t" })).toThrow();
  });
  it("filter rejects a malformed month", () => expect(() => DashboardFilter.parse({ month: "2026/01" })).toThrow());
  it("totals handle zero won without dividing by zero", () => {
    expect(totals([]).spend_per_won_dollar).toBeNull();
  });
});
