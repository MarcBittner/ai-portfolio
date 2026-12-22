import { describe, expect, it } from "vitest";
import { desk, judge, parse, Refused, sampleSize, START } from "../src/desk.js";
import { EXPERIMENTS } from "../src/data.js";
import { FALLBACK, problem, question } from "../src/question.js";

const experiment = (id: string) => EXPERIMENTS.find((e) => e.id === id)!;
const item = (d: ReturnType<typeof desk>, id: string) => d.items.find((i) => i.id === id)!;

describe("experiment calls", () => {
  it("ships, stops on farming, drops a flat result and waits for traffic", () => {
    expect(judge(experiment("first-swap")).call).toBe("Ship");
    expect(judge(experiment("streak")).call).toBe("Stop");
    expect(judge(experiment("referral")).call).toBe("Drop");
    expect(judge(experiment("season")).call).toBe("Keep running");
  });

  it("calls the running test once it has the planned traffic", () => {
    expect(judge(experiment("season"), 3).call).toBe("Ship");
    expect(sampleSize(0.18, 0.02)).toBeGreaterThan(5000);
  });
});

describe("plan", () => {
  it("never plans past capacity and keeps stopped work out", () => {
    const d = desk(START);
    for (const s of d.squads) expect(s.used).toBeLessThanOrEqual(s.capacity);
    expect(item(d, "streak-v2").status).toBe("Stopped by experiment");
  });

  it("commits pinned work first and bumps something else", () => {
    const before = desk(START);
    const after = desk({ ...START, pinned: ["rewards-center"] });
    expect(item(before, "rewards-center").status).toBe("Does not fit");
    expect(item(after, "rewards-center").status).toBe("Committed");
    const committed = (d: typeof before) => d.items.filter((i) => i.status === "Committed").map((i) => i.id);
    expect(committed(before).some((id) => !committed(after).includes(id))).toBe(true);
  });

  it("refuses a squad outside two to four engineers", () => {
    expect(() => desk({ ...START, moves: { priya: "retention", tomas: "retention" } })).toThrow(Refused);
  });

  it("ignores junk input", () => {
    expect(parse({ extraWeeks: { season: 999, nope: 1 }, moves: { priya: "x" }, pinned: "a", exploration: 90 })).toEqual(START);
  });
});

describe("stakeholder update", () => {
  it("names the work that does not fit", () => {
    expect(desk(START).update.join(" ")).toContain("Does not fit: Rewards center redesign.");
  });
});

describe("research question", () => {
  const flat = judge(experiment("referral"));

  it("accepts one question only", () => {
    expect(problem("Why do people skip the invite?")).toBe("");
    expect(problem("It shipped. Why do people skip it?")).not.toBe("");
    expect(problem("Why did 3 people skip it?")).not.toBe("");
  });

  it("falls back when the model states a result or fails", async () => {
    const bad = await question(flat, "", async () => ({ text: "The bonus worked.", label: "m" }));
    expect(bad.text).toBe(FALLBACK.referral);
    const down = await question(flat, "", async () => { throw new Error("down"); });
    expect(down.checked).toBe("Model unavailable");
  });

  it("has a written question for every failed experiment", () => {
    for (const r of desk(START).results.filter((r) => r.call === "Stop" || r.call === "Drop")) expect(FALLBACK[r.id]).toBeTruthy();
  });
});
