import { describe, expect, it } from "vitest";
import { Cell, FRESH, startFor, nextStep, restore, runLabel, sentence, signed, View } from "./lib";

const cell = (over: Partial<Cell>) => ({ id: "W|S", work: "W", skill: "S", ready: false, released: false, job: null, ...over }) as Cell;
const view = (cells: Cell[]) => ({ sample: true, cells }) as unknown as View;
const job = (done: number) => ({ kind: "rescore", todo: 208, done, cost: 10.4 });

describe("next step", () => {
  it("goes from the trial to the release, then to the run, then to the end", () => {
    expect(nextStep(view([cell({ ready: true })]), false).text).toContain("on a copy");
    expect(nextStep(view([cell({ ready: true })]), true).text).toContain("Release what is ready");
    expect(nextStep(view([cell({ released: true }), cell({ id: "x", job: job(0) })]), true).cell).toBe("x");
    expect(nextStep(view([cell({ released: true })]), true).text).toContain("Every skill is decided");
  });
  it("goes back to a run that stopped before it starts another", () => {
    expect(nextStep(view([cell({ id: "a", job: job(0) }), cell({ id: "b", job: job(40) })]), true).cell).toBe("b");
  });
});

describe("words", () => {
  it("says what is left of a run", () => expect(runLabel(cell({ job: job(40) }))).toBe("Go on: Score the old weeks with v4 (168 scores)"));
  it("uses a real minus", () => expect(signed(-1.25)).toMatch(/^−1\.[23]$/));
  it("names no number for a new series", () =>
    expect(sentence({ word: "new series", method: "new_series", people: 10, change: null, low: null, high: null })).toBe("New series, no comparison"));
});

describe("the same table pasted again", () => {
  const old = { ...FRESH, csv: "session,week,v3\na,12,50\nb,13,\n", start: 13 };
  it("keeps the first held week when the missing v3 scores are filled in", () =>
    expect(startFor(old, "session,week,v3\r\nb,13,55\r\na,12,50")).toBe(13));
  it("finds the week again for another table", () => {
    expect(startFor(old, "session,week,v3\nc,13,\na,12,50")).toBeNull();
    expect(startFor(FRESH, old.csv)).toBeNull();
  });
});

describe("restore", () => {
  it("starts fresh from nothing or rubbish", () => {
    for (const bad of [null, "", "{", "null", "[]", '{"runs":1}']) expect(restore(bad)).toEqual(FRESH);
  });
});
