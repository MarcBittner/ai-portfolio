import { expect, test } from "vitest";
import type { Option, Plan, Row, Week } from "./types";
import { dead, moves, newId, reopen, restart, toCsv, withoutClient } from "./view";

const row = (x: Partial<Row>): Row => ({ id: "K1", client: "a", title: "Patch", rank: "high", state: "planned", day: 1,
  engineer: "E1", downtime: 1, hours: 1, due_label: "Fri 6 Mar", due_index: 4, day_label: "Tue 3 Mar", days: [],
  points: 0, ...x });
const plan = (...changes: Row[]) => ({ changes }) as unknown as Plan;

test("a rescued, a lost and a moved change each get their own sentence", () => {
  const before = plan(row({ state: "missed", day: null, day_label: null }), row({ id: "K2", title: "Kernel" }), row({ id: "K3", title: "Agent" }));
  const after = plan(row({}), row({ id: "K2", title: "Kernel", state: "missed", day: null, day_label: null }),
    row({ id: "K3", title: "Agent", day: 2, day_label: "Wed 4 Mar" }));
  expect(moves(before, after)).toEqual([
    "Patch: now makes its date, on Tue 3 Mar.",
    "Kernel: now misses its date (Fri 6 Mar), not in the plan.",
    "Agent: was on Tue 3 Mar, now on Wed 4 Mar.",
  ]);
});

test("no difference gives no sentence", () => expect(moves(plan(row({})), plan(row({})))).toEqual([]));

test("steps that fail for one reason are told once", () => {
  const o = (label: string, effect: string, helps = false) => ({ label, effect, helps }) as Option;
  expect(dead([o("a", "x"), o("b", "x"), o("c", "y"), o("d", "z", true)]))
    .toEqual([{ effect: "x", labels: ["a", "b"] }, { effect: "y", labels: ["c"] }]);
});

test("a title with a comma or a quote survives the trip to text", () => {
  const week = { changes: [{ id: "K1", client: "a", title: 'A, "b"', rank: "high", date: null, downtime: 1, hours: 2,
    shares_restart: false, prevents: 0 }] } as unknown as Week;
  expect(toCsv(week).split("\n")[1]).toBe('K1,a,"A, ""b""",high,,1,2,false,0');
});

test("a damaged saved week is ignored", () => {
  for (const bad of [null, "", "{", "null", "[]", '{"start":"x"}']) expect(reopen(bad)).toBeNull();
});

test("a new id is one that is free", () => expect(newId(["K1", "K3"], "K")).toBe("K2"));

test("an extra window keeps its date when the plan starts later", () => {
  const week = { start: "2026-03-04", clients: [{ id: "a", extra_days: [1, 5] }] } as unknown as Week;
  expect(restart(week, "2026-03-02").clients[0].extra_days).toEqual([3]);
});

test("a removed client takes its changes, outages and access along", () => {
  const week = { clients: [{ id: "a" }, { id: "b" }], changes: [{ client: "a" }, { client: "b" }], incidents: [{ client: "a" }],
    engineers: [{ access: ["a", "b"] }] } as unknown as Week;
  expect(withoutClient(week, "a")).toEqual({ clients: [{ id: "b" }], changes: [{ client: "b" }], incidents: [], engineers: [{ access: ["b"] }] });
});
