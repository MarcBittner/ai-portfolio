import { expect, it } from "vitest";
import type { Run, Visit } from "./api";
import { factText, parked, stage } from "./view";

const visit = (run: Partial<Run> | null, lines = 5): Visit => ({
  visit: "v", now: "13:40", positions: {}, lines: Array.from({ length: lines }, (_, i) => ({ number: i + 1, at: "13:00", text: "" })),
  run: run && ({ id: 1, status: "done", fault: "none", error: null, steps: [], lines: 5, sent: null, result: { open_lines: [], plan: {} }, ...run } as unknown as Run),
});

it("puts a new log line before a plan and before an approval", () => {
  expect(stage(visit(null))).toBe("start");
  expect(stage(visit({}))).toBe("ready");
  expect(stage(visit({}, 6))).toBe("stale");
  expect(stage(visit({ sent: { at: "", role: "supervisor", moves: [] } }, 6))).toBe("stale");
  expect(stage(visit({ status: "stopped", result: null }))).toBe("stopped");
});

it("asks before it offers a plan", () => {
  const open = { line: 5, at: "", text: "", assets: ["L4"] };
  expect(stage(visit({ result: { open_lines: [open], plan: {} } as unknown as Run["result"] }))).toBe("question");
  expect(stage(visit({ result: { open_lines: [], plan: null } as unknown as Run["result"] }))).toBe("none");
});

it("groups trucks and writes facts", () => {
  expect(parked({ T02: "S1", T01: "S1", T03: "S2" }, ["S1", "S2", "L4"])).toEqual({ S1: ["T01", "T02"], S2: ["T03"], L4: [] });
  expect(factText({ line: 1, asset: "S3", state: "down", until: "17:00", quote: "" })).toBe("S3 down until 17:00");
});
