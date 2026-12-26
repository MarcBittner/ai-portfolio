import { MAX_TEAMS, plural } from "./engine";
import type { Device, Input, Judged, Kind, Person, Plan, Settings, SignIn } from "./engine";

export const COLUMNS = { people: "person,name,team,region,kind,on_call", devices: "serial,owner,company,managed,os,encrypted,last_seen", signIns: "person,app,serial,time" };
export type ListName = keyof typeof COLUMNS;
export const LIMITS: Record<ListName, number> = { people: 2000, devices: 4000, signIns: 60_000 };
export const LAST_DAY = 14;
export const dayName = (d: number) => `${["Mon", "Tue", "Wed", "Thu", "Fri"][d % 5]}, week ${Math.floor(d / 5) + 1}`;
export const h = (n: number) => `${Number(n.toFixed(2))} h`;
export { plural };
const iso = (t: number | null) => (t === null ? "" : `${new Date(t).toISOString().slice(0, 16)}Z`);
export const stamp = (t: number) => iso(t).replace("T", " ").replace("Z", " UTC");
const cell = (v: string) => { const s = /^[=+\-@\t]/.test(v) ? `'${v}` : v; return /[",\n]/.test(s) ? `"${s.replace(/"/g, '""')}"` : s; };
const yes = (b: boolean) => (b ? "yes" : "no");
export function toCsv(i: Input): Record<ListName, string> {
  const rows = (head: string, l: string[][]) => [head, ...l.map((r) => r.map(cell).join(","))].join("\n");
  return {
    people: rows(COLUMNS.people, i.people.map((p) => [p.id, p.name, p.team, p.region, p.kind, yes(p.onCall)])),
    devices: rows(COLUMNS.devices, i.devices.map((d) => [d.serial, d.owner, yes(d.company), yes(d.managed), d.os, yes(d.encrypted), iso(d.lastSeen)])),
    signIns: rows(COLUMNS.signIns, i.signIns.map((s) => [s.person, s.app, s.serial, iso(s.time)])),
  };
}

function cells(line: string): string[] {
  const out: string[] = []; let cur = "", quoted = false;
  for (let i = 0; i < line.length; i++) {
    const c = line[i];
    if (quoted) { if (c === '"' && line[i + 1] === '"') { cur += c; i++; } else if (c === '"') quoted = false; else cur += c; }
    else if (c === '"') quoted = true; else if (c === ",") { out.push(cur.trim()); cur = ""; } else cur += c;
  }
  if (quoted) throw new Error("a quote is opened and not closed");
  return [...out, cur.trim()];
}
const TITLE: Record<ListName, string> = { people: "People", devices: "Devices", signIns: "Sign-ins" };
function table<T>(name: ListName, text: string, need: string[], row: (get: (c: string) => string) => T): T[] {
  const lines = text.replace(/^\uFEFF/, "").split(/\r?\n/), head = lines.findIndex((l) => l.trim());
  if (head < 0) throw new Error(`${TITLE[name]}: the box is empty.`);
  const names = cells(lines[head]).map((x) => x.toLowerCase().replace(/[ -]/g, "_")), missing = need.filter((c) => !names.includes(c));
  if (missing.length) throw new Error(`${TITLE[name]}: the first line must name the columns. Missing: ${missing.join(", ")}.`);
  const out: T[] = [];
  lines.forEach((l, i) => {
    if (i <= head || !l.trim()) return;
    if (out.length >= LIMITS[name]) throw new Error(`${TITLE[name]}: the page reads up to ${LIMITS[name].toLocaleString("en-US")} lines.`);
    try { const c = cells(l); out.push(row((k) => (names.includes(k) ? (c[names.indexOf(k)] ?? "").slice(0, 100) : ""))); }
    catch (e) { throw new Error(`${TITLE[name]}, line ${i + 1}: ${(e as Error).message}.`); }
  });
  if (!out.length) throw new Error(`${TITLE[name]}: there is a header but no line under it.`);
  return out;
}
const must = (v: string, k: string) => { if (!v) throw new Error(`${k} is empty`); return v; };
const bool = (v: string, k: string) => { const x = v.toLowerCase(); if (["yes", "true", "1", "y"].includes(x)) return true; if (["no", "false", "0", "n"].includes(x)) return false; throw new Error(`${k} "${v}" is neither yes nor no`); };
const time = (v: string, k: string) => {
  const m = /^(\d{4})-(\d\d)-(\d\d)(?:[T ](\d\d:\d\d)(?::\d\d(?:\.\d+)?)?)?\s*(Z|UTC|[+-]\d\d:?\d\d)?$/.exec(v), back = m && new Date(Date.UTC(+m[1], +m[2] - 1, +m[3]));
  const t = m && back!.getUTCDate() === +m[3] && back!.getUTCMonth() === +m[2] - 1 ? Date.parse(`${m[1]}-${m[2]}-${m[3]}T${m[4] ?? "00:00"}:00${!m[5] || m[5] === "UTC" ? "Z" : m[5]}`) : NaN;
  if (Number.isNaN(t)) throw new Error(`${k} "${v}" is no date. Write 2026-03-09 14:05`);
  if (t > Date.now() + 86_400_000) throw new Error(`${k} "${v}" lies in the future`);
  return t;
};
const KINDS: Kind[] = ["employee", "contractor", "service", "emergency"];

/** Reads the three lists together, or throws an error that names the list and the line. */
export function parseLists(text: Record<ListName, string>): Input {
  const ids = new Set<string>(), serials = new Set<string>();
  const people = table<Person>("people", text.people, ["person", "team", "region"], (g) => {
    const id = must(g("person"), "person").toLowerCase(), kind = (g("kind").toLowerCase() || "employee") as Kind;
    if (ids.has(id)) throw new Error(`"${id}" is there twice`);
    if (!KINDS.includes(kind)) throw new Error(`kind "${kind}" is not one of ${KINDS.join(", ")}`);
    ids.add(id);
    return { id, name: g("name") || id, team: must(g("team"), "team"), region: must(g("region"), "region"), kind, onCall: g("on_call") ? bool(g("on_call"), "on_call") : false };
  });
  const teams = new Set(people.map((p) => p.team)).size;
  if (teams > MAX_TEAMS) throw new Error(`People: ${teams} teams are too many. The plan takes up to ${MAX_TEAMS}; join the small ones.`);
  const devices = table<Device>("devices", text.devices, ["serial", "owner", "managed", "os", "encrypted", "last_seen"], (g) => {
    const serial = must(g("serial"), "serial");
    if (serials.has(serial)) throw new Error(`serial "${serial}" is there twice`);
    serials.add(serial);
    return { serial, owner: g("owner").toLowerCase(), company: g("company") ? bool(g("company"), "company") : true, managed: bool(g("managed"), "managed"), os: g("os"), encrypted: bool(g("encrypted"), "encrypted"), lastSeen: g("last_seen") ? time(g("last_seen"), "last_seen") : null };
  });
  const strangers = new Set<string>();
  const signIns = table<SignIn>("signIns", text.signIns, ["person", "app", "serial", "time"], (g) => {
    const person = must(g("person"), "person").toLowerCase();
    if (!ids.has(person)) strangers.add(person);
    return { person, app: must(g("app"), "app"), serial: g("serial"), time: time(must(g("time"), "time"), "time") };
  }).filter((x) => ids.has(x.person));
  if (!signIns.length) throw new Error("Sign-ins: none of the accounts is in the people list. Both lists must name people the same way");
  // The export is as old as the newest line in it; a pasted list from last week must not look stale by itself.
  const now = Math.max(...[signIns.reduce((m, s) => Math.max(m, s.time), 0), devices.reduce((m, d) => Math.max(m, d.lastSeen ?? 0), 0)]);
  return { now, people, devices, signIns, marks: {}, strangers: [...strangers] };
}

/** Devices whose owner is nobody in the people list: often a sign that the two lists name people differently. */
export const orphans = (i: Input) => { const ids = new Set(i.people.map((p) => p.id)); return i.devices.filter((d) => d.owner && !ids.has(d.owner)).length; };

/** Fields that a new list needs: a desk line for each region. */
export const deskFor = (i: Input, s: Settings): Settings => ({ ...s, pilot: i.people.some((p) => p.team === s.pilot) ? s.pilot : "", desk: Object.fromEntries([...new Set(i.people.map((p) => p.region))].map((r) => [r, s.desk[r] ?? 0])) });

/** A laptop in the post has to leave days before the switch; other repairs can wait until the day before. */
export const startBy = (x: Judged, day: number | null) => (day !== null && x.fix && x.fix.lead > 1 ? `start by ${dayName(day - x.fix.lead)}` : "");
const line = (x: Judged, day: number | null = null) => `  - ${x.person.name} (${x.person.region}${x.person.onCall ? ", on call" : ""}): ${x.why}. ${x.fix!.text}${startBy(x, day) && `, ${startBy(x, day)}`}.`;
export function planText(p: Plan, list: Judged[], stale: string | null): string {
  const except = list.filter((x) => x.state === "excepted" || x.fix?.exception), away = list.filter((x) => x.state === "away");
  return ["# Switch plan: sign-in from managed laptops only", "",
    ...(stale ? [`STOP. The device list ended on ${stale}. Switch nobody before it is running again.`, ""] : []),
    ...p.waves.flatMap((w) => [`## ${w.day === null ? "Not before the deadline" : dayName(w.day)}: ${w.team}, ${plural(w.people, "account")}`,
      ...(w.first.length ? [w.hours ? `Before the switch, ${h(w.hours)} of work:` : "Before the switch:", ...w.first.map((x) => line(x, w.day))] : ["Nothing to repair first."]),
      ...(w.left.length ? ["Will be locked out and served by the help desk:", ...w.left.map((x) => line(x))] : ["Nobody is expected to be locked out."]),
      `Switch back when more people are locked out than the desk can serve: ${w.line.map((l) => `${l.region} ${l.calls}`).join(", ") || "no staff in this team"}.`, ""]),
    ...(away.length ? ["## Tell their managers", ...away.map((x) => `  - ${x.person.name}: ${x.why}`), ""] : []),
    ...(except.length ? ["## Accounts outside the rule: the auditor will ask for each", ...except.map((x) => `  - ${x.person.name} (${x.person.team}, ${x.person.kind}): ${x.person.kind === "emergency" ? "needs an owner and an alarm on each use" : "needs an owner and an end date"}`), ""] : [])].join("\n");
}
export function contactCsv(p: Plan): string {
  return ["day,team,person,name,region,on_call,reason,work,when,hours", ...p.waves.flatMap((w) => [...w.first.map((x) => [x, startBy(x, w.day) || "before the switch"] as const), ...w.left.map((x) => [x, "help desk on the day"] as const)].map(([x, when]) =>
    [w.day === null ? "after the deadline" : dayName(w.day), w.team, x.person.id, x.person.name, x.person.region, yes(x.person.onCall), x.why, x.fix!.text, when, String(x.fix!.hours)].map(cell).join(",")))].join("\n") + "\n";
}
