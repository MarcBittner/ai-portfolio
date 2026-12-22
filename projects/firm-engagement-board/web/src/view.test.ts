import { describe, expect, it } from "vitest";
import type { Engagement } from "./types";
import { blocked, byStage, money, nextTask } from "./view";

const e = {
  stage: "Waiting on client",
  tasks: [{ id: 1, done: true, needs_documents: true }, { id: 2, done: false, needs_documents: true }],
  documents: [{ id: 1, received: null }],
} as unknown as Engagement;

describe("board view", () => {
  it("groups engagements into all four stages", () => {
    expect(byStage([e]).map((c) => c.items.length)).toEqual([1, 0, 0, 0]);
  });
  it("blocks the next task while a document is missing", () => {
    expect(nextTask(e)?.id).toBe(2);
    expect(blocked(e)).toBe(true);
    expect(blocked({ ...e, documents: [] })).toBe(false);
  });
  it("formats unbilled value", () => expect(money(1234.5)).toBe("$1,235"));
});
