import { expect, test } from "vitest";
import type { Item, Workspace } from "./types";
import { addSystem, applyPatch, change, fmt, monday, newSystem, removeSystem, timeline } from "./view";

const item = (id: string, work_done: string, off: string, contract_end: string) =>
  ({ id, hours: 8, work_done, off, contract_end, notice_by: "2025-12-01" }) as Item;

const ws = {
  as_of: "2026-01-05", protect: ["fax"], decisions: { Fax: "fax", Chat: "keep-all" }, team_hours: 40,
  systems: [{ id: "fax", name: "Fax", needs: [] }, { id: "vpn", name: "Vpn", needs: ["fax"] }],
  sign_ins: { read_for: "2026-01-05", rows: 1, systems: {}, unlisted: [{ name: "NoteApp", people: 7 }] },
} as unknown as Workspace;

test("weeks start on Monday, also for a Sunday", () => {
  expect(monday("2026-01-11")).toBe("2026-01-05");
  expect(monday("2026-01-05")).toBe("2026-01-05");
  expect(fmt("2026-03-10")).toBe("10 Mar 2026");
});

test("bars follow each other and marks outside the picture are left out", () => {
  const items = {
    a: item("a", "2026-01-09", "2026-01-16", "2026-01-18"), b: item("b", "2026-01-16", "2026-01-16", "2030-01-01"),
  };
  const { weeks, bars } = timeline("2026-01-05", ["a", "b"], items);
  expect(weeks[1]).toBe("2026-01-12");
  expect(bars[0].work).toEqual([0, 5 / 7]);
  expect(bars[0].wait).toEqual([5 / 7, 12 / 7]);
  expect(bars[0].end).toBe(2);
  expect(bars[1].work).toEqual([5 / 7, 12 / 7]);
  expect(bars[1].end).toBeNull();
  expect(bars[0].notice).toBeNull();
});

test("a patch changes only what it names", () => {
  const out = applyPatch(ws, { set: { team_hours: 20 }, systems: { fax: { notice: "sent" } } });
  expect(out.team_hours).toBe(20);
  expect(out.systems[0]).toMatchObject({ name: "Fax", notice: "sent" });
  expect(out.systems[1]).toEqual(ws.systems[1]);
});

test("a removed system is gone everywhere", () => {
  const out = removeSystem(ws, "fax");
  expect(out.systems).toHaveLength(1);
  expect(out.systems[0].needs).toEqual([]);
  expect(out.protect).toEqual([]);
  expect(out.decisions).toEqual({ Chat: "keep-all" });
});

test("a tool found in the sign-ins keeps its count when it is added", () => {
  const s = newSystem(ws, "NoteApp", 7, 3);
  const out = addSystem(ws, s);
  expect(s.patient_data && !s.baa).toBe(true);
  expect(out.sign_ins!.unlisted).toEqual([]);
  expect(out.sign_ins!.systems.noteapp.people).toBe(7);
  expect(newSystem(ws, "Fax").id).toBe("fax-2");
});

test("money changes carry their sign", () => {
  expect([change(0), change(3800), change(-46800)]).toEqual(["same", "+$3,800", "−$46,800"]);
});
