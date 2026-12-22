import { expect, test } from "vitest";
import { flaggedFills, supported } from "./view";

test("only supported sentences are sent to be saved", () => {
  const rows = [{ text: "a", cites: ["RX"], ok: true, problem: null }, { text: "b", cites: [], ok: false, problem: "x" }];
  expect(supported(rows)).toEqual([{ text: "a", cites: ["RX"] }]);
});

test("fills named by any finding are marked", () => {
  expect([...flaggedFills([{ fills: [1, 2] }, { fills: [2] }])]).toEqual([1, 2]);
});
