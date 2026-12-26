import type { Firm, Plan, Step } from "./engine";

export const STEPS: Step[] = [
  { id: "admin", name: "Separate admin accounts, with MFA", short: "Admins", skill: 0, base: 6, perStaff: 0, floor: true, inFreeze: true, needs: [] },
  { id: "mfa", name: "MFA for all staff", short: "MFA", skill: 0, base: 8, perStaff: 0.25, floor: true, inFreeze: false, needs: ["admin"] },
  { id: "legacy", name: "Block old sign-in methods", short: "Old sign-in", skill: 0, base: 4, perStaff: 0.05, floor: true, inFreeze: false, needs: ["mfa"] },
  { id: "sensor", name: "Endpoint sensor on all computers", short: "Sensor", skill: 1, base: 8, perStaff: 0.3, floor: true, inFreeze: false, needs: [] },
  { id: "mail", name: "Mail filtering", short: "Mail", skill: 2, base: 6, perStaff: 0.05, floor: true, inFreeze: false, needs: [] },
  { id: "logs", name: "Logs to the 24x7 monitoring provider", short: "Logs", skill: 2, base: 10, perStaff: 0, floor: true, inFreeze: true, needs: ["admin", "sensor"] },
  { id: "connect", name: "Connect to the shared platform", short: "Connect", skill: 1, base: 14, perStaff: 0.1, floor: false, inFreeze: false, needs: ["mfa", "legacy", "sensor", "mail", "logs"] },
];

const TAX = { freezeFrom: "2027-02-01", freezeTo: "2027-04-15" };
const firm = (id: string, name: string, staff: number, files: number, closes: string, connectBy: string, done: string[], season = TAX): Firm =>
  ({ id, name, staff, files, closes, ...season, connectBy, done, failsFirst: [] });

export const sample = (): Plan => ({
  start: "2027-01-04",
  hours: [40, 40, 30],
  extra: [0, 0, 0],
  extraWeeks: 0,
  steps: STEPS.map((s) => ({ ...s, needs: [...s.needs] })),
  firms: [
    firm("f1", "Harrow & Slate", 60, 6200, "2026-10-01", "2027-01-29", ["admin", "mfa"]),
    firm("f2", "Cobalt Ridge CPAs", 85, 9800, "2026-11-02", "2027-01-29", ["admin"]),
    firm("f3", "Marrow Creek Bookkeeping", 40, 2100, "2026-11-16", "2027-02-26", [], { freezeFrom: "2027-01-25", freezeTo: "2027-02-05" }),
    firm("f4", "Fennimore Bay Tax", 70, 14600, "2026-12-01", "2027-05-28", []),
    firm("f5", "Tamsin Audit Partners", 50, 3400, "2026-12-15", "2027-04-30", ["admin", "sensor"], { freezeFrom: "2027-01-18", freezeTo: "2027-03-31" }),
    firm("f6", "Quarrystone Tax Group", 45, 8300, "2027-02-15", "2027-06-25", []),
  ],
});
