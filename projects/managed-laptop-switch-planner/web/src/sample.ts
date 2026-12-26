import { DAY } from "./engine";
import type { Device, Input, Person, Settings, SignIn } from "./engine";

export const SETTINGS: Settings = { silentDays: 7, minOs: { macOS: 14, Windows: 11, iOS: 17, Android: 14 }, fixHours: 1.5, ticketHours: 0.75, desk: { "US West": 4, Europe: 2, India: 0 }, deadline: 9, pilot: "IT" };

const FIRST = "Ada Ben Cleo Dev Elif Finn Gita Hana Ivan Jun Kira Leo Mina Nils Oona Pavel Quinn Ravi Sana Theo Uma Vik Wren Yara Zane Asha Bram Cora Dario Esme Femi Greta Hugo Isha Joel Kavya".split(" ");
const LAST = "BCDFGHKLMNPRSTVW".split("");
const APPS: Record<string, string[]> = { Engineering: ["Code host", "Cloud console", "Chat"], Support: ["Ticket desk", "Chat"], Sales: ["CRM", "Chat"], Finance: ["Payroll", "Ledger"], People: ["HR records", "Chat"], Marketing: ["Web editor", "Chat"], IT: ["Admin console", "Chat"] };
/** Faults per team, in the order they are handed out: s silent, o old system, e not encrypted, u not enrolled, p private machine, c contractor on a private machine, a away, 2 second device. */
const TEAMS: [string, [string, number][], string][] = [
  ["Engineering", [["US West", 18], ["Europe", 14], ["India", 12]], "sou2sceoup2sucs2"],
  ["Support", [["US West", 8], ["Europe", 6], ["India", 10]], "sscupsoa"],
  ["Sales", [["US West", 12], ["Europe", 8]], "2so2sa2"],
  ["Finance", [["US West", 6], ["Europe", 2]], "o"],
  ["People", [["US West", 4], ["Europe", 2]], ""],
  ["Marketing", [["US West", 5], ["Europe", 4]], "s2c"],
];

/** `now` is the Monday morning on which the lists were exported. */
export function sample(now: number): Input {
  const people: Person[] = [], devices: Device[] = [], signIns: SignIn[] = [];
  let n = 0;
  const seen = (p: string, app: string, serial: string, daysAgo: number) => signIns.push({ person: p, app, serial, time: now - Math.round(daysAgo * 1440) * 60_000 });
  for (const [team, regions, faults] of TEAMS) {
    const size = regions.reduce((a, r) => a + r[1], 0), step = Math.floor(size / (faults.length || 1));
    let at = 0;
    for (const [region, count] of regions) for (let k = 0; k < count; k++, at++, n++) {
      const name = `${FIRST[n % FIRST.length]} ${LAST[Math.floor(n / FIRST.length) * 5 % LAST.length]}${LAST[(n * 3) % LAST.length].toLowerCase()}.`, id = `${name.toLowerCase().replace(/[ .]/g, "")}${n}`;
      const f = at % step === step - 1 ? faults[Math.floor(at / step)] : undefined, serial = `C${(70_001 + n * 37).toString(36).toUpperCase()}`;
      people.push({ id, name, team, region, kind: f === "c" ? "contractor" : "employee", onCall: team === "Engineering" && at % 11 === 5 });
      const windows = team === "Finance" || n % 5 === 0, own = f === "p" || f === "c";
      if (!own) devices.push({ serial, owner: id, company: true, managed: f !== "u", os: f === "o" ? (windows ? "Windows 10" : "macOS 13.6") : windows ? "Windows 11" : `macOS ${n % 3 ? "15.3" : "14.7"}`, encrypted: f !== "e", lastSeen: f === "u" ? null : now - Math.round((f === "s" ? 8 + (n % 9) : 0.05 + (n % 7) * 0.4) * 1440) * 60_000 });
      if (f === "a") { devices[devices.length - 1].managed = false; devices[devices.length - 1].lastSeen = null; seen(id, APPS[team][0], serial, 41); continue; }
      APPS[team].forEach((app, j) => seen(id, app, own ? "" : serial, 0.4 + j + (n % 4)));
      if (f === "2") seen(id, "Chat", "", 1.5);
    }
  }
  const extra = (id: string, name: string, team: string, kind: Person["kind"]) => people.push({ id, name, team, region: "US West", kind, onCall: false });
  extra("deploy-bot", "Deploy job", "Engineering", "service"); seen("deploy-bot", "Code host", "", 0.1); seen("deploy-bot", "Cloud console", "", 0.1);
  extra("payroll-sync", "Payroll export", "Finance", "service"); seen("payroll-sync", "Payroll", "", 2.2);
  for (const [id, name] of [["ito1", "Omar Vt."], ["ito2", "Lin Kd."], ["ito3", "Tess Rg."]]) { people.push({ id, name, team: "IT", region: "US West", kind: "employee", onCall: true }); devices.push({ serial: `C-${id}`, owner: id, company: true, managed: true, os: "macOS 15.3", encrypted: true, lastSeen: now - 0.1 * DAY }); APPS.IT.forEach((a, j) => seen(id, a, `C-${id}`, 0.3 + j)); }
  extra("emergency-1", "Emergency account 1", "IT", "emergency"); extra("emergency-2", "Emergency account 2", "IT", "emergency");
  return { now, people, devices, signIns, marks: {} };
}

export interface News { text: string; short: string; apply: (i: Input, s: Settings) => { input?: Input; settings?: Settings } }
const shift = (i: Input, days: number): Input => ({ ...i, devices: i.devices.map((d) => ({ ...d, lastSeen: d.lastSeen === null ? null : d.lastSeen + days * DAY })) });
export const repairSync = (i: Input) => shift(i, 8);
export const NEWS: News[] = [
  { text: "The device sync has been dead for 8 days", short: "The last check-in in the device list is 8 days old.", apply: (i) => ({ input: shift(i, -8) }) },
  { text: "The Europe help desk is out", short: "The Europe desk has no hours.", apply: (_, s) => ({ settings: { ...s, desk: { ...s.desk, Europe: 0 } } }) },
  { text: "The auditor wants it by Thursday", short: "The last day for a switch is Thursday of week 1.", apply: (_, s) => ({ settings: { ...s, deadline: 3 } }) },
];
