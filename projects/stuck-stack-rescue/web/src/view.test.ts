import { expect, test } from "vitest";
import type { Plan, Red, Round } from "./types";
import { count, gateHeadline, name, nextRounds, notAllowed, planSentence, shortReason, toggle } from "./view";

const round = (status: string): Round => ({ skip: [], status, errors: [], failed: [], command: "" });

test("the request ids are cut from a failure message", () => {
  expect(shortReason('Resource handler returned message: "Cannot upgrade postgres from 16.4 to 14.12 (Service: Rds, '
    + 'Status Code: 400, Request ID: ab-1)" (RequestToken: x, HandlerErrorCode: InvalidRequest)'))
    .toBe("Cannot upgrade postgres from 16.4 to 14.12 (Service: Rds, Status Code: 400)");
  expect(shortReason("Resource update cancelled")).toBe("Resource update cancelled");
});

test("a plan that skips nothing says so", () => {
  const p: Plan = { skip: [], repair: ["a"], wait: ["b"], decide: [], leave: ["c"], next_failures: [], red: 3, complete: true };
  expect(planSentence(p)).toBe("Skip none, repair 1, wait for 1, leave 1 alone.");
});

test("only a refused call is dropped from the history", () => {
  const a = { skip: ["a"], done: [] }, b = { skip: ["b"], done: [] }, c = { skip: ["c"], done: [] };
  expect(nextRounds([a, b], [round("REFUSED"), round("UPDATE_ROLLBACK_FAILED")], c)).toEqual([b, c]);
});

test("only skipped resources that AWS would refuse are counted", () => {
  const red = [{ token: "a", skippable: true }, { token: "b", skippable: false }, { token: "c", skippable: false }] as Red[];
  expect(notAllowed(red, { skip: ["a", "b"], done: [] }).map((r) => r.token)).toEqual(["b"]);
  expect([count(1, "is", "are"), count(2, "is", "are")]).toEqual(["1 is", "2 are"]);
});

test("a deploy with an open question is not called clear", () => {
  const gate = { clear: true, problems: [], notes: [] };
  expect(gateHeadline(gate).tone).toBe("good");
  expect(gateHeadline({ ...gate, notes: ["Database is no longer in the template, so the next deploy deletes it."] }).tone).toBe("warn");
  expect(gateHeadline({ ...gate, clear: false }).tone).toBe("bad");
});

test("names and toggles", () => {
  expect(name("child-1.Db")).toEqual({ stack: "child-1", logical: "Db" });
  expect(name("Db")).toEqual({ stack: "", logical: "Db" });
  expect(toggle(toggle(["a"], "b"), "a")).toEqual(["b"]);
});
