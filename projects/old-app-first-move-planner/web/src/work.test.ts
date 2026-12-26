import { expect, test } from "vitest";
import { knots } from "./knots";
import { TEAM, order } from "./plan";
import { ep } from "./testing";
import { fitForAgent, verdict, workOrder } from "./work";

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
  expect(text).toContain("In-house engineer");
  expect(text).toContain("DECIDED BY YOU");
  expect(text).not.toContain("undefined");
});
