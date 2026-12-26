import { expect, test } from "vitest";
import type { Report, State, Verdict } from "./types";
import { changes, headline, nextId, reopen } from "./view";

const v = (id: string, state: State, kind: Verdict["kind"] = "only_when") => ({ id, state, kind, text: `Rule ${id}` }) as Verdict;
const r = (...checks: Verdict[]) => ({ checks, ready: checks.length > 0 && checks.every((c) => c.state === "holds") }) as Report;

test("a rule that holds only because nothing runs is not counted as ready", () => {
  expect(headline(r(v("a", "holds"), v("b", "idle")))).toBe("Not ready: 1 of 2 checks does not pass");
  expect(headline(r(v("a", "holds")))).toBe("Ready: all 1 checks hold");
  expect(headline(r())).toBe("No rules to check yet");
});

test("a repair that strands the customer is told next to the rule it saved", () => {
  expect(changes(r(v("a", "broken"), v("g", "holds", "goal")), r(v("a", "holds"), v("g", "broken", "goal")))).toEqual([
    'Rule a: was "can be broken", now "holds".', 'Rule g: was "works", now "customer is stuck".']);
});

test("a damaged saved script is ignored", () => {
  for (const bad of [null, "", "{", "null", '{"script":1}']) expect(reopen(bad)).toBeNull();
});

test("a new id is free", () => expect(nextId(["R1", "R2"], "R")).toBe("R3"));
