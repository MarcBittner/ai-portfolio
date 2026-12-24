import { describe, expect, it } from "vitest";
import { milestones } from "../src/data.js";
import { facts, problem, template, writeNote } from "../src/note.js";

const m = milestones[0];
const plan = { changes: ["district-report", "report-export"], platformSlipped: false };
const f = facts(m, plan);

describe("escalation note", () => {
  it("rule-based note passes its own check", () => {
    expect(problem(template(f), f)).toBe("");
  });
  it("rejects invented numbers and dropped cuts", () => {
    expect(problem(template(f) + " We save $40,000.", f)).toMatch(/number/);
    expect(problem(template(f).replace(f.cuts[0], "a report"), f)).toMatch(/left out/);
  });
  it("uses the model when its note holds up", async () => {
    const note = await writeNote(f, async () => template(f));
    expect(note.source).toBe("model");
  });
  it("falls back when the model fails or invents", async () => {
    const down = await writeNote(f, async () => { throw new Error("timeout"); });
    expect(down).toMatchObject({ source: "rules", text: template(f) });
    const invented = await writeNote(f, async () => "All fine, 99 percent done.");
    expect(invented.source).toBe("rules");
  });
});
