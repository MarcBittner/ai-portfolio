import { expect, test } from "vitest";
import { load, save, start } from "./saved";

const box = (v: string | null = null) => {
  let kept = v;
  return { getItem: () => kept, setItem: (_: string, x: string) => { kept = x; } };
};

test("a plan comes back after a reload", () => {
  const b = box();
  const s = { ...start(), moves: [{ kind: "stop" as const, launch: "Symptom journal redesign" }], heard: ["leave"] };
  save(b, s);
  expect(load(b)).toEqual(s);
});

test.each([null, "", "{", "{}", '{"quarter":{"weeks":13}}', '{"quarter":{"weeks":1e9,"teams":[],"launches":[]},"moves":[],"heard":[]}'])(
  "a kept state that cannot be read gives the sample: %s", (v) => expect(load(box(v))).toEqual(start()));

test("a blocked store does not stop the app", () => expect(load(null)).toEqual(start()));
