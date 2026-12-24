import care from "../sample/care-platform.csv?raw";
import entra from "../sample/entra.csv?raw";
import forwards from "../sample/google-forwards.csv?raw";
import grants from "../sample/google-grants.csv?raw";
import google from "../sample/google-users.csv?raw";
import hr from "../sample/hr.csv?raw";
import devices from "../sample/intune-devices.csv?raw";
import jobs from "../sample/jobs.csv?raw";
import shared from "../sample/shared-logins.csv?raw";
import slack from "../sample/slack-members.csv?raw";
import { toCsv, type Row } from "./csv";
import { DAY, MIN, parseWhen, stamp } from "./dates";
import { analyse, emptyDesk, loadFile, markSent, readySteps, viewOf, type Desk, type Step, type Tenant } from "./desk";
import { readTable, SYSTEM, SYSTEMS, type SystemId } from "./systems";

const FILES: Record<SystemId, [string, string, string?]> = {
  hr: ["hr.csv", hr], entra: ["entra.csv", entra], google: ["google-users.csv", google], forwards: ["google-forwards.csv", forwards],
  grants: ["google-grants.csv", grants], slack: ["slack-members.csv", slack, "2026-11-11 09:00"], care: ["care-platform.csv", care],
  devices: ["intune-devices.csv", devices], shared: ["shared-logins.csv", shared], jobs: ["jobs.csv", jobs],
};

export function sampleDesk(): Desk {
  let d: Desk = { ...emptyDesk("sample"), asOf: parseWhen("2026-11-16 08:00")!, tenant: { files: {}, visits: { "t.rourke": 3 } } };
  for (const s of SYSTEMS) {
    const [name, text, taken] = FILES[s.id];
    d.tenant!.files[s.id] = text;
    d = loadFile(d, s.id, { name, text, takenAt: parseWhen(taken ?? "2026-11-16 07:40")! });
  }
  return d;
}

/** Changes rows of the invented company; `null` removes a row. */
function change(t: Tenant, system: SystemId, keys: string[], to: (r: Row) => Row | null): Tenant {
  const data = readTable(system, t.files[system]!);
  const rows = data.rows.flatMap((r) => { if (!keys.includes(SYSTEM[system].key(r))) return [r]; const n = to(r); return n ? [n] : []; });
  return { ...t, files: { ...t.files, [system]: toCsv({ ...data, rows }) } };
}

function apply(t: Tenant, d: Desk, person: string, s: Step): Tenant {
  const l = viewOf(d, person)!, keys = l.paths.filter((p) => s.paths.includes(p.id)).map((p) => p.key);
  const chosen = analyse(d).people.find((p) => p.id === s.pick);
  switch (s.act) {
    case "disable":
      if (s.system === "entra") return change(t, "entra", keys, (r) => ({ ...r, accountenabled: "False" }));
      if (s.system === "google") return change(t, "google", keys, (r) => ({ ...r, status: "Suspended" }));
      if (s.system === "slack") return change(t, "slack", keys, (r) => ({ ...r, status: "Deactivated", "billing-active": "0" }));
      return change(t, "care", keys, (r) => { const n = t.visits[r["username"]]; return { ...r, status: n ? `Pending: ${n} open visits` : "Inactive" }; });
    case "forward": return change(t, "forwards", keys, (r) => ({ ...r, forwardenabled: "False" }));
    case "revoke": return change(t, "grants", keys, () => null);
    case "rotate": return change(t, "shared", keys, (r) => ({ ...r, "last changed": stamp(d.asOf).replace("T", " "),
      "known by": r["known by"].split(";").filter((e) => !l.person.emails.includes(e.toLowerCase())).join(";") }));
    case "reassign": return { ...change(t, "care", keys, (r) => ({ ...r, status: "Inactive" })), visits: Object.fromEntries(Object.entries(t.visits).filter(([k]) => !keys.includes(k))) };
    case "promote": {
      const row = readTable(s.system, t.files[s.system]!).rows.find((r) => r["email"].toLowerCase() === chosen!.emails[0]);
      return row ? change(t, s.system, [SYSTEM[s.system].key(row)], (r) => (s.system === "slack" ? { ...r, status: "Workspace Admin" } : { ...r, role: "Administrator" })) : t;
    }
    case "handover": return change(t, "jobs", keys, (r) => ({ ...r, "runs as": chosen!.emails[0] }));
    // A device obeys only when it goes online; one that was seen in the last two days does so at once.
    case "wipe": case "retire": return change(t, "devices", keys, (r) => (d.asOf - (parseWhen(r["last check-in"]) ?? 0) < 2 * DAY ? null : { ...r, "device state": `${s.act}Pending` }));
    default: return t;
  }
}

export function carryOut(d: Desk, person: string): Desk {
  const tenant = readySteps(viewOf(d, person)).reduce((t, s) => apply(t, d, person, s), d.tenant!);
  return { ...markSent(d, person), tenant };
}

export function freshExports(d: Desk): Desk {
  const asOf = d.asOf + 30 * MIN;
  let next: Desk = { ...d, asOf };
  for (const s of SYSTEMS) {
    const text = d.tenant!.files[s.id];
    if (text !== undefined) next = loadFile(next, s.id, { name: FILES[s.id][0], text, takenAt: asOf });
  }
  return next;
}
