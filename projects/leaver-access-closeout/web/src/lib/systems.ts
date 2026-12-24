import { parseTable, type Row, type Table } from "./csv";
import { parseWhen } from "./dates";

export type SystemId = "hr" | "entra" | "google" | "forwards" | "grants" | "slack" | "care" | "devices" | "shared" | "jobs";
export type AccountSystem = "entra" | "google" | "slack" | "care";
export interface ExportFile { name: string; text: string; takenAt: number; sha256?: string; }

export interface SystemDef { id: SystemId; name: string; source: string; needs: string[]; key: (r: Row) => string; }

export const SYSTEMS: SystemDef[] = [
  { id: "hr", name: "Staff list", source: "HR system: everyone, with last day, leave type and offboarding ticket",
    needs: ["Employee ID", "Legal First Name", "Last Name", "Work Email", "Status", "Last Day"], key: (r) => r["employee id"] },
  { id: "entra", name: "Microsoft Entra ID", source: "Entra admin center: Users, Download users",
    needs: ["userPrincipalName", "displayName", "id", "accountEnabled"], key: (r) => r["userprincipalname"].toLowerCase() },
  { id: "google", name: "Google Workspace", source: "Admin console: Users, Download users, all columns",
    needs: ["First Name", "Last Name", "Email Address", "Status", "Last Sign In"], key: (r) => r["email address"].toLowerCase() },
  { id: "forwards", name: "Mail forwarding", source: "gam all users print forwards",
    needs: ["User", "forwardEnabled", "forwardTo"], key: (r) => r["user"].toLowerCase() },
  { id: "grants", name: "App grants", source: "gam all users print tokens",
    needs: ["user", "clientId", "displayText"], key: (r) => `${r["user"].toLowerCase()}|${r["clientid"]}` },
  { id: "slack", name: "Slack", source: "Slack admin: Manage members, Export member list",
    needs: ["email", "status", "has-2fa", "has-sso", "userid", "fullname"], key: (r) => (r["email"] || r["userid"]).toLowerCase() },
  { id: "care", name: "Care platform", source: "Care platform: user list, all statuses",
    needs: ["Username", "Display Name", "Email", "Role", "Status", "Login Method", "MFA", "Last Login"], key: (r) => r["username"].toLowerCase() },
  { id: "devices", name: "Intune devices", source: "Intune admin center: Devices, All devices, Export",
    needs: ["Device ID", "Device name", "Last check-in", "Ownership", "Device state", "Encrypted", "Primary user UPN"], key: (r) => r["device id"] },
  { id: "shared", name: "Shared logins", source: "Password vault: shared items and who knows them",
    needs: ["Login", "System", "Known By", "Last Changed", "Reaches Member Records"], key: (r) => r["login"].toLowerCase() },
  { id: "jobs", name: "Jobs that run as a person", source: "Your own list of automations",
    needs: ["Job", "System", "Runs As", "Reaches Member Records", "If It Stops"], key: (r) => r["job"].toLowerCase() },
];
export const SYSTEM = Object.fromEntries(SYSTEMS.map((s) => [s.id, s])) as Record<SystemId, SystemDef>;
export const ACCOUNTS: AccountSystem[] = ["entra", "google", "slack", "care"];

export function readTable(id: SystemId, text: string): Table {
  const t = parseTable(text);
  const missing = SYSTEM[id].needs.filter((n) => !t.keys.includes(n.toLowerCase()));
  if (missing.length) throw new Error(`${SYSTEM[id].name}: this file has no column ${missing.map((m) => `"${m}"`).join(", ")}.`);
  const seen = new Map<string, number>();
  t.rows.forEach((r, i) => {
    const key = SYSTEM[id].key(r);
    if (!key) throw new Error(`${SYSTEM[id].name}: line ${t.lines[i]} has no ${SYSTEM[id].needs[0]}.`);
    if (seen.has(key)) throw new Error(`${SYSTEM[id].name}: ${key} is on line ${seen.get(key)} and again on line ${t.lines[i]}.`);
    seen.set(key, t.lines[i]);
  });
  return t;
}

const cache = new WeakMap<ExportFile, Table>();
export function table(id: SystemId, file: ExportFile): Table {
  let t = cache.get(file);
  if (!t) cache.set(file, (t = readTable(id, file.text)));
  return t;
}

const yes = (v: string | undefined) => /^(true|yes|1|y)$/i.test(v ?? "");
export { yes };

export interface Account { name: string; emails: string[]; status: string; active: boolean; known: boolean; sso: boolean; mfa: boolean; admin: boolean; lastUse: number | null; }

const CLOSED: Record<AccountSystem, RegExp> = {
  entra: /^false$/i, google: /^(suspended|archived|deleted)$/i, slack: /^deactivated$/i, care: /^(inactive|disabled|deactivated|removed)$/i,
};
const ACTIVE: Record<AccountSystem, RegExp> = {
  entra: /^true$/i, google: /^active$/i, slack: /(member|admin|owner|guest)/i, care: /^active$/i,
};

export function account(id: AccountSystem, r: Row): Account {
  const base = (name: string, emails: string[], status: string) =>
    ({ name, emails: emails.map((e) => e.toLowerCase()).filter(Boolean), status, active: !CLOSED[id].test(status), known: CLOSED[id].test(status) || ACTIVE[id].test(status) });
  switch (id) {
    case "entra": return { ...base(r["displayname"], [r["userprincipalname"], r["mail"] ?? ""], r["accountenabled"]), status: `accountEnabled ${r["accountenabled"]}`, sso: false, mfa: true, admin: false, lastUse: null };
    case "google": return { ...base(`${r["first name"]} ${r["last name"]}`, [r["email address"]], r["status"]), sso: false, mfa: true, admin: false, lastUse: parseWhen(r["last sign in"]) };
    case "slack": return { ...base(r["fullname"], [r["email"]], r["status"]), sso: yes(r["has-sso"]), mfa: yes(r["has-2fa"]), admin: /(admin|owner)/i.test(r["status"]), lastUse: null };
    case "care": return { ...base(r["display name"], [r["email"]], r["status"]), sso: /sso|single/i.test(r["login method"]), mfa: yes(r["mfa"]), admin: /admin/i.test(r["role"]), lastUse: parseWhen(r["last login"]) };
  }
}

/** Finds the export a file is by its columns; the one that explains the most columns wins. */
export function recognise(text: string): SystemId {
  const keys = parseTable(text).keys;
  const hit = SYSTEMS.filter((s) => s.needs.every((n) => keys.includes(n.toLowerCase()))).sort((a, b) => b.needs.length - a.needs.length)[0];
  if (!hit) throw new Error("its columns fit none of the exports listed below.");
  return hit.id;
}
