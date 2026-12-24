import { expect, test } from "vitest";
import type { State, Tool } from "./types";
import { byUrgency, headline } from "./view";

const state = (open: number, gate: boolean) => ({ score: { known: 7, caught: 1, open }, gate }) as State;

test("missed leaks come first and clean tools last", () => {
  const tools = [["a", "clean"], ["b", "caught"], ["d", "missed"], ["c", "missed"]].map(
    ([name, verdict]) => ({ name, verdict }) as Tool);
  expect(byUrgency(tools).map((t) => t.name)).toEqual(["c", "d", "b", "a"]);
});

test("the headline never claims safety while something leaks", () => {
  expect(headline(state(7, true))).toContain("7 other agent tools still leak");
  expect(headline(state(1, false))).toContain("1 other agent tool still leaks");
  expect(headline(state(0, false))).toContain("Nothing stops a new copy yet");
  expect(headline(state(0, true))).toContain("watches for new copies");
});
