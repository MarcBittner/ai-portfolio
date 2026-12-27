import { expect, test } from "vitest";
import type { Answer, Desk } from "./types.ts";
import { chance, facts, listed, money, verdict } from "./words.ts";

const desk = { client: "Freight insurer", bar: 0.92, stage: "draft", forced: [] } as unknown as Desk;
const base = { right: 0.96, floor: 0.937, alone: 0.66, miss: 0.03, saving: 60000, credit: 700, holds: true, sign: { right: 93, alone: 63 } };
const answer = {
  draft: { ...base, holds: false, miss: 0.9997, design: "Tool-using agent", pilot_right: 275, cases: 300, mix_right: 0.832 },
  plan: { ...base, by_hand: false, kinds: [{ name: "Form", design: "A", threshold: 0.7 }, { name: "Scan", design: null, threshold: 0 }] },
  highest: null, unpaid: false,
  kinds: [{ name: "Form", monthly: 100, draft_cases: 9 }],
} as unknown as Answer;

test("the draft verdict names both rates and says not to sign", () => {
  const v = verdict(desk, answer);
  expect(v.title).toBe("The pilot was 92% right. On this client's own cases it is 83%.");
  expect(v.bad).toBe("Do not sign 92%.");
  expect(v.text).toContain("almost certain");
});

test("a plan that holds, one that fails on the second half, and none", () => {
  const d = { ...desk, stage: "plan" } as Desk;
  expect(verdict(d, answer).title).toBe("You can sign 93% right, with 63% handled without a person.");
  const fails = { ...answer, plan: { ...answer.plan!, holds: false, miss: 0.48, sign: { right: 84, alone: 71 } } };
  expect(verdict(d, fails)).toMatchObject({ title: "This plan does not hold 92%.", bad: "It backs 84%." });
  expect(verdict(d, fails).text).toContain("about 48 in 100");
  const none = verdict({ ...d, forced: ["Scan"] }, { ...answer, plan: null, highest: 0.82 });
  expect(none.title).toContain("with Scan fully automated");
  expect(none.text).toContain("82%");
});

test("the clause gets the kinds on the right side", () => {
  expect(facts(desk, answer)).toEqual({ client: "Freight insurer", right: 93, alone: 63, by_system: ["Form"], by_people: ["Scan"] });
  expect(facts(desk, { ...answer, plan: null })).toBeNull();
});

test("small words", () => {
  expect(money(-57492)).toBe("-$57,500");
  expect(money(776.25)).toBe("$776");
  expect(chance(0.004)).toBe("under 1 in 100");
  expect(listed(["a", "b", "c"])).toBe("a, b and c");
});

const tested = [{ name: "Form", monthly: 100, draft_cases: 9 }, { name: "Scan", monthly: 50, draft_cases: 0 }];

test("the draft verdict blames the mix only when the mix is the trouble", () => {
  expect(verdict(desk, answer).text).toContain("fewer of the hard cases");
  const same = verdict(desk, { ...answer, draft: { ...answer.draft, mix_right: 275 / 300 } });
  expect(same.text).not.toContain("hard cases");
  expect(same.text).toContain("does not prove 92%");
});

test("kinds that the draft's design was not tested on are named", () => {
  const some = verdict(desk, { ...answer, kinds: tested } as Answer);
  expect(some.title).toContain("On the kinds it was tested on");
  expect(some.text).toContain("not tested on Scan");
  const none = verdict(desk, { ...answer, kinds: [tested[1]], draft: { ...answer.draft, mix_right: null } } as Answer);
  expect(none.title).toBe("The pilot was 92% right, but not on a kind of case this client sends.");
});

test("a plan that does not pay is not called out of reach", () => {
  const v = verdict({ ...desk, stage: "plan" } as Desk, { ...answer, plan: null, unpaid: true, highest: 0.96 });
  expect(v.title).toBe("No plan that reaches 92% saves this client money.");
});
