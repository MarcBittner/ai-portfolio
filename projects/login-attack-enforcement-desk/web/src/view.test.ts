import { describe, expect, it } from "vitest";
import type { Finding } from "./types";
import { classes, percent, queue } from "./view";

const f = (id: string, status: string, days_late = 0, bug_class = "x") => ({ id, status, days_late, bug_class }) as Finding;

describe("queue", () => {
  it("puts untriaged first, then the most overdue, closed last", () => {
    const got = queue([f("a", "closed"), f("b", "open", 1), f("c", "open", 5), f("d", "new"), f("e", "open")]);
    expect(got.map((x) => x.id)).toEqual(["d", "c", "b", "e", "a"]);
  });
  it("lists only bug classes with more than one open finding", () => {
    expect(classes([f("a", "open"), f("b", "new"), f("c", "open", 0, "y"), f("d", "closed", 0, "y")])).toEqual([["x", 2]]);
  });
  it("formats shares", () => expect(percent(1, 8)).toBe("12.5%"));
});
