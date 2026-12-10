import { describe, expect, test } from "bun:test";
import { baseShift } from "../src/domain.ts";
import { applyChanges, decide, plan, required } from "../src/engine.ts";
import { evaluate, randomShift, violations } from "../src/evals.ts";
import { checkModelAnswer, readWithRules } from "../src/note.ts";
import { handle } from "../src/server.ts";

const sick = applyChanges(baseShift(), [{ type: "call_out", nurseId: "ana-ruiz" }]);
const icu = () => plan(sick).find((p) => p.unit.id === "icu")!;
const post = (path: string, payload: unknown) =>
  handle(new Request(`http://x${path}`, { method: "POST", body: JSON.stringify(payload) }));

describe("engine", () => {
  test("the opening shift is fully staffed", () => {
    expect(plan(baseShift()).map((p) => p.gap)).toEqual([0, 0, 0, 0, 0]);
  });

  test("a one-to-one patient takes a whole nurse", () => {
    expect(required({ id: "icu", name: "", ratio: 2, census: 9, oneToOne: 1 })).toBe(5);
  });

  test("an ICU sick call gets a float with reasons and a human check", () => {
    const [a] = icu().actions;
    expect(a.option.id).toBe("float:ivan-petrov:icu");
    expect(a.authority).toBe("manager");
    expect(a.why.length).toBeGreaterThan(1);
    expect(a.insteadOf).toContain("Beat");
  });

  test("safety rules cannot be overridden", () => {
    const v = decide(sick, "balanced", "icu", "call_in:arlo-finn:icu", "he says he is fine to work");
    expect(v.ok).toBe(false);
    if (!v.ok) expect(v.rules.map((r) => r.rule)).toContain("rest");
  });

  test("policy rules can be overridden only with a reason", () => {
    const id = "float:farah-aziz:icu";
    expect(decide(sick, "balanced", "icu", id, "").ok).toBe(false);
    const v = decide(sick, "balanced", "icu", id, "She asked for this assignment tonight");
    expect(v.ok && !v.followedEngine).toBe(true);
  });

  test("recommended actions never break a safety rule", () => {
    for (let s = 1; s <= 100; s++) expect(violations(randomShift(s * 31), "balanced")).toEqual([]);
  });

  test("eval gate passes", () => {
    const r = evaluate(50);
    expect(r.cases.filter((c) => !c.pass)).toEqual([]);
    expect(r.notes.filter((c) => !c.pass)).toEqual([]);
    expect(r.passed).toBe(true);
  });
});

describe("note reader", () => {
  const note = "Two admits coming to ICU. Ana called out.";

  test("rules read census and call-outs", () => {
    expect(readWithRules(note, baseShift()).changes).toHaveLength(2);
  });

  test("model lines that the note does not support are rejected", () => {
    const r = checkModelAnswer("CENSUS | icu | +2\nCENSUS | tele | +3\nSICK | Ben\nSICK | Zed\nFIRE | icu | 1\nCENSUS | icu | +40", note, baseShift());
    expect(r.changes).toEqual([{ type: "census", unit: "icu", delta: 2 }]);
    expect(r.rejected).toHaveLength(5);
  });
});

describe("api", () => {
  test("plan and health answer", async () => {
    expect((await handle(new Request("http://x/health"))).status).toBe(200);
    const r = await post("/api/plan", { changes: [], preset: "balanced" });
    expect(((await r.json()) as any).units).toHaveLength(5);
  });

  test("bad input is a 400", async () => {
    expect((await post("/api/plan", { changes: [{ type: "census", unit: "roof", delta: 1 }], preset: "balanced" })).status).toBe(400);
  });
});
