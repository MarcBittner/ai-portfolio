import { expect, test } from "vitest";
import type { State, Tool } from "./types";
import { byUrgency, headline, nextStep } from "./view";

const state = (open: number, gate: boolean) => ({ score: { known: 7, caught: 1, open }, gate, tools: Array(12).fill({}) }) as State;

test("missed leaks come first and clean tools last", () => {
  const tools = [["a", "clean"], ["b", "caught"], ["d", "missed"], ["c", "missed"]].map(
    ([name, verdict]) => ({ name, verdict }) as Tool);
  expect(byUrgency(tools).map((t) => t.name)).toEqual(["c", "d", "b", "a"]);
});

test("the headline never claims safety while something leaks", () => {
  expect(headline(state(7, true))).toContain("7 other agent tools still leak");
  expect(headline(state(1, false))).toContain("1 other agent tool still leaks");
  expect(headline(state(0, false))).toContain("Nothing stops a new copy yet");
  expect(headline(state(0, true))).toContain("all 12 agent tools, and the merge check looks for new copies");
});

test("the marked button follows the path from the missed leaks to the blocked pull request", () => {
  const at = (caught: number, verdict: string, gate: boolean, pull: string) => nextStep({
    score: { known: 7, caught, open: 0 }, rule: { on: [], knows_report: true, changes: [] }, gate,
    tools: [{ verdict }], pulls: [{ verdict: pull }] } as unknown as State);
  expect(at(1, "caught", false, "not checked")).toBe("widen");
  expect(at(7, "caught", false, "not checked")).toBe("fix");
  expect(at(7, "fixed", false, "not checked")).toBe("gate");
  expect(at(7, "fixed", true, "blocked")).toBe("pulls");
  expect(at(7, "fixed", true, "can merge")).toBe("done");
});
