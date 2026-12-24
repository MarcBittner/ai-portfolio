import { createServer } from "node:http";
import type { AddressInfo } from "node:net";
import { describe, expect, it } from "vitest";
import { milestones } from "../src/data.js";
import { facts, gateway, problem, template, writeNote } from "../src/note.js";

const [assessment, courses] = milestones;
const f = facts(assessment, { changes: ["district-report", "report-export"], platformSlipped: false });
const swapped = facts(assessment, { changes: ["adaptive", "report-export"], platformSlipped: true });
const uncut = facts(assessment, { changes: [], platformSlipped: false });

describe("what the note says", () => {
  it("passes its own check for each kind of plan", () => {
    for (const x of [f, swapped, uncut, facts(courses, { changes: [], platformSlipped: false })]) expect(problem(template(x), x)).toBe("");
  });
  it("names the Platform date only while something in the plan waits on it", () => {
    expect(template(f)).toMatch(/Platform scoring service is due February 8, 2027/);
    expect(template(f)).toMatch(/hold the Platform date/);
    expect(template(swapped)).not.toMatch(/Platform/);
  });
  it("asks for a decision only when there is one to make", () => {
    expect(template(facts(courses, { changes: [], platformSlipped: false }))).toMatch(/No decision needed/);
    expect(template(uncut)).toMatch(/cut scope or move the date/);
  });
});

describe("checking a model's note", () => {
  it.each([
    [" We save $40,000.", /number/], [" We save $22 million.", /number/], [" It costs two million dollars.", /number/],
    [" Platform lands March 22.", /date/], [" Platform lands 22 March.", /date/], [" Ready on 2027-03-09.", /date/],
    [" Ready by February 8, 2028.", /date/],
  ])("rejects an addition: %s", (extra, why) => {
    expect(problem(template(f) + extra, f)).toMatch(why);
  });
  it("rejects a dropped cut and a late plan called on track", () => {
    expect(problem(template(f).replace(f.cuts[0], "a report"), f)).toMatch(/left out/);
    expect(problem(template(uncut) + " We are on track.", uncut)).toMatch(/on track/);
  });
  it("uses the model when its note holds up", async () => {
    expect((await writeNote(f, async () => template(f))).source).toBe("model");
  });
  it("falls back when the model fails or invents", async () => {
    const down = await writeNote(f, gateway("http://127.0.0.1:9"));
    expect(down).toMatchObject({ source: "rules", text: template(f) });
    expect((await writeNote(f, async () => "All fine, 99 percent done.")).source).toBe("rules");
  });
  it("gives up on a model that never answers", async () => {
    const silent = createServer(() => {});
    await new Promise<void>((done) => silent.listen(0, done));
    const note = await writeNote(f, gateway(`http://127.0.0.1:${(silent.address() as AddressInfo).port}`, 100));
    silent.closeAllConnections();
    silent.close();
    expect(note.source).toBe("rules");
  });
});
