import { expect, test } from "vitest";
import { sample } from "./sample";
import { run } from "./plan";
import { effect, headline } from "./words";

test("moving engineers to a team that waits for review says what it waits for", () => {
  const e = effect(sample(), [], { kind: "people", from: "Daily Experience", to: "Life Stages", count: 2 });
  expect(e.text).toMatch(/^No launch ships sooner\..*Life Stages waits 20 weeks for Clinical review/);
  expect(e.text).toMatch(/31,000 to 0\.$/);
});

test("the first screen names the flat launch and the desk", () => {
  const q = sample();
  const h = headline(q, run(q, []));
  expect(h.main).toBe("6 launches promised in 13 weeks. 2 will ship.");
  expect(h.sub).toMatch(/Symptom journal redesign will ship, but its beta shows no gain.*Clinical review/);
});
