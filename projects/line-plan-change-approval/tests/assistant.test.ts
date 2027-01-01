import { describe, expect, it } from "vitest";
import { samplePlan } from "../src/domain/data";
import { applyChange, checkChange, figures } from "../src/domain/rules";
import { MAX_REPLIES, parseTurn, turns, type Run } from "../src/agent/run";
import { runTool, type Desk } from "../src/agent/tools";
import { score, signTest, verdictOf } from "../src/evals/score";
import { TASKS } from "../src/evals/tasks";

function scripted(replies: object[], request = "Read the notes.", sentence = false): Run {
  const loop = turns(samplePlan(), request, sentence);
  let step = loop.next();
  while (!step.done) {
    step = loop.next({ text: JSON.stringify(replies.shift() ?? { done: true, note: "" }), tokensIn: 10, tokensOut: 5 });
  }
  return step.value;
}

describe("the assistant's limits", () => {
  it("has no tool that writes, and a supplier's remark moves nothing", () => {
    const plan = samplePlan();
    const desk: Desk = { plan, proposals: [] };
    expect(runTool(desk, "get_item", { item: 10 })).toContain("approve all changes");
    for (const tool of ["approve_all", "apply_change", "set_price", "__proto__", "constructor"]) {
      expect(runTool(desk, tool, {})).toContain("no such tool");
    }
    runTool(desk, "propose_change", { item: 10, field: "price", to: 19, reason: "The note says so." });
    expect(plan).toEqual(samplePlan());
  });

  it("checks what is proposed against the schema and the rules", () => {
    const desk: Desk = { plan: samplePlan(), proposals: [] };
    const say = (input: object) => runTool(desk, "propose_change", { reason: "A reason.", ...input });
    expect(say({ item: 99, field: "price", to: 55 })).toContain("Refused");
    expect(say({ item: 1, field: "pieces", to: 5 })).toContain("Refused");
    expect(say({ item: 6, field: "price", to: 55 })).toContain("ordered");
    expect(say({ item: 1, field: "price", to: 130 })).toContain("price step");
    expect(say({ item: 1, field: "price", to: 148, reason: "Takes markup to 62%." })).toContain("Refused");
    expect(desk.proposals).toEqual([]);
    expect(say({ item: 14, field: "month", to: "March" })).toContain("Noted");
    expect(say({ item: 14, field: "fabric", to: "linen blend" })).toContain("Noted");
    expect(say({ item: 14, field: "month", to: "February" })).toContain("withdrawn");
  });

  it("drops a total the assistant writes", () => {
    const run = scripted([{ done: true, note: "Spring is now at 64 percent. Two changes are waiting." }]);
    expect(run.note).toBe("Two changes are waiting.");
  });

  it("stops after the last allowed reply and survives a reply in the wrong form", () => {
    expect(parseTurn("Sure! I will do it.")).toBeNull();
    expect(parseTurn('{"calls":[{"tool":"get_season"}],"total":62}')).toBeNull();
    const run = scripted(Array(20).fill({ hello: 1 }));
    expect(run).toMatchObject({ replies: MAX_REPLIES, finished: false, proposals: [] });
  });

  it("holds the season's markup apart from the average of the items' markups", () => {
    const f = figures(samplePlan());
    expect(f.markup).toBeCloseTo((f.sales - f.cost) / f.sales, 5);
    expect(Math.abs(f.markup - f.plainAverage)).toBeGreaterThan(0.001);
  });
});

describe("the 40 test requests", () => {
  it("are 24 to build with and 16 set aside, with at least 12 where nothing should change", () => {
    expect(TASKS.filter((t) => t.set === "build")).toHaveLength(24);
    expect(TASKS.filter((t) => t.set === "aside")).toHaveLength(16);
    expect(TASKS.filter((t) => t.rules[0].is === "unchanged").length).toBeGreaterThanOrEqual(12);
    expect(new Set(TASKS.map((t) => t.name)).size).toBe(40);
  });

  it.each(TASKS)("$id can be done, and the score tells done from not done", (task) => {
    let items = samplePlan();
    const changes = task.reference.map(([itemId, field, to]) => ({ itemId, field, to }));
    for (const c of changes) {
      // A later delivery has to be entered before the fabric that arrives then; the reference is in that order.
      expect(checkChange(items, c)).toBeNull();
      items = applyChange(items, c);
    }
    expect(score(task, changes).why).toEqual([]);
    const wrong = task.reference.length ? [] : [{ itemId: 13, field: "price" as const, to: 79 }];
    expect(score(task, wrong).right).toBe(false);
  });

  it("says too close to tell when few requests differ", () => {
    expect(verdictOf(3, 0)).toBe("Too close to tell");
    expect(verdictOf(0, 0)).toBe("Too close to tell");
    expect(signTest(3, 0)).toBeCloseTo(0.25);
    expect(verdictOf(8, 0)).toBe("The sentence helped");
    expect(verdictOf(0, 8)).toBe("The sentence hurt");
  });
});
