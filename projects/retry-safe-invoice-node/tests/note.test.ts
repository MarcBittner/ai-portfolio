import { describe, expect, it } from "vitest";
import { findings, problem, template, writeNote } from "../src/note.js";

const good = template(findings());

describe("product note", () => {
  it("accepts a note that files every finding under the right heading", () => {
    expect(problem(good, findings())).toBe("");
  });
  it("rejects a note that files a finding under the wrong class", () => {
    const wrong = good.replace(/^(.*SO-1005.*)One-off fix/m, "$1Product feature");
    expect(problem(wrong, findings())).toMatch(/SO-1005/);
  });
  it("rejects a dropped finding, an invented order and an invented amount", () => {
    expect(problem(good.split("\n").filter((l) => !l.includes("SO-1004")).join("\n"), findings())).toMatch(/SO-1004/);
    expect(problem(good + "\nSO-9999 also failed.", findings())).toMatch(/SO-9999/);
    expect(problem(good + "\nWe saved $50,000.", findings())).toMatch(/50,000/);
    expect(problem(good + "\nWe saved EUR 900.", findings())).toMatch(/900/);
    expect(problem(good + "\nThis hit 40% of orders.", findings())).toMatch(/40/);
  });
  it("says which of the two the reader sees", async () => {
    expect((await writeNote(async () => ({ text: good, label: "m1" }))).source).toBe("m1");
    const bad = await writeNote(async () => ({ text: "All fine.", label: "m1" }));
    expect(bad.source).toBe("Rule-based template");
    expect(bad.reason).toMatch(/rejected/);
    const down = await writeNote(async () => { throw new Error("down"); });
    expect(down.reason).toMatch(/unavailable/);
    expect((await writeNote(null)).reason).toMatch(/No model/);
  });
});
