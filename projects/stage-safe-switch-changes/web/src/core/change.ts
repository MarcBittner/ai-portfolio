import { formatVlans, isSvi, runLine, type Context, type LineKind } from "./ios";
import { health, RANK, reach } from "./net";
import type { Change, Health, Reason, Shoot, Site, Switch, Switches } from "./types";

export interface Step {
  n: number;
  text: string;
  sw: string;
  /** lost: typed, but the session was already cut. */
  kind: LineKind | "comment" | "lost";
  read: string;
  note: string;
  broke: string[];
  healed: string[];
  /** Typed outside any port or VLAN block, so it speaks for the whole switch. */
  global: boolean;
}

export interface Lockout {
  n: number;
  sw: string;
  all: string[];
  reason: Reason;
}

export interface Replay {
  steps: Step[];
  switches: Switches;
  before: Health[];
  after: Health[];
  lockout: Lockout | null;
  touched: string[];
}

type Scope = { sw: string; port?: string; vlan?: number; multicast?: boolean };

function scopes(a: Switch, b: Switch): Scope[] {
  const found: Scope[] = [];
  const sw = a.name;
  const keys = (x: object, y: object) => [...new Set([...Object.keys(x), ...Object.keys(y)])];
  for (const id of keys(a.vlans, b.vlans)) if ((a.vlans[id] === undefined) !== (b.vlans[id] === undefined)) found.push({ sw, vlan: Number(id) });
  for (const port of keys(a.ports, b.ports)) {
    const plain = (s: Switch) => s.ports[port] && JSON.stringify({ ...s.ports[port], desc: "" });
    if (plain(a) !== plain(b)) found.push(isSvi(port) ? { sw, vlan: Number(port.slice(4)) } : { sw, port });
  }
  for (const list of ["snoopingOff", "querierVlans"] as const) {
    for (const id of new Set([...a[list], ...b[list]])) if (a[list].includes(id) !== b[list].includes(id)) found.push({ sw, vlan: id, multicast: true });
  }
  if (a.snooping !== b.snooping || a.querier !== b.querier || a.querierAddress !== b.querierAddress) found.push({ sw, multicast: true });
  if (a.routing !== b.routing || a.gateway !== b.gateway || a.mlsQos !== b.mlsQos) found.push({ sw });
  return found;
}

function uses(site: Site, h: Health, s: Scope): boolean {
  if (s.multicast) {
    const kind = site.services.find((x) => x.name === h.service)!.kind;
    return kind !== "office" && h.hops.some((hop) => s.vlan === undefined || hop.vlan === s.vlan);
  }
  return h.hops.some((hop) => hop.sw === s.sw && (s.port === undefined || hop.in === s.port || hop.out === s.port) && (s.vlan === undefined || hop.vlan === s.vlan));
}

const worseThan = (a: Health, b: Health) => RANK[a.level] > RANK[b.level];

export function replay(start: Site, text: string): Replay {
  const site: Site = { ...start, switches: structuredClone(start.switches) };
  const names = Object.keys(site.switches);
  const before = health(site);
  const steps: Step[] = [];
  const touched = new Set<string>();
  const couldReach = names.filter((n) => !reach(site, n));
  let now = before;
  let sw = names.length === 1 ? names[0] : "";
  let ctx: Context = { mode: "global" };
  let cut: { n: number; all: string[]; reason: Reason } | null = null;
  let lostOn = "";
  let last = 0;

  text.split(/\r?\n/).forEach((raw, i) => {
    let line = raw.trim();
    if (!line) return;
    const n = i + 1;
    const step: Step = { n, text: raw.trimEnd(), sw, kind: "comment", read: line, note: "", broke: [], healed: [], global: false };
    steps.push(step);
    const header = /^!\s*switch\s*:\s*(\S+)\s*$/i.exec(line);
    const prompt = /^([\w.-]+)(?:\([\w-]+\))?[#>]\s*(.*)$/.exec(line);
    const named = header?.[1] ?? (prompt && Object.hasOwn(site.switches, prompt[1]) ? prompt[1] : undefined);
    if (named !== undefined) {
      if (header || named !== sw) ctx = { mode: "global" };
      sw = Object.hasOwn(site.switches, named) ? named : "";
      step.sw = sw;
      if (!sw) {
        step.kind = "refused";
        step.note = `There is no config for ${named}.`;
        return;
      }
      if (header || !prompt![2]) return;
      line = prompt![2];
    }
    if (line.startsWith("!")) return;
    if (!sw) {
      step.kind = "refused";
      step.note = "Say which switch this is for, with a line such as ! switch: " + names[0];
      return;
    }
    const gone = reach(site, sw);
    if (gone) {
      step.kind = "lost";
      step.note = "Your session is already cut.";
      lostOn ||= sw;
      cut ??= { n: last || n, all: [sw], reason: gone };
      return;
    }
    const was = structuredClone(site.switches[sw]);
    const result = runLine(site.switches[sw], ctx, line);
    step.global = result.ctx.mode === "global";
    ctx = result.ctx;
    Object.assign(step, { kind: result.kind, read: result.read, note: result.note });
    if (result.kind !== "ok") return;
    last = n;
    const next = health(site);
    for (const scope of scopes(was, site.switches[sw])) {
      for (const h of [...before, ...next]) if (uses(site, h, scope)) touched.add(h.service);
    }
    step.broke = next.filter((h, k) => worseThan(h, now[k])).map((h) => h.service);
    step.healed = next.filter((h, k) => worseThan(now[k], h)).map((h) => h.service);
    now = next;
    if (!cut) {
      const all = couldReach.filter((name) => reach(site, name));
      if (all.length) cut = { n, all, reason: reach(site, all[0])! };
    }
  });

  // A cut that nobody noticed, because it healed before the next line for that switch, is no lockout.
  const found = cut as { n: number; all: string[]; reason: Reason } | null;
  const stillCut = couldReach.filter((name) => reach(site, name));
  const lockout = found && (lostOn || stillCut.length) ? { ...found, all: stillCut.length ? stillCut : found.all, sw: lostOn || stillCut[0] } : null;
  return { steps, switches: site.switches, before, after: now, lockout, touched: site.services.map((s) => s.name).filter((s) => touched.has(s)) };
}

export const PASTE_MINUTES = 5;
export const UNDO_MINUTES = 5;
/** Room for a switch to boot when the timed restart is the way back. */
export const RESTART_MINUTES = 10;
export const WATCH_MULTICAST = 5;
export const WATCH_OFFICE = 2;

export interface Window {
  start: number | null;
  short: { start: number; end: number }[];
  blocking: Shoot[];
}

/** First moment with room to paste, watch and undo, clear of every shoot that uses a service at risk. */
export function nextWindow(shoots: Shoot[], atRisk: string[], now: number, need: number): Window {
  const mine = shoots.filter((s) => s.uses.some((u) => atRisk.includes(u))).sort((a, b) => a.start - b.start || a.end - b.end);
  const blocking: Shoot[] = [];
  const short: Window["short"] = [];
  let at = now;
  for (const s of mine) {
    if (s.end <= at || s.start >= at + need) continue;
    if (s.start > at) short.push({ start: at, end: s.start });
    blocking.push(s);
    at = s.end;
  }
  return { start: blocking.length && at + need > 1440 ? null : at, short, blocking };
}

export type Verdict = "stop" | "unknown" | "hold" | "go" | "empty";

export interface Check extends Replay {
  verdict: Verdict;
  worse: Health[];
  accepted: Health[];
  goalMet: boolean;
  goalWhy: Reason | null;
  refused: Step[];
  unjudged: Step[];
  /** Why this tool cannot give a green light although it read every line. */
  blind: string[];
  /** Switches that get a timed restart as a safety net, because the change touches the way to reach them. */
  guard: string[];
  /** Services the change itself leaves alone, but which run through a switch that may restart. */
  restarts: string[];
  need: { paste: number; watch: number; undo: number; total: number };
  window: Window;
}

const same = (a: unknown, b: unknown) => JSON.stringify(a) === JSON.stringify(b);

function touchesTheWayIn(site: Site, a: Switch, b: Switch): boolean {
  const cabled = site.links.flatMap((l) => [l.a, l.b]).filter((e) => e.sw === a.name).map((e) => e.port);
  const ports = [...new Set([...Object.keys(a.ports), ...Object.keys(b.ports)])].filter((p) => !same(a.ports[p], b.ports[p]));
  return ports.some((p) => isSvi(p) || cabled.includes(p)) || a.routing !== b.routing || a.gateway !== b.gateway
    || Object.keys(a.vlans).some((id) => b.vlans[id] === undefined);
}

function blindSpots(site: Site, after: Switches): string[] {
  if (!site.services.length) return ["No services are listed in the building files, so there is nothing to check the change against."];
  return Object.entries(site.opaque).flatMap(([name, ports]) => Object.entries(ports)
    .filter(([port]) => !same(site.switches[name].ports[port], after[name].ports[port]))
    .map(([port, line]) => `${port} on ${name} has a line this tool does not read: ${line}.`));
}

export function check(site: Site, change: Change, now: number, accept: string[] = []): Check {
  const result = replay(site, change.text);
  const lost = result.after.filter((h, i) => worseThan(h, result.before[i]));
  const worse = lost.filter((h) => !accept.includes(h.service));
  const refused = result.steps.filter((s) => s.kind === "refused");
  const unjudged = result.steps.filter((s) => s.kind === "unjudged");
  const goal = result.after.find((h) => h.service === change.goal);
  const goalMet = !goal || goal.level === "ok";
  const multicast = site.services.some((s) => s.kind !== "office" && result.touched.includes(s.name));
  const watch = multicast ? WATCH_MULTICAST : WATCH_OFFICE;
  const guard = site.admin ? Object.keys(site.switches).filter((n) => touchesTheWayIn(site, site.switches[n], result.switches[n])) : [];
  const restarts = site.services.map((s) => s.name).filter((s) => !result.touched.includes(s)
    && [...result.before, ...result.after].some((h) => h.service === s && h.hops.some((hop) => guard.includes(hop.sw))));
  const back = guard.length ? RESTART_MINUTES : UNDO_MINUTES;
  const need = { paste: PASTE_MINUTES, watch, undo: back, total: PASTE_MINUTES + watch + back };
  const window = nextWindow(site.shoots, [...result.touched, ...restarts], now, need.total);
  const blind = blindSpots(site, result.switches);
  const idle = !result.steps.some((s) => s.kind === "ok") && !unjudged.length;
  const verdict: Verdict =
    worse.length || result.lockout || refused.length ? "stop"
      : idle ? "empty"
        : !goalMet ? "stop"
          : unjudged.length || blind.length ? "unknown"
            : window.start !== now ? "hold" : "go";
  return { ...result, verdict, worse, accepted: lost.filter((h) => accept.includes(h.service)), goalMet, goalWhy: goalMet ? null : goal!.reasons[0], refused, unjudged, blind, guard, restarts, need, window };
}

export interface Repair {
  text: string;
  notes: string[];
  /** Nothing of the change survives. */
  empty: boolean;
}

const indentOf = (line: string) => /^\s*/.exec(line)![0];

function missing(r: Reason): string[] | null {
  if (!r.sw) return null;
  if (r.code === "vlan-missing") return [`vlan ${r.vlan}`];
  const fix = r.code === "not-allowed" ? `switchport trunk allowed vlan add ${r.vlan}`
    : r.code === "wrong-vlan" ? `switchport access vlan ${r.vlan}`
      : r.code === "port-shut" ? "no shutdown"
        : r.code === "no-power" ? "power inline auto" : null;
  return fix && r.port ? [`interface ${r.port}`, ` ${fix}`] : null;
}

/** Rewrites, leaves out or adds one line at a time and replays the whole change after each. Returns null
 *  unless the result breaks nothing, keeps the session alive and does the job. */
export function repair(site: Site, change: Change, accept: string[] = []): Repair | null {
  const lines = change.text.replace(/\s+$/, "").split(/\r?\n/);
  const notes: string[] = [];
  for (let round = 0; round < 40; round++) {
    const text = lines.join("\n") + "\n";
    const now = check(site, { ...change, text }, 0, accept);
    if (now.refused.length) return null;
    if (now.worse.length || now.lockout) {
      const culprit = now.lockout
        ? now.steps.find((s) => s.n === now.lockout!.n)
        : now.steps.filter((s) => s.broke.includes(now.worse[0].service)).pop();
      if (!culprit || culprit.kind !== "ok") return null;
      const line = lines[culprit.n - 1];
      const list = /^switchport trunk allowed vlan (\d[\d,\s-]*)$/.exec(culprit.read);
      if (list) {
        lines[culprit.n - 1] = `${indentOf(line)}switchport trunk allowed vlan add ${list[1]}`;
        notes.push(`Line ${culprit.n} on ${culprit.sw} replaced the whole VLAN list. It now adds VLAN ${list[1]} to it.`);
        continue;
      }
      const twins = culprit.global ? now.steps.filter((s) => s.global && s.read === culprit.read) : [culprit];
      for (const s of twins) lines[s.n - 1] = `${indentOf(lines[s.n - 1])}! left out: ${lines[s.n - 1].trim()}`;
      notes.push(`Left out ${culprit.read}${twins.length > 1 ? ` on ${twins.map((s) => s.sw).join(", ")}` : ` on ${culprit.sw}`}.`);
      continue;
    }
    if (!now.goalMet) {
      const more = missing(now.goalWhy!);
      if (!more) return null;
      if (now.steps[now.steps.length - 1]?.sw !== now.goalWhy!.sw) lines.push(`! switch: ${now.goalWhy!.sw}`);
      lines.push(...more);
      notes.push(`Added on ${now.goalWhy!.sw}: ${more.map((m) => m.trim()).join(", ")}. ${now.goalWhy!.text}.`);
      continue;
    }
    return notes.length ? { text, notes, empty: now.verdict === "empty" } : null;
  }
  return null;
}

function back(from: Switch, to: Switch): string[] {
  const out: string[] = [];
  for (const [id, name] of Object.entries(to.vlans)) {
    if (from.vlans[id] === undefined) out.push(`vlan ${id}`, ...(name ? [` name ${name}`] : []));
    else if (from.vlans[id] !== name) out.push(`vlan ${id}`, name ? ` name ${name}` : " no name");
  }
  const flag = (key: "routing" | "snooping" | "querier" | "mlsQos" | "http", line: string) => {
    if (from[key] !== to[key]) out.push(to[key] ? line : `no ${line}`);
  };
  flag("routing", "ip routing");
  flag("mlsQos", "mls qos");
  flag("http", "ip http server");
  flag("snooping", "ip igmp snooping");
  flag("querier", "ip igmp snooping querier");
  if (from.gateway !== to.gateway) out.push(to.gateway ? `ip default-gateway ${to.gateway}` : "no ip default-gateway");
  if (from.querierAddress !== to.querierAddress)
    out.push(to.querierAddress ? `ip igmp snooping querier address ${to.querierAddress}` : "no ip igmp snooping querier address");
  const list = (a: number[], b: number[], added: (id: number) => string, gone: (id: number) => string) => {
    for (const id of b) if (!a.includes(id)) out.push(added(id));
    for (const id of a) if (!b.includes(id)) out.push(gone(id));
  };
  list(from.snoopingOff, to.snoopingOff, (id) => `no ip igmp snooping vlan ${id}`, (id) => `ip igmp snooping vlan ${id}`);
  list(from.querierVlans, to.querierVlans, (id) => `ip igmp snooping vlan ${id} querier`, (id) => `no ip igmp snooping vlan ${id} querier`);
  for (const port of Object.keys({ ...to.ports, ...from.ports })) {
    const a = from.ports[port];
    const b = to.ports[port];
    if (!b) {
      out.push(`no interface ${port}`);
      continue;
    }
    if (JSON.stringify(a) === JSON.stringify(b)) continue;
    out.push(`interface ${port}`);
    const put = (changed: boolean, line: string) => changed && out.push(` ${line}`);
    const p = a ?? { ...b, shutdown: false, desc: "", ip: "", pim: false };
    put(p.desc !== b.desc, b.desc ? `description ${b.desc}` : "no description");
    put(p.mode !== b.mode, b.mode === "auto" ? "no switchport mode" : `switchport mode ${b.mode}`);
    put(p.nonegotiate !== b.nonegotiate, `${b.nonegotiate ? "" : "no "}switchport nonegotiate`);
    put(p.access !== b.access, `switchport access vlan ${b.access}`);
    put(p.native !== b.native, `switchport trunk native vlan ${b.native}`);
    if (formatVlans(p.allowed) !== formatVlans(b.allowed)) {
      const [x, y] = [p.allowed, b.allowed];
      const added = x !== "all" && y !== "all" ? x.filter((id) => !y.includes(id)) : [];
      const onlyAdded = x !== "all" && y !== "all" && y.every((id) => x.includes(id));
      put(true, onlyAdded ? `switchport trunk allowed vlan remove ${formatVlans(added)}` : `switchport trunk allowed vlan ${formatVlans(y)}`);
    }
    put(p.trustDscp !== b.trustDscp, `${b.trustDscp ? "" : "no "}mls qos trust dscp`);
    put(p.eee !== b.eee, `${b.eee ? "" : "no "}power efficient-ethernet auto`);
    put(p.poeOff !== b.poeOff, `power inline ${b.poeOff ? "never" : "auto"}`);
    put(p.speed !== b.speed, b.speed ? `speed ${b.speed}` : "speed auto");
    put(p.stormMulticast !== b.stormMulticast, b.stormMulticast ? `storm-control multicast level ${b.stormMulticast}` : "no storm-control multicast level");
    put(p.ip !== b.ip, b.ip ? `ip address ${b.ip}` : "no ip address");
    put(p.pim !== b.pim, `${b.pim ? "" : "no "}ip pim sparse-mode`);
    put(p.shutdown !== b.shutdown, b.shutdown ? "shutdown" : "no shutdown");
  }
  const extra = Object.keys(from.vlans).filter((id) => to.vlans[id] === undefined).map(Number);
  if (extra.length) out.push(`no vlan ${formatVlans(extra)}`);
  return out;
}

const canonical = (switches: Switches) =>
  JSON.stringify(Object.values(switches).map((sw) => ({
    ...sw,
    vlans: Object.entries(sw.vlans),
    ports: Object.entries(sw.ports).sort(([a], [b]) => (a < b ? -1 : 1)),
  })));

export interface Undo {
  text: string;
  /** Replaying the undo gives exactly the starting switches. */
  exact: boolean;
  /** The undo can be sent over the network from the admin desk. */
  reachable: boolean;
}

export function undo(site: Site, after: Switches): Undo {
  const blocks = Object.keys(after)
    .map((name) => ({ name, lines: back(after[name], site.switches[name]) }))
    .filter((b) => b.lines.length)
    .map((b) => `! switch: ${b.name}\n${b.lines.join("\n")}\n`);
  const changed = { ...site, switches: after };
  const tries = [[...blocks].reverse(), blocks].map((order) => {
    const text = order.join("");
    const reachable = !replay(changed, text).lockout;
    const exact = canonical(replay({ ...changed, admin: "" }, text).switches) === canonical(site.switches);
    return { text, exact, reachable };
  });
  return tries.find((t) => t.exact && t.reachable) ?? tries[0];
}
