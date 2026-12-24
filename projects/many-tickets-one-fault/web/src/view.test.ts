import { expect, test } from "vitest";
import type { Fault, Rehearsal, Report } from "./types";
import { advice, clock, decoded, headline, reasons, silent } from "./view";

const fault = { letter: "A", tickets: ["1", "2"], visit: false, where: "SW1 Gi1", fix: { target: "SW1" },
  devices: [{ asset: "a", ticket: true }, { asset: "b", ticket: true }, { asset: "c", ticket: false }] } as unknown as Fault;
const report = (states: string[], faults: Fault[]) =>
  ({ faults, tickets: states.map((state) => ({ state })) }) as unknown as Report;

test("the headline counts waiting tickets, not all tickets", () => {
  expect(headline(report(["fault", "fault", "clean", "fixed"], [fault])))
    .toBe("2 tickets come from 1 network fault. 1 other ticket passes every network check.");
  expect(headline(report(["fixed", "clean"], []))).toBe("No network fault left. 1 ticket to work at the desk.");
  expect(headline(report([], []))).toBe("No network fault left.");
  expect(headline(report(["unknown", "unchecked"], []))).toBe("No network fault left. 2 tickets cannot be judged from these files.");
});

test("the advice names the devices that nobody reported", () => {
  expect(silent(fault)).toBe(1);
  expect(advice(fault)).toBe(
    "It is behind 2 tickets and stops 1 device nobody has reported yet. You can fix it from your desk, on SW1.");
  expect(advice({ ...fault, visit: true })).toContain("You have to go there: SW1 Gi1.");
  expect(advice({ ...fault, fix: null })).toContain("no command to suggest");
});

test("devices that break for the same reason share a line", () => {
  const r = { broken: [{ asset: "x", why: "v" }, { asset: "y", why: "v" }, { asset: "z", why: "w" }] } as unknown as Rehearsal;
  expect(reasons(r)).toEqual([{ why: "v", assets: ["x", "y"] }, { why: "w", assets: ["z"] }]);
});

test("the time of a ticket keeps its half of the day", () => {
  expect(["2026-03-09 07:52", "3/9/2026 1:05:10 PM", "03/09/2026 12:30 AM", "2026-03-09T13:05:00", "monday"].map(clock))
    .toEqual(["7:52", "1:05 PM", "12:30 AM", "13:05", ""]);
});

test("a damaged address does not stop the page", () => {
  expect([decoded("a%20b"), decoded("%"), decoded()]).toEqual(["a b", "", ""]);
});
