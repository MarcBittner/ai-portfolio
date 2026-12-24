import { describe, expect, it } from "vitest";
import { draftProblem, plainDraft } from "./draft";

const PROMPT = `Write three ideas.
Client: Alder
Product: [Product name]
Audience: families, ages 25 to 44
Key message: A tea for the family you choose
Past work to build on: [{"client":"Alder","line":"Pour one","result":"4,100 store visits"}]`;

describe("checking what the model wrote", () => {
  it("accepts a draft that stays inside the brief", () => {
    expect(draftProblem("[Product name] for families. 4,100 visits last time. 25 to 44.", PROMPT)).toBe("");
  });
  it("rejects a figure that is not in the prompt", () => {
    expect(draftProblem("Loved by 73% of families", PROMPT)).toContain("73%");
    expect(draftProblem("It reached 410 homes", PROMPT)).toContain("410");
  });
  it("rejects a placeholder it changed, because it could not be filled in later", () => {
    expect(draftProblem("Try [Product] tonight", PROMPT)).toContain("[Product]");
  });
  it("rejects an empty reply", () => {
    expect(draftProblem("  ", PROMPT)).toBe("the reply was empty");
  });
});

it("the plain draft uses only lines from the prompt and passes the same check", () => {
  const text = plainDraft(PROMPT);
  expect(text).toContain("[Product name]");
  expect(text).toContain("Pour one");
  expect(draftProblem(text, PROMPT)).toBe("");
  expect(draftProblem(plainDraft("Say hello"), "Say hello")).toBe("");
});
