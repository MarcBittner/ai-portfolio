import { expect, test } from "vitest";
import type { View } from "./types";
import { compare, headline, marked, reopen } from "./view";

test("a quote is marked where it stands, also across a line break", () => {
  const parts = marked("Hello. Seats:\n120 now", [{ field: "seats", value: 120, doc: "a", quote: "Seats: 120" }]);
  expect(parts).toEqual([{ text: "Hello. ", fields: [] }, { text: "Seats:\n120", fields: ["seats"] }, { text: " now", fields: [] }]);
});

test("two facts in one sentence share the mark, and signs in a quote are taken as they are", () => {
  const c = { value: 1, doc: "a", quote: "$5 (a+b)" };
  expect(marked("x $5 (a+b)", [{ ...c, field: "seats" }, { ...c, field: "plan" }])[1].fields).toEqual(["seats", "plan"]);
  expect(marked("no quote here", [{ ...c, field: "seats" }])).toEqual([{ text: "no quote here", fields: [] }]);
});

test("the comparison with a plain script says so only when it would have doubled", () => {
  expect(compare({ plain: { projects: 2 }, left: { projects: 1 } } as unknown as View))
    .toBe("A script that just sends again would have left 2 onboarding projects. This run left 1 onboarding project.");
  expect(compare({ plain: { projects: 1 }, left: { projects: 1 } } as unknown as View)).toContain("sent again");
  expect(compare({ plain: {}, left: {} } as unknown as View)).toBe("");
});

test("a colleague's edit is told while deciding and at the end", () => {
  const v = { stage: "decide", questions: [{}], plain: {}, left: {}, changed: true } as unknown as View;
  expect(headline(v)).toContain("a colleague changed the deal");
  expect(compare(v)).toContain("stopped before the first write");
});

test("one decision is singular", () => expect(headline({ stage: "decide", questions: [{}] } as unknown as View)).toContain("1 decision before"));

test("a damaged saved handover is ignored", () => {
  for (const bad of [null, "", "{", "null", '{"id":1}']) expect(reopen(bad)).toBeNull();
});
