import { expect, test } from "vitest";
import type { Fault, Rehearsal, Report } from "./types";
import { advice, headline, reasons, silent } from "./view";

const fault = { letter: "A", tickets: ["1", "2"], visit: false, where: "SW1 Gi1", fix: { target: "SW1" },
  devices: [{ asset: "a", ticket: true }, { asset: "b", ticket: true }, { asset: "c", ticket: false }] } as unknown as Fault;
const report = (states: string[], faults: Fault[]) =>
  ({ faults, tickets: states.map((state) => ({ state })) }) as unknown as Report;

test("the headline counts waiting tickets, not all tickets", () => {
  expect(headline(report(["fault", "fault", "clean", "fixed"], [fault])))
    .toBe("2 tickets come from 1 network fault. 1 ticket has nothing to do with the network.");
  expect(headline(report(["fixed", "clean"], []))).toBe("No network fault left. 1 ticket to work at the desk.");
  expect(headline(report([], []))).toBe("No network fault left.");
});

test("the advice names the devices that nobody reported", () => {
  expect(silent(fault)).toBe(1);
  expect(advice(fault)).toBe(
    "Fixing it closes 2 tickets and helps 1 device nobody has reported yet. You can do it from your desk, on SW1.");
  expect(advice({ ...fault, visit: true })).toContain("You have to go there: SW1 Gi1.");
});

test("devices that break for the same reason share a line", () => {
  const r = { broken: [{ asset: "x", why: "v" }, { asset: "y", why: "v" }, { asset: "z", why: "w" }] } as unknown as Rehearsal;
  expect(reasons(r)).toEqual([{ why: "v", assets: ["x", "y"] }, { why: "w", assets: ["z"] }]);
});
