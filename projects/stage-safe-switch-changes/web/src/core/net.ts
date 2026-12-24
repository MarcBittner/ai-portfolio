import { capacity } from "./ios";
import type { Device, Health, Hop, Level, Link, Reason, ReasonCode, Service, Site, Switch } from "./types";

/** Default membership timeout: two missed 125 s queries plus 10 s to answer. */
export const MEMBERSHIP_SECONDS = 260;

export const RANK: Record<Level, number> = { ok: 0, unreliable: 1, down: 2 };

const reason = (code: ReasonCode, text: string, where: Partial<Reason> = {}): Reason => ({ code, text, level: "down", delay: 0, ...where });

interface Leg {
  near: { sw: string; port: string };
  far: { sw: string; port: string };
}
const legs = (link: Link): Leg[] => [{ near: link.a, far: link.b }, { near: link.b, far: link.a }];

const peer = (site: Site, sw: string, port: string) =>
  site.links.flatMap(legs).find((l) => l.near.sw === sw && l.near.port === port)?.far;

function trunking(site: Site, sw: string, port: string): boolean {
  const p = site.switches[sw].ports[port];
  if (p.mode !== "auto") return p.mode === "trunk";
  const far = peer(site, sw, port);
  const q = far && site.switches[far.sw].ports[far.port];
  return q?.mode === "trunk" && !q.nonegotiate && !p.nonegotiate;
}

/** How a frame of this VLAN leaves the port: with a tag, without one, or not at all. */
function tag(site: Site, sw: string, port: string, vlan: number): "tagged" | "untagged" | null {
  const p = site.switches[sw].ports[port];
  if (!trunking(site, sw, port)) return p.access === vlan ? "untagged" : null;
  if (p.allowed !== "all" && !p.allowed.includes(vlan)) return null;
  return p.native === vlan ? "untagged" : "tagged";
}

const hasVlan = (sw: Switch, vlan: number) => Object.hasOwn(sw.vlans, String(vlan));

function blocked(site: Site, leg: Leg, vlan: number): Reason | null {
  for (const { sw, port } of [leg.near, leg.far]) {
    if (site.switches[sw].ports[port].shutdown) return reason("port-shut", `${port} on ${sw} is shut down`, { sw, port, vlan });
  }
  for (const { sw } of [leg.near, leg.far]) {
    if (!hasVlan(site.switches[sw], vlan)) return reason("vlan-missing", `VLAN ${vlan} does not exist on ${sw}`, { sw, vlan });
  }
  const tags = [leg.near, leg.far].map((e) => ({ ...e, tag: tag(site, e.sw, e.port, vlan) }));
  for (const { sw, port, tag: t } of tags) {
    if (t) continue;
    return trunking(site, sw, port)
      ? reason("not-allowed", `${port} on ${sw} does not carry VLAN ${vlan}`, { sw, port, vlan })
      : reason("wrong-vlan", `${port} on ${sw} is not a trunk and sits in VLAN ${site.switches[sw].ports[port].access}`, { sw, port, vlan });
  }
  if (tags[0].tag !== tags[1].tag)
    return reason("native-mismatch", `${leg.near.sw} and ${leg.far.sw} disagree on the native VLAN of their link, so VLAN ${vlan} is lost`, { sw: leg.near.sw, port: leg.near.port, vlan });
  return null;
}

function walk(site: Site, from: string, to: string, open: (leg: Leg) => boolean): Leg[] | null {
  const came = new Map<string, Leg | null>([[from, null]]);
  const queue = [from];
  while (queue.length && !came.has(to)) {
    const at = queue.shift()!;
    for (const leg of site.links.flatMap(legs)) {
      if (leg.near.sw !== at || came.has(leg.far.sw) || !open(leg)) continue;
      came.set(leg.far.sw, leg);
      queue.push(leg.far.sw);
    }
  }
  if (!came.has(to)) return null;
  const path: Leg[] = [];
  for (let leg = came.get(to); leg; leg = came.get(leg.near.sw)) path.unshift(leg);
  return path;
}

function bridge(site: Site, vlan: number, from: string, to: string): Leg[] | Reason {
  for (const sw of [from, to]) {
    if (!hasVlan(site.switches[sw], vlan)) return reason("vlan-missing", `VLAN ${vlan} does not exist on ${sw}`, { sw, vlan });
  }
  const path = walk(site, from, to, (leg) => !blocked(site, leg, vlan));
  if (path) return path;
  const cable = walk(site, from, to, () => true);
  const broken = cable?.map((leg) => blocked(site, leg, vlan)).find(Boolean);
  return broken ?? reason("no-cable", `No cable leads from ${from} to ${to}`);
}

const isReason = (x: Leg[] | Reason): x is Reason => !Array.isArray(x);

function plugged(site: Site, d: Device): Reason | null {
  const sw = site.switches[d.sw];
  const p = sw.ports[d.port];
  const where = { sw: d.sw, port: d.port, vlan: d.vlan };
  if (!p) return reason("port-missing", `${d.sw} has no port ${d.port}`, where);
  if (p.shutdown) return reason("port-shut", `${d.port} on ${d.sw} is shut down`, where);
  if (d.poe && p.poeOff) return reason("no-power", `${d.port} on ${d.sw} no longer powers ${d.name}`, where);
  if (!tag(site, d.sw, d.port, d.vlan)) {
    return trunking(site, d.sw, d.port)
      ? reason("not-allowed", `${d.port} on ${d.sw} does not carry VLAN ${d.vlan}`, where)
      : reason("wrong-vlan", `${d.port} on ${d.sw} is in VLAN ${p.access}, ${d.name} needs ${d.vlan}`, where);
  }
  if (!hasVlan(sw, d.vlan)) return reason("vlan-missing", `VLAN ${d.vlan} does not exist on ${d.sw}`, where);
  return null;
}

const sviUp = (sw: Switch, vlan: number) => {
  const svi = sw.ports[`Vlan${vlan}`];
  return Boolean(svi && !svi.shutdown && svi.ip && hasVlan(sw, vlan));
};

function hopsOf(path: Leg[], vlan: number, start: { sw: string; port: string }, endPort: string): Hop[] {
  const hops: Hop[] = [];
  let at = start;
  for (const leg of path) {
    hops.push({ sw: at.sw, vlan, in: at.port, out: leg.near.port });
    at = leg.far;
  }
  hops.push({ sw: at.sw, vlan, in: at.port, out: endPort });
  return hops;
}

function route(site: Site, from: Device, to: Device): Hop[] | Reason {
  if (from.vlan === to.vlan) {
    const path = bridge(site, from.vlan, from.sw, to.sw);
    return isReason(path) ? path : hopsOf(path, from.vlan, from, to.port);
  }
  let why: Reason | null = null;
  for (const gw of Object.values(site.switches)) {
    if (!gw.routing || !sviUp(gw, from.vlan) || !sviUp(gw, to.vlan)) continue;
    const up = bridge(site, from.vlan, from.sw, gw.name);
    const down = bridge(site, to.vlan, gw.name, to.sw);
    if (isReason(up)) why ??= up;
    else if (isReason(down)) why ??= down;
    else
      return [
        ...hopsOf(up, from.vlan, from, `Vlan${to.vlan}`),
        ...hopsOf(down, to.vlan, { sw: gw.name, port: `Vlan${from.vlan}` }, to.port),
      ];
  }
  if (why) return why;
  const missing = [from.vlan, to.vlan].find((v) => !Object.values(site.switches).some((sw) => sw.routing && sviUp(sw, v)));
  return reason("no-gateway", missing
    ? `No switch is the gateway of VLAN ${missing}`
    : `No switch routes between VLAN ${from.vlan} and VLAN ${to.vlan}`, { vlan: missing });
}

const snoops = (sw: Switch, vlan: number) => sw.snooping && !sw.snoopingOff.includes(vlan);

function queriers(site: Site, vlan: number): string[] {
  return Object.values(site.switches).filter((sw) => {
    if (!hasVlan(sw, vlan)) return false;
    if (sviUp(sw, vlan) && sw.ports[`Vlan${vlan}`].pim) return true;
    const speaks = sw.querierAddress || Object.values(sw.ports).some((p) => p.ip && !p.shutdown);
    return snoops(sw, vlan) && Boolean(speaks) && (sw.querier || sw.querierVlans.includes(vlan));
  }).map((sw) => sw.name);
}

type Load = Map<string, number>;
const key = (sw: string, port: string, way: "in" | "out") => `${sw}|${port}|${way}`;

/** Where one multicast stream really goes: a snooping switch sends it to receivers and to the querier,
 *  a switch without snooping sends it out of every port of the VLAN. */
function spread(site: Site, source: Device, receivers: Device[], mbps: number, load: Load) {
  const vlan = source.vlan;
  const asked = queriers(site, vlan);
  const seen = new Set<string>();
  const visit = (sw: string, inPort: string) => {
    if (seen.has(sw)) return;
    seen.add(sw);
    const out = new Set<string>();
    if (snoops(site.switches[sw], vlan)) {
      for (const r of receivers) if (r.sw === sw) out.add(r.port);
      for (const target of [...receivers.map((r) => r.sw), ...asked]) {
        const path = target === sw ? [] : bridge(site, vlan, sw, target);
        if (!isReason(path) && path[0]) out.add(path[0].near.port);
      }
    } else {
      for (const d of site.devices) if (d.sw === sw) out.add(d.port);
      for (const leg of site.links.flatMap(legs)) if (leg.near.sw === sw) out.add(leg.near.port);
    }
    out.delete(inPort);
    for (const port of out) {
      if (site.switches[sw].ports[port].shutdown || !tag(site, sw, port, vlan)) continue;
      load.set(key(sw, port, "out"), (load.get(key(sw, port, "out")) ?? 0) + mbps);
      const leg = site.links.flatMap(legs).find((l) => l.near.sw === sw && l.near.port === port);
      if (leg && !blocked(site, leg, vlan)) visit(leg.far.sw, leg.far.port);
    }
  };
  load.set(key(source.sw, source.port, "in"), (load.get(key(source.sw, source.port, "in")) ?? 0) + mbps);
  visit(source.sw, source.port);
}

function limit(site: Site, sw: string, port: string): number {
  const own = capacity(port, site.switches[sw].ports[port].speed);
  const far = peer(site, sw, port);
  return far ? Math.min(own, capacity(far.port, site.switches[far.sw].ports[far.port].speed)) : own;
}

function stormLimit(level: string, port: string, speed: number): number {
  const rate = /^bps ([\d.]+)([kmg]?)$/.exec(level);
  if (!rate) return (Number(level) / 100) * capacity(port, speed);
  return Number(rate[1]) * { "": 1e-6, k: 1e-3, m: 1, g: 1e3 }[rate[2] as "" | "k" | "m" | "g"];
}

const number = (n: number) => n.toLocaleString("en-US", { maximumFractionDigits: 1 });

export function health(site: Site): Health[] {
  const device = new Map(site.devices.map((d) => [d.name, d]));
  const load: Load = new Map();
  const drafts = site.services.map((service) => {
    const from = device.get(service.from)!;
    const receivers = service.to.map((t) => device.get(t)!);
    const reasons: Reason[] = [];
    const hops: Hop[] = [];
    const sick = plugged(site, from);
    if (sick) reasons.push(sick);
    for (const to of sick ? [] : receivers) {
      const path = plugged(site, to) ?? route(site, from, to);
      if (!Array.isArray(path)) reasons.push(path);
      else for (const hop of path) if (!hops.some((h) => h.sw === hop.sw && h.in === hop.in && h.out === hop.out)) hops.push(hop);
    }
    if (!sick && service.kind !== "office") spread(site, from, receivers.filter((r) => !plugged(site, r)), service.mbps, load);
    if (service.kind === "office") {
      for (const h of hops) load.set(key(h.sw, h.out, "out"), (load.get(key(h.sw, h.out, "out")) ?? 0) + service.mbps);
      if (hops[0]) load.set(key(hops[0].sw, hops[0].in, "in"), (load.get(key(hops[0].sw, hops[0].in, "in")) ?? 0) + service.mbps);
    }
    return { service, reasons, hops };
  });

  return drafts.map(({ service, reasons, hops }) => {
    if (service.kind !== "office") reasons.push(...multicastReasons(site, service, hops, load));
    reasons.push(...overloads(site, hops, load));
    reasons.sort((a, b) => RANK[b.level] - RANK[a.level] || a.delay - b.delay);
    return { service: service.name, level: reasons[0]?.level ?? "ok", reasons, hops };
  });
}

function overloads(site: Site, hops: Hop[], load: Load): Reason[] {
  const found: Reason[] = [];
  const look = (sw: string, port: string, way: "in" | "out") => {
    if (port.startsWith("Vlan")) return;
    const mbps = load.get(key(sw, port, way)) ?? 0;
    const max = limit(site, sw, port);
    if (mbps > max)
      found.push(reason("overload", `${port} on ${sw} gets ${number(mbps)} Mbps but carries ${number(max)}`, { level: "unreliable", sw, port }));
  };
  for (const h of hops) look(h.sw, h.out, "out");
  // A flood into the sender's own port drowns it just as well.
  if (hops[0]) for (const way of ["in", "out"] as const) look(hops[0].sw, hops[0].in, way);
  return found;
}

function multicastReasons(site: Site, service: Service, hops: Hop[], load: Load): Reason[] {
  const found: Reason[] = [];
  if (!hops.length) return found;
  const { vlan } = hops[0];
  const needy = hops.filter((h) => snoops(site.switches[h.sw], vlan));
  const asked = queriers(site, vlan);
  const lonely = needy.find((h) => !asked.some((q) => q === h.sw || !isReason(bridge(site, vlan, h.sw, q))));
  if (lonely) {
    const across = new Set(hops.map((h) => h.sw)).size > 1;
    found.push(reason("no-querier", across
      ? `No switch asks who is listening in VLAN ${vlan}, so ${lonely.sw} forgets the listeners and stops sending`
      : `No switch asks who is listening in VLAN ${vlan}; models differ on whether the stream then floods or stops`,
    { level: across ? "down" : "unreliable", delay: MEMBERSHIP_SECONDS, sw: lonely.sw, vlan }));
  }
  for (const hop of hops) {
    const sw = site.switches[hop.sw];
    const p = sw.ports[hop.in];
    const far = peer(site, hop.sw, hop.in);
    const arriving = far ? load.get(key(far.sw, far.port, "out")) : load.get(key(hop.sw, hop.in, "in"));
    if (p.stormMulticast && (arriving ?? service.mbps) > stormLimit(p.stormMulticast, hop.in, p.speed))
      found.push(reason("storm", `Storm control on ${hop.in} of ${hop.sw} drops multicast above ${number(stormLimit(p.stormMulticast, hop.in, p.speed))} Mbps`, { sw: hop.sw, port: hop.in }));
    if (sw.mlsQos && !p.trustDscp)
      found.push(reason("no-priority", `${hop.in} on ${hop.sw} wipes the priority mark, so the stream queues behind office traffic`, { level: "unreliable", sw: hop.sw, port: hop.in }));
    const sleepy = service.kind === "audio" && [hop.in, hop.out].find((port) => sw.ports[port].eee);
    if (sleepy) found.push(reason("eee", `Energy saving on ${sleepy} of ${hop.sw} upsets the audio clock`, { level: "unreliable", sw: hop.sw, port: sleepy }));
  }
  return found;
}

/** Can the person at the admin desk still open a session on this switch? null means yes. */
export function reach(site: Site, target: string): Reason | null {
  const desk = site.devices.find((d) => d.name === site.admin);
  if (!desk) return null;
  const sick = plugged(site, desk);
  if (sick) return sick;
  const sw = site.switches[target];
  const direct = bridge(site, desk.vlan, desk.sw, target);
  if (sviUp(sw, desk.vlan) && !isReason(direct)) return null;
  const vlans = Object.keys(sw.ports).filter((p) => p.startsWith("Vlan")).map((p) => Number(p.slice(4))).filter((v) => sviUp(sw, v));
  if (!vlans.length) return reason("no-address", `${target} has no working address of its own`, { sw: target });
  let why: Reason | null = null;
  for (const vlan of vlans) {
    if (vlan === desk.vlan) {
      why ??= direct as Reason;
      continue;
    }
    const path = route(site, desk, { name: target, sw: target, port: `Vlan${vlan}`, vlan, poe: false });
    if (isReason(path as Leg[] | Reason)) why ??= path as Reason;
    else if (!sw.routing && !sw.gateway) why ??= reason("no-gateway", `${target} has no default gateway to answer through`, { sw: target });
    else return null;
  }
  return why;
}
