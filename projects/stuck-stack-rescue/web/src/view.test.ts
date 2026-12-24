import { expect, test } from "vitest";
import type { Plan, Round } from "./types";
import { name, nextRounds, planSentence, shortReason, toggle } from "./view";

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

test("names and toggles", () => {
  expect(name("child-1.Db")).toEqual({ stack: "child-1", logical: "Db" });
  expect(name("Db")).toEqual({ stack: "", logical: "Db" });
  expect(toggle(toggle(["a"], "b"), "a")).toEqual(["b"]);
});
