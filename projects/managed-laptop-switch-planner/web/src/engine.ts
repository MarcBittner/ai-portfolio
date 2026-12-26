export const DAY = 86_400_000;
export type Kind = "employee" | "contractor" | "service" | "emergency";
export interface Person { id: string; name: string; team: string; region: string; kind: Kind; onCall: boolean }
export interface Device { serial: string; owner: string; company: boolean; managed: boolean; os: string; encrypted: boolean; lastSeen: number | null }
export interface SignIn { person: string; app: string; serial: string; time: number }
export type Mark = "done" | "exception";
export interface Input { now: number; people: Person[]; devices: Device[]; signIns: SignIn[]; marks: Record<string, Mark> }
export interface Settings {
  silentDays: number; minOs: Record<string, number>;
  /** Hours a day the IT team has for repairs before a switch. */
  fixHours: number;
  /** Help desk time for one person who is locked out. */
  ticketHours: number;
  /** Help desk hours per region on a switch day. A region that is missing has none. */
  desk: Record<string, number>;
  /** Last working day for a switch; Monday is 0. */
  deadline: number;
  /** Team that has to go first; empty for none. */
  pilot: string;
}
export interface Fix { text: string; hours: number; /** Working days it takes after the hours are spent. */ lead: number }
export type State = "ok" | "partly" | "out" | "breaks" | "away" | "excepted";
export interface Judged { person: Person; state: State; why: string; hard: boolean; fix?: Fix; apps: string[] }

const LOOK_BACK = 30 * DAY;

/** When the whole list has been silent for a day, the feed has stopped and the laptops are not to blame. */
export function feed(i: Input): { last: number | null; stale: boolean } {
  const last = i.devices.reduce<number | null>((m, d) => (d.managed && d.lastSeen !== null && (m === null || d.lastSeen > m) ? d.lastSeen : m), null);
  return { last, stale: last !== null && last < i.now - DAY };
}

export function osOk(os: string, s: Settings): boolean {
  const m = /^\s*([A-Za-z]+)[^\d]*(\d+)/.exec(os), min = m && Object.entries(s.minOs).find(([k]) => k.toLowerCase() === m[1].toLowerCase());
  return !!m && !!min && Number(m[2]) >= min[1];
}

/** What stops this laptop, with the repair for each fault. */
function faults(d: Device, s: Settings, asOf: number): { why: string; hours: number; lead: number; text: string }[] {
  if (!d.managed) return [{ why: "company laptop is not managed", text: "Enrol the laptop", hours: 0.5, lead: 0 }];
  const out = [];
  const silent = d.lastSeen === null ? Infinity : (asOf - d.lastSeen) / DAY;
  if (silent > s.silentDays) out.push({ why: d.lastSeen === null ? "has never checked in" : `no check-in for ${Math.floor(silent)} days`, text: "Ask for a restart and a check-in", hours: 0.1, lead: 0 });
  const name = /[A-Za-z]+/.exec(d.os)?.[0].toLowerCase();
  if (!Object.keys(s.minOs).some((k) => k.toLowerCase() === name)) return [{ why: name ? `${d.os} is not an allowed system` : "the system is not known", text: "Send a company laptop", hours: 1, lead: 3 }];
  if (!osOk(d.os, s)) out.push({ why: `${d.os} is too old`, text: "Update the system", hours: 0.25, lead: 1 });
  if (!d.encrypted) out.push({ why: "disk is not encrypted", text: "Turn on disk encryption", hours: 0.25, lead: 1 });
  return out;
}

/** `asOf` is the moment check-ins are measured from; by default the end of the feed when the feed has stopped. */
export function judge(i: Input, s: Settings, asOf?: number): Judged[] {
  const f = feed(i), at = asOf ?? (f.stale ? f.last! : i.now);
  const bySerial = new Map(i.devices.map((d) => [d.serial, d])), owned = new Map<string, Device[]>(), used = new Map<string, SignIn[]>();
  for (const d of i.devices) owned.set(d.owner, [...(owned.get(d.owner) ?? []), d]);
  for (const x of i.signIns) if (x.time > i.now - LOOK_BACK) { const l = used.get(x.person); if (l) l.push(x); else used.set(x.person, [x]); }
  return i.people.map((person): Judged => {
    const mine = used.get(person.id) ?? [], apps = [...new Set(mine.map((x) => x.app))].sort();
    const say = (state: State, why: string, hard = false, fix?: Fix): Judged => ({ person, state, why, hard, fix, apps });
    const mark = i.marks[person.id];
    if (mark === "exception") return say("excepted", "signs in under an exception");
    if (mark === "done") return say("ok", "repaired, marked by you");
    if (person.kind === "emergency") return say("breaks", "emergency account: it must work when all else fails", true, { text: "Leave it out of the rule and alarm on each use", hours: 0, lead: 0 });
    if (person.kind === "service") return mine.length ? say("breaks", `a job signs in with a password: ${apps.join(", ")}`, true, { text: "Move the job to an API token", hours: 2, lead: 0 }) : say("ok", "no sign-in in 30 days");
    const good = (d?: Device) => !!d && d.company && d.owner === person.id && !faults(d, s, at).length;
    const own = (owned.get(person.id) ?? []).filter((d) => d.company);
    const bad = mine.filter((x) => !good(bySerial.get(x.serial)));
    if (own.some(good)) return bad.length ? say("partly", `one laptop works, another device stops: ${[...new Set(bad.map((x) => x.app))].join(", ")}`) : say("ok", "managed laptop in good state");
    // The laptop that needs the least work is the one to repair.
    const best = own.map((d) => ({ d, list: faults(d, s, at) })).map((x) => ({ ...x, hours: x.list.reduce((n, y) => n + y.hours, 0) })).sort((a, b) => a.hours - b.hours)[0];
    const fix: Fix = best ? { text: best.list.map((x) => x.text).join("; "), hours: best.hours, lead: Math.max(...best.list.map((x) => x.lead)) }
      : person.kind === "contractor" ? { text: "Exception with an end date, signed by the owner of the contract", hours: 0.25, lead: 0 } : { text: "Send a company laptop", hours: 1, lead: 3 };
    const why = best ? best.list.map((x) => x.why).join(", ") : mine.length ? "signs in from a private or unknown machine only" : "has no company laptop";
    return mine.length ? say("out", why, person.onCall, fix) : say("away", `no sign-in in 30 days, ${why}`, false, fix);
  });
}

export interface RegionLoad { region: string; out: number; needs: number; has: number }
export function allAtOnce(list: Judged[], s: Settings): { out: number; hard: number; partly: number; regions: RegionLoad[] } {
  const out = list.filter((x) => x.state === "out");
  const regions = [...new Set(list.filter((x) => x.person.kind === "employee" || x.person.kind === "contractor").map((x) => x.person.region))].sort();
  return { out: out.length, hard: list.filter((x) => x.hard).length, partly: list.filter((x) => x.state === "partly").length,
    regions: regions.map((region) => { const n = out.filter((x) => x.person.region === region).length; return { region, out: n, needs: n * s.ticketHours, has: s.desk[region] ?? 0 }; }) };
}

export interface Wave {
  team: string; people: number; /** Working day, Monday is 0; null: not before the deadline. */ day: number | null;
  first: Judged[]; left: Judged[]; out: number; hours: number;
  /** Locked-out people a region's desk can serve that day; one more and the switch goes back. */
  line: { region: string; calls: number }[];
}
export interface Plan { waves: Wave[]; late: string[]; covered: number; total: number; done: number | null }

const sum = (l: Judged[]) => l.reduce((n, x) => n + x.fix!.hours, 0);
const carries = (region: string, s: Settings) => Math.floor((s.desk[region] ?? 0) / s.ticketHours + 1e-9);

/** The least a team needs before its day: all hard stops, and the cheapest repairs until each desk can carry the rest. */
function needs(list: Judged[], s: Settings): { first: Judged[]; left: Judged[] } {
  const first = list.filter((x) => x.hard), rest = list.filter((x) => x.state === "out" && !x.hard);
  const left: Judged[] = [];
  for (const region of new Set(rest.map((x) => x.person.region))) {
    const here = rest.filter((x) => x.person.region === region).sort((a, b) => a.fix!.hours - b.fix!.hours || a.fix!.lead - b.fix!.lead || a.person.id.localeCompare(b.person.id));
    const cut = Math.max(0, here.length - carries(region, s));
    first.push(...here.slice(0, cut)); left.push(...here.slice(cut));
  }
  left.sort((a, b) => a.fix!.hours - b.fix!.hours);
  return { first, left };
}

function* orders<T>(l: T[]): Generator<T[]> {
  if (l.length < 2) { yield l; return; }
  for (let i = 0; i < l.length; i++) for (const rest of orders([...l.slice(0, i), ...l.slice(i + 1)])) yield [l[i], ...rest];
}

export const MAX_TEAMS = 8;
const FULL_SEARCH = 7;
/** One team a day. Tries each order of up to seven teams after the pilot: most people in time, then done soonest, then fewest locked out, then no idle days, then small teams first. */
export function makePlan(list: Judged[], s: Settings): Plan {
  const teams = [...new Set(list.map((x) => x.person.team))].sort().map((team) => {
    const all = list.filter((x) => x.person.team === team), n = needs(all, s);
    return { team, all, ...n, hours: sum(n.first), lead: Math.max(0, ...n.first.map((x) => x.fix!.lead)) };
  });
  type Slot = { t: (typeof teams)[number]; day: number };
  const lay = (order: typeof teams): Slot[] => {
    const out: Slot[] = []; let used = 0, last = -1;
    for (const t of order) {
      const day = Math.max(last + 1, t.lead, used + t.hours > 0 ? (s.fixHours > 0 ? Math.ceil((used + t.hours) / s.fixHours - 1e-9) : Infinity) : 0);
      if (day > s.deadline) continue;
      out.push({ t, day }); used += t.hours; last = day;
    }
    return out;
  };
  // Spare hours before a day go to people who would otherwise be locked out, as long as no later day moves.
  const fill = (x: Slot[]): number[] => {
    const hours = x.map((y) => y.t.hours);
    return x.map((y, n) => {
      let used = 0, room = Infinity, count = 0;
      hours.forEach((v, k) => { used += v; if (k >= n) room = Math.min(room, s.fixHours * x[k].day - used); });
      for (const p of y.t.left) { if (p.fix!.lead > y.day) continue; if (p.fix!.hours > room + 1e-9) break; room -= p.fix!.hours; hours[n] += p.fix!.hours; count++; }
      return count;
    });
  };
  const score = (x: Slot[]) => { const f = fill(x); return [x.reduce((n, y) => n + y.t.all.length, 0), -(x[x.length - 1]?.day ?? 0), -x.reduce((n, y, k) => n + y.t.left.length - f[k], 0), -x.reduce((n, y) => n + y.day, 0), x.reduce((n, y, k) => n + k * y.t.all.length, 0)]; };
  const better = (a: number[], b: number[]) => { for (let i = 0; i < a.length; i++) if (a[i] !== b[i]) return a[i] > b[i]; return false; };
  const pilot = teams.filter((t) => t.team === s.pilot), others = teams.filter((t) => t.team !== s.pilot).sort((a, b) => a.lead - b.lead || a.hours - b.hours);
  let best = lay([...pilot, ...others]), mark = score(best);
  if (others.length <= FULL_SEARCH) for (const o of orders(others)) { const x = lay([...pilot, ...o]), m = score(x); if (better(m, mark)) { best = x; mark = m; } }
  const filled = fill(best);
  const slots = best.map((b, n) => {
    const more = b.t.left.filter((x) => x.fix!.lead <= b.day).slice(0, filled[n]);
    return { ...b, first: [...b.t.first, ...more], left: b.t.left.filter((x) => !more.includes(x)) };
  });
  const wave = (t: (typeof teams)[number], day: number | null, first: Judged[], left: Judged[]): Wave => ({
    team: t.team, people: t.all.length, day, first, left, out: t.all.filter((x) => x.state === "out").length, hours: sum(first),
    line: [...new Set(t.all.filter((x) => x.person.kind === "employee" || x.person.kind === "contractor").map((x) => x.person.region))].sort().map((region) => ({ region, calls: carries(region, s) })),
  });
  const late = teams.filter((t) => !best.some((b) => b.t === t));
  return { waves: [...slots.map((x) => wave(x.t, x.day, x.first, x.left)), ...late.map((t) => wave(t, null, t.first, t.left))], late: late.map((t) => t.team),
    covered: best.reduce((n, b) => n + b.t.all.length, 0), total: list.length, done: late.length || !best.length ? null : best[best.length - 1].day };
}
