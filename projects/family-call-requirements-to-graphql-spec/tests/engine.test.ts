import { describe, expect, it } from "vitest";
import { buildApi, buildSdl } from "../lib/engine";
import { RULE_IDS, type RuleId } from "../lib/rules";
import { runAttacks, runReferenceFlow } from "../lib/scenarios";

const all = new Set<RuleId>(RULE_IDS);
const none = new Set<RuleId>();

describe("scenarios", () => {
  it("every attack is enforced when all rules are on", async () => {
    const r = await runAttacks(all);
    expect(r.map((x) => x.verdict)).toEqual(Array(6).fill("enforced"));
  });

  it("every attack succeeds when no rule is on", async () => {
    const r = await runAttacks(none);
    expect(r.map((x) => x.verdict)).toEqual(Array(6).fill("gap"));
  });

  it("each rule closes exactly its own attack", async () => {
    for (const id of RULE_IDS) {
      const r = await runAttacks(new Set([id]));
      expect(r.filter((x) => x.verdict === "enforced").map((x) => x.rule)).toEqual([id]);
    }
  });

  it("reference flow ends with exact minutes and costs", async () => {
    const f = await runReferenceFlow(all);
    expect(f).toMatchObject({ ok: true, programCents: 100, familyCents: 0, minutesLeft: 40 });
  });

  it("reference flow shows the consequence of a missing rule", async () => {
    const f = await runReferenceFlow(new Set<RuleId>(["R2", "R3", "R4", "R5", "R6"]));
    expect(f.ok).toBe(false);
  });
});

describe("generated schema", () => {
  it("requires an idempotency key only when R6 is on", () => {
    expect(buildSdl(all)).toContain("key: String!");
    expect(buildSdl(none)).not.toContain("key: String!");
  });

  it("rejects a missing key at validation time under R6", async () => {
    const api = buildApi(all);
    const res = await api.run(`mutation { connectCall(booking: "b1", minutesUsed: 5) { id } }`);
    expect(res.errors?.[0]?.message).toMatch(/key/);
  });

  it("returns stable error codes", async () => {
    const api = buildApi(all, { allowance: { f1: 5 }, bookings: [{ id: "b1", family: "f1", contact: "c1", minutes: 20, approved: true }] });
    const res = await api.run(`mutation { connectCall(booking: "b1", minutesUsed: 20, key: "k") { id } }`);
    expect(res.errors?.[0]?.extensions?.code).toBe("ALLOWANCE_EXCEEDED");
  });

  it("rejects non-positive minutes", async () => {
    const api = buildApi(all);
    const res = await api.run(`mutation { connectCall(booking: "b1", minutesUsed: -5, key: "k") { id } }`);
    expect(res.errors?.[0]?.extensions?.code).toBe("BAD_MINUTES");
  });

  it("replays an idempotent request with the same call", async () => {
    const api = buildApi(all, { allowance: { f1: 50 }, bookings: [{ id: "b1", family: "f1", contact: "c1", minutes: 20, approved: true }] });
    const q = `mutation { connectCall(booking: "b1", minutesUsed: 10, key: "k") { id } }`;
    const a = await api.run(q);
    const b = await api.run(q);
    expect(b.data).toEqual(a.data);
    expect(api.ledger.calls).toHaveLength(1);
  });
});
