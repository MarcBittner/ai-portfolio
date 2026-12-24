import { describe, expect, it, vi } from "vitest";
import { parseEntry } from "./entry.js";
import { makePlan } from "./plan.js";
import { act, readPlan } from "./server.js";
import { problem, situation } from "./situation.js";

/** One line of 10 a month, 120 a year: 30, 60, 90, 120 by quarter. */
const plan = (/** @type {Record<string, number[]>} */ allotments, held = 0) =>
  makePlan({
    lines: [["Parks", "Trails", "Travel"]], values: [Array(12).fill(10)], obligated: [Array(12).fill(0).with(5, held)],
    committed: [Array(12).fill(0)], allotments, closed: 0,
  });
const say = (/** @type {import("./plan.js").Plan} */ p, values = p.values) => situation(p, values);

describe("the headline says what the plan really is", () => {
  it("over for the year: names the amount and asks for a cut", () => {
    const p = plan({ Parks: [40, 70, 80, 100] });
    expect(say(p)).toMatch(/^Parks is planned \$20 over its year allotment\. Cut/);
    expect(problem(p, p.values)).toEqual({ office: "Parks", quarter: 3, amount: 20 });
  });
  it("over in one quarter only is not called within the allotment", () => {
    const p = plan({ Parks: [40, 55, 100, 120] });
    expect(say(p)).toMatch(/^Parks is planned \$5 over its allotment through Q2\. Move/);
  });
  it("no allotment is not called within the allotment", () => {
    expect(say(plan({}))).toMatch(/^No allotment is given/);
  });
  it("a plan below held money is said", () => {
    expect(say(plan({ Parks: [40, 70, 100, 120] }, 14))).toMatch(/^1 cell is planned below/);
  });
  it("within every limit", () => {
    expect(say(plan({ Parks: [40, 70, 100, 120] }))).toMatch(/^Every office is within its allotment/);
  });
  it("follows the draft: cured, or still over by less", () => {
    const p = plan({ Parks: [40, 70, 80, 100] });
    expect(say(p, Array(12).fill(8))).toMatch(/^Your draft brings every office within its allotment/);
    expect(say(p, Array(12).fill(10).with(11, 0))).toMatch(/^With your draft, Parks is still \$10 over its year allotment/);
  });
});

it("a very long wrong entry is quoted short", () => {
  const answer = parseEntry("x".repeat(3000));
  expect("error" in answer && answer.error.length).toBeLessThan(120);
});

describe("a dead or confused server is described in plain words", () => {
  it("no connection", async () => {
    vi.stubGlobal("fetch", () => Promise.reject(new TypeError("Failed to fetch")));
    await expect(act("x", "reset")).rejects.toThrow("The server did not answer.");
    await expect(readPlan("x")).rejects.toThrow("The server did not answer.");
    vi.unstubAllGlobals();
  });
  it("a page that is not the plan", async () => {
    vi.stubGlobal("fetch", async () => new Response("<html></html>"));
    await expect(readPlan("x")).rejects.toThrow("The plan is not readable.");
    vi.unstubAllGlobals();
  });
});
