import { expect, it } from "vitest";
import { makePlan, survey } from "./engine.ts";
import { sample } from "./sample.ts";
import { brief, headline, list, mergeList, mustNote, whyWaits } from "./words.ts";

const ws = sample(), s = survey(ws);
const at = (id: string) => ws.branches.findIndex((b) => b.id === id);

it("says why a branch waits, by the branch that is going instead", () => {
  const must = 1 << at("price-test"), plan = makePlan(ws, s, must);
  expect(whyWaits(ws, s, plan, at("same-group"))).toBe("Clashes with Price test at checkout.");
  expect(whyWaits(ws, s, plan, at("retry"))).toBe("Its check also passes without the change, so it proves nothing.");
});

it("says what a must costs", () => {
  const must = (1 << at("price-test")) | (1 << at("pause"));
  expect(mustNote(ws, s, must)).toBe("What you marked costs 1 branch: 3 can go, without the marks 4.");
  expect(mustNote(ws, s, 1 << at("price-test"))).toBe("What you marked costs nothing: 4 can go either way.");
  expect(mustNote(ws, s, (1 << at("price-test")) | (1 << at("same-group"))))
    .toBe("Price test at checkout and Same test group on each device cannot both go. Red check: The price shown before sign-in is the price charged. Unmark one, or send one back.");
  expect(mustNote(ws, s, 0)).toBe("");
});

it("a brief holds the ticket, the example, the rule and the other branch's change, and nothing of uninvolved branches", () => {
  const i = at("same-group"), clash = s.clashes.find((c) => c.mask === ((1 << i) | (1 << at("price-test"))))!;
  const text = brief(ws, s, i, clash, null);
  for (const part of ["After sign-in a patient stays", "and was charged $179", "The price shown before sign-in is the price charged", 'groupFor("checkout-price", who)', "Do not change rules.ts"])
    expect(text).toContain(part);
  expect(text).not.toContain("START40");
});

it("a brief for an empty proof asks for a check that fails without the change", () => {
  expect(brief(ws, s, at("retry"), null, null)).toContain("fails on the shared code without your change");
});

it("a second brief says why the first answer was refused", () => {
  expect(brief(ws, s, at("retry"), null, { reason: "Its own ticket no longer holds.", reds: [{ check: "x", owner: "retry", why: "charged 2 times" }] })).toContain("charged 2 times");
});

it("the merge list names each branch in order and what a person reads", () => {
  const plan = makePlan(ws, s, 0), text = mergeList(ws, s, plan);
  expect(text.match(/git merge --no-ff/g)).toHaveLength(4);
  expect(text).toMatch(/A person reads: .*money/);
});

it("lists names", () => expect([list(["a"]), list(["a", "b"]), list(["a", "b", "c"])]).toEqual(["a", "a and b", "a, b and c"]));

it("the headline fits what was found", () => {
  expect(headline(8, 0, 7, 4)).toBe("All 8 agent branches are green alone. Merged together, 4 checks go red.");
  expect(headline(2, 2, 0, 0)).toBe("0 of 2 agent branches are green alone. None can be merged yet.");
  expect(headline(3, 1, 2, 0)).toBe("2 of 3 agent branches are green alone. Merged together, they stay green.");
  expect(headline(1, 0, 1, 0)).toBe("The agent branch is green alone. It can be merged.");
});
