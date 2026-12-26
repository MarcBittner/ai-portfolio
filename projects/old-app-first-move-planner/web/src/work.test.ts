import { expect, test } from "vitest";
import { cuts, knots } from "./knots";
import { TEAM, order } from "./plan";
import { ep } from "./testing";
import { fitForAgent, nextMove, verdict, workOrder } from "./work";

const APP = [
  ep("POST /letters", [[5, "audit:insert", "letters:insert", "visits:update:letter_sent"]], ["patients"]),
  ep("POST /visits", [[8, "audit:insert", "visits:insert"]], ["patients"]),
  ep("GET /visits/:id", [], ["visits"]),
  ep("PATCH /patients/:id", [[4, "audit:insert", "patients:update:phone"]]),
];
const guard = new Set(["patients", "letters"]);

test("an agent may write what only reads or changes one open table, and never a guarded one", () => {
  expect(fitForAgent(APP[2], new Set(), guard)).toBe(true);
  expect(fitForAgent(APP[0], new Set(), guard)).toBe(false);       // guarded, and more than one table
  expect(fitForAgent(APP[1], new Set(["POST /visits > audit"]), guard)).toBe(false); // reads patients, which are guarded
  expect(fitForAgent({ ...APP[1], reads: [] }, new Set(["POST /visits > audit"]), guard)).toBe(true);
  expect(fitForAgent({ ...APP[1], reads: [] }, new Set(), guard)).toBe(false); // two tables in one transaction
});

test("the verdict counts what the proposal would tear apart", () => {
  const v = verdict(APP, new Set(), new Set(["POST /visits"]));
  // audit is written by letters and patients, visits by letters: 5 + 4 transactions of 2 endpoints
  expect(v).toMatchObject({ clean: false, torn: 9, tornBy: 2, second: 0 });
  expect(verdict(APP, new Set(), new Set())).toMatchObject({ clean: false, empty: true });
  const follows = new Set(["POST /visits > audit", "POST /letters > audit", "PATCH /patients/:id > audit", "POST /letters > visits"]);
  expect(verdict(APP, follows, new Set(["POST /visits"])).clean).toBe(true);
});

test("the work order names the transaction, the event, the repair and who writes what", () => {
  const follows = new Set(["POST /visits > audit", "POST /letters > audit", "PATCH /patients/:id > audit", "POST /letters > visits"]);
  const ks = knots(APP, follows);
  const plan = order(APP, follows, ks, new Map([["POST /letters", 5]]), guard, { ...TEAM });
  const step = plan.steps.find((s) => s.knot.id === "letters")!;
  const text = workOrder(APP, follows, guard, step, 1, new Set(["POST /letters > visits"]));
  expect(text).toContain("POST /letters");
  expect(text).toContain("In one transaction: insert letters.");
  expect(text).toContain("In the same transaction, store an event for visits (letter_sent)");
  expect(text).toContain("an in-house engineer, or a contractor with in-house review");
  expect(text).toContain("DECIDED BY YOU");
  expect(text).not.toContain("undefined");
});

test("a step for in-house engineers alone names no contractor", () => {
  const ks = knots(APP, new Set());
  const step = order(APP, new Set(), ks, new Map([["POST /letters", 5]]), guard, { ...TEAM, contractEnd: 0, handover: 0 }).steps[0];
  expect(step.alone).toBe(true);
  expect(workOrder(APP, new Set(), guard, step, 1, new Set())).not.toMatch(/contractor with/);
});

const next = (app: typeof APP, chosen: string[], team = TEAM) => {
  const none = new Set<string>(), ks = knots(app, none);
  return nextMove(verdict(app, none, new Set(chosen)), 0, cuts(app, none), ks, order(app, none, ks, new Map(), none, team).steps, chosen);
};

test("a group that no single write can split is taken along as a whole", () => {
  const app = [ep("A", [[1, "x:insert", "y:insert"]]), ep("B", [[1, "x:insert"]]), ep("C", [[1, "y:insert", "z:insert"]]),
    // another group has a write to decide on, which does not help here
    ep("D", [[1, "p:insert", "q:update:s"]]), ep("E", [[1, "q:insert"]])];
  expect(next(app, ["B"])).toEqual({ kind: "take", endpoints: ["A", "C"] });
  expect(next(app, ["A", "B", "C"]).kind).toBe("order");
  expect(next(app, ["E"])).toEqual({ kind: "decide" });
});

test("a clean move that the plan does not start gets no work order of another step", () => {
  const app = [ep("A", [[1, "x:insert"]]), ep("B", [[1, "y:insert"]])];
  expect(next(app, ["A"], { ...TEAM, horizon: 0 })).toEqual({ kind: "unplanned" });
  expect(next(app, ["B"])).toMatchObject({ kind: "order", step: 1 });
});
