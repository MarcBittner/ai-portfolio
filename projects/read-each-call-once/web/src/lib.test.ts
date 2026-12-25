import { describe, expect, it } from "vitest";
import { Desk, FRESH, inWords, list, nextStep, phrases, restore } from "./lib";

const team = (id: string, more = {}) => ({ id, name: id, word: "", asks: "", rule: "", yes: "", no: "", own: null, ...more });
const desk = (more: object) => ({ teams: [team("ads"), team("texts"), team("live", { live: true })], live: null, draft: null, versions: { 2: { label: "two" }, 3: { label: "three" } }, ...more }) as unknown as Desk;
const draft = (more: object) => ({ label: "one", broken: [], joins: [], after: ["ads"], ...more });

describe("the next step", () => {
  it("walks from today to the last release", () => {
    expect(nextStep(desk({}), []).go).toBe("read");
    expect(nextStep(desk({ draft: draft({ joins: ["ads"] }) }), [])).toEqual({ text: "Next: release it and move ads", go: "release" });
    expect(nextStep(desk({ live: {} }), ["ads"]).text).toBe("Next: try the change texts asks for");
    expect(nextStep(desk({ live: {}, draft: draft({ label: "two", broken: ["ads"] }) }), ["ads"]).go).toBe("third");
    expect(nextStep(desk({ live: {} }), ["ads", "texts"]).go).toBe("feature");
    expect(nextStep(desk({ live: {}, teams: [team("ads"), team("x", { feature: true })] }), ["ads"]).go).toBeUndefined();
  });
  it("offers no way on when the last version is held or nobody is ready", () => {
    expect(nextStep(desk({ draft: draft({ label: "three", broken: ["ads"] }) }), ["ads"]).go).toBeUndefined();
    expect(nextStep(desk({ draft: draft({ label: "Your version", broken: ["ads"] }) }), ["ads"]).go).toBeUndefined();
    expect(nextStep(desk({ draft: draft({ after: [] }) }), []).go).toBeUndefined();
  });
});

describe("small helpers", () => {
  it("reads kept work and survives broken work", () => {
    expect(restore(null)).toBe(FRESH);
    expect(restore("{")).toBe(FRESH);
    expect(restore("[]")).toBe(FRESH);
    expect(restore(JSON.stringify({ ...FRESH, on: ["ads"] })).on).toEqual(["ads"]);
  });
  it("says things in plain words", () => {
    expect(inWords("price_given and not no_contact")).toBe("price given and not contact refused");
    expect(list(["a", "b", "c"])).toBe("a, b and c");
    expect(phrases("yes, booked\n\ncall back \ncall back")).toEqual(["yes, booked", "call back"]);
  });
});
