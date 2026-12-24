import type { Port, Switch } from "./types";

export type Context =
  | { mode: "global" }
  | { mode: "port"; ports: string[] }
  | { mode: "vlan"; ids: number[] }
  | { mode: "other" };

/** ok: changed something. noop: read, changed nothing. refused: the switch would print an error.
 *  unjudged: a real command perhaps, but outside what this tool models. */
export type LineKind = "ok" | "noop" | "refused" | "unjudged";

export interface LineResult {
  ctx: Context;
  kind: LineKind;
  read: string;
  note: string;
}

class Refused extends Error {}
class Unjudged extends Error {}

const GLOBAL: Context = { mode: "global" };

const PORT_TYPES: [full: string, short: string, mbps: number][] = [
  ["fastethernet", "Fa", 100],
  ["gigabitethernet", "Gi", 1000],
  ["twogigabitethernet", "Tw", 2500],
  ["fivegigabitethernet", "Fi", 5000],
  ["tengigabitethernet", "Te", 10_000],
  ["twentyfivegige", "Twe", 25_000],
  ["fortygigabitethernet", "Fo", 40_000],
  ["hundredgige", "Hu", 100_000],
];

export function portName(text: string): string | null {
  const m = /^([a-z]+)\s*(\d+(?:\/\d+)*)$/i.exec(text.trim());
  if (!m) return null;
  const word = m[1].toLowerCase();
  if (word === "v" || (word.length > 1 && "vlan".startsWith(word))) return `Vlan${Number(m[2])}`;
  if (word === "g") return `Gi${m[2]}`;
  if (word.length < 2) return null;
  const exact = PORT_TYPES.find(([, short]) => short.toLowerCase() === word);
  const type = exact ?? PORT_TYPES.find(([full]) => full.startsWith(word));
  return type ? `${type[1]}${m[2]}` : null;
}

export const isSvi = (port: string) => port.startsWith("Vlan");

export function capacity(port: string, speed: number): number {
  const prefix = /^[A-Za-z]+/.exec(port)?.[0];
  const line = PORT_TYPES.find(([, short]) => short === prefix)?.[2] ?? 1000;
  return speed ? Math.min(speed, line) : line;
}

function portRange(text: string): string[] {
  const names: string[] = [];
  for (const part of text.split(",")) {
    const m = /^\s*(.*?\d)\s*(?:-\s*(\d+))?\s*$/.exec(part);
    const first = m && portName(m[1]);
    if (!m || !first) throw new Refused("That is not a port name.");
    const last = m[2] === undefined ? null : Number(m[2]);
    const [, stem, start] = /^(.*?)(\d+)$/.exec(first)!;
    if (last !== null && (last < Number(start) || last - Number(start) > 512)) throw new Refused("That port range runs backwards.");
    for (let i = Number(start); i <= (last ?? Number(start)); i++) names.push(`${stem}${i}`);
  }
  return names;
}

function vlanId(text: string): number {
  const id = Number(text);
  if (!/^\d+$/.test(text) || id < 1 || id > 4094) throw new Refused("VLAN numbers run from 1 to 4094.");
  return id;
}

export function vlanList(text: string): number[] {
  const ids = new Set<number>();
  for (const part of text.replace(/\s/g, "").split(",")) {
    const [from, to = from, more] = part.split("-");
    if (more !== undefined || vlanId(to) < vlanId(from)) throw new Refused("That is not a VLAN list.");
    for (let id = vlanId(from); id <= vlanId(to); id++) ids.add(id);
  }
  return [...ids].sort((a, b) => a - b);
}

export function formatVlans(allowed: "all" | number[]): string {
  if (allowed === "all") return "all";
  if (!allowed.length) return "none";
  const parts: string[] = [];
  for (let i = 0; i < allowed.length; i++) {
    let j = i;
    while (allowed[j + 1] === allowed[j] + 1) j++;
    parts.push(j === i ? `${allowed[i]}` : j === i + 1 ? `${allowed[i]},${allowed[j]}` : `${allowed[i]}-${allowed[j]}`);
    i = j;
  }
  return parts.join(",");
}

const ALL_VLANS = () => Array.from({ length: 4094 }, (_, i) => i + 1);
const tidy = (ids: number[]): "all" | number[] => (ids.length === 4094 ? "all" : ids);

export const blankPort = (): Port => ({
  shutdown: false, desc: "", mode: "auto", nonegotiate: false, access: 1, native: 1, allowed: "all", trustDscp: false,
  eee: false, stormMulticast: "", poeOff: false, speed: 0, ip: "", pim: false,
});

export const blankSwitch = (name: string): Switch => ({
  name, vlans: { "1": "" }, ports: {}, routing: false, gateway: "", snooping: true, snoopingOff: [], querier: false,
  querierVlans: [], querierAddress: "", mlsQos: false, http: false,
});

const without = (list: number[], id: number) => list.filter((x) => x !== id);
const withId = (list: number[], id: number) => [...without(list, id), id].sort((a, b) => a - b);
const IP = /^\d{1,3}(\.\d{1,3}){3}$/;
const address = (text: string) => {
  if (!IP.test(text) || text.split(".").some((n) => Number(n) > 255)) throw new Refused("That is not an IP address.");
  return text;
};
const unjudged = (why: string) => () => {
  throw new Unjudged(why);
};

type Run<T> = (target: T, args: string[], sw: Switch) => void;
interface Command<T> {
  words: string[];
  set?: Run<T>;
  unset?: Run<T>;
  where?: "physical" | "svi";
}

// In a pattern <x> is one word and <...> is the rest of the line.
const cmd = <T>(pattern: string, set?: Run<T>, unset?: Run<T>, where?: "physical" | "svi"): Command<T> => ({
  words: pattern.split(" "), set, unset, where,
});

const speed: Run<Port> = (p, [text]) => {
  if (text !== "auto" && !/^(10|100|1000|2500|5000|10000)$/.test(text)) throw new Refused("That is not a port speed.");
  p.speed = text === "auto" ? 0 : Number(text);
};

function storm(p: Port, [text]: string[]) {
  const percent = /^(\d+(?:\.\d+)?)(?:\s+\d+(?:\.\d+)?)?$/.exec(text);
  const rate = /^bps\s+(\d+(?:\.\d+)?)([kmg]?)(?:\s+\d+(?:\.\d+)?[kmg]?)?$/i.exec(text);
  if (percent && Number(percent[1]) <= 100) p.stormMulticast = percent[1];
  else if (rate) p.stormMulticast = `bps ${rate[1]}${rate[2].toLowerCase()}`;
  else throw new Unjudged("Only a multicast level in percent or bps is modelled.");
}

function setAllowed(p: Port, change: (now: number[]) => number[]) {
  p.allowed = tidy(change(p.allowed === "all" ? ALL_VLANS() : p.allowed));
}

const PORT_COMMANDS: Command<Port>[] = [
  cmd("description <...>", (p, [t]) => (p.desc = t), (p) => (p.desc = "")),
  cmd("shutdown", (p) => (p.shutdown = true), (p) => (p.shutdown = false)),
  cmd("switchport", unjudged("Routed ports are not modelled."), unjudged("Routed ports are not modelled.")),
  cmd("switchport mode access", (p) => (p.mode = "access"), (p) => (p.mode = "auto"), "physical"),
  cmd("switchport mode trunk", (p) => (p.mode = "trunk"), (p) => (p.mode = "auto"), "physical"),
  cmd("switchport mode dynamic auto", (p) => (p.mode = "auto"), undefined, "physical"),
  cmd("switchport mode", undefined, (p) => (p.mode = "auto"), "physical"),
  cmd("switchport nonegotiate", (p) => (p.nonegotiate = true), (p) => (p.nonegotiate = false), "physical"),
  cmd("switchport access vlan <id>", (p, [t], sw) => {
    p.access = vlanId(t);
    sw.vlans[p.access] ??= "";
  }, (p) => (p.access = 1), "physical"),
  cmd("switchport trunk native vlan <id>", (p, [t]) => (p.native = vlanId(t)), (p) => (p.native = 1), "physical"),
  cmd("switchport trunk allowed vlan <...>", (p, [t]) => (p.allowed = tidy(vlanList(t))), (p, [t]) => {
    if (t) throw new Unjudged("With a list behind it, releases differ on what this does. Use remove.");
    p.allowed = "all";
  }, "physical"),
  cmd("switchport trunk allowed vlan all", (p) => (p.allowed = "all"), undefined, "physical"),
  cmd("switchport trunk allowed vlan none", (p) => (p.allowed = []), undefined, "physical"),
  cmd("switchport trunk allowed vlan add <...>", (p, [t]) => {
    const more = vlanList(t);
    setAllowed(p, (now) => [...new Set([...now, ...more])].sort((a, b) => a - b));
  }, undefined, "physical"),
  cmd("switchport trunk allowed vlan remove <...>", (p, [t]) => {
    const less = new Set(vlanList(t));
    setAllowed(p, (now) => now.filter((id) => !less.has(id)));
  }, undefined, "physical"),
  cmd("switchport trunk allowed vlan except <...>", (p, [t]) => {
    const less = new Set(vlanList(t));
    p.allowed = tidy(ALL_VLANS().filter((id) => !less.has(id)));
  }, undefined, "physical"),
  cmd("mls qos trust dscp", (p) => (p.trustDscp = true), (p) => (p.trustDscp = false), "physical"),
  cmd("mls qos trust cos", (p) => (p.trustDscp = false), undefined, "physical"),
  cmd("mls qos trust", undefined, (p) => (p.trustDscp = false), "physical"),
  cmd("power efficient-ethernet auto", (p) => (p.eee = true), (p) => (p.eee = false), "physical"),
  cmd("power inline never", (p) => (p.poeOff = true), (p) => (p.poeOff = false), "physical"),
  cmd("power inline auto", (p) => (p.poeOff = false), undefined, "physical"),
  cmd("speed <n>", speed, (p) => (p.speed = 0), "physical"),
  cmd("storm-control multicast level <...>", storm, (p) => (p.stormMulticast = ""), "physical"),
  cmd("ip address <ip> <mask>", (p, [ip, mask]) => {
    const next = `${address(ip)} ${address(mask)}`;
    if (p.ip && p.ip !== next) throw new Unjudged("Moving a gateway to a new address is not modelled: devices keep the old one.");
    p.ip = next;
  }, (p) => (p.ip = ""), "svi"),
  cmd("ip address dhcp", unjudged("An address from DHCP is not modelled."), undefined, "svi"),
  cmd("ip pim sparse-mode", (p) => (p.pim = true), (p) => (p.pim = false), "svi"),
];

const GLOBAL_COMMANDS: Command<Switch>[] = [
  cmd("hostname <name>", (sw, [t]) => {
    if (sw.name && sw.name !== t) throw new Unjudged("Renaming a switch is not modelled.");
    sw.name = t;
  }),
  cmd("ip routing", (sw) => (sw.routing = true), (sw) => (sw.routing = false)),
  cmd("ip default-gateway <ip>", (sw, [t]) => (sw.gateway = address(t)), (sw) => (sw.gateway = "")),
  cmd("ip http server", (sw) => (sw.http = true), (sw) => (sw.http = false)),
  cmd("ip igmp snooping", (sw) => (sw.snooping = true), (sw) => (sw.snooping = false)),
  cmd("ip igmp snooping vlan <id>", (sw, [t]) => (sw.snoopingOff = without(sw.snoopingOff, vlanId(t))),
    (sw, [t]) => (sw.snoopingOff = withId(sw.snoopingOff, vlanId(t)))),
  cmd("ip igmp snooping querier", (sw) => (sw.querier = true), (sw) => (sw.querier = false)),
  cmd("ip igmp snooping querier address <ip>", (sw, [t]) => (sw.querierAddress = address(t)), (sw) => (sw.querierAddress = "")),
  cmd("ip igmp snooping vlan <id> querier", (sw, [t]) => (sw.querierVlans = withId(sw.querierVlans, vlanId(t))),
    (sw, [t]) => (sw.querierVlans = without(sw.querierVlans, vlanId(t)))),
  cmd("mls qos", (sw) => (sw.mlsQos = true), (sw) => (sw.mlsQos = false)),
];

const isArg = (word: string) => word.startsWith("<");

type Match<T> = { command: Command<T>; args: string[]; exact: number; read: string } | "incomplete" | null;

function match<T>(command: Command<T>, tokens: string[], negated: boolean): Match<T> {
  const args: string[] = [];
  const read: string[] = [];
  let exact = 0;
  let i = 0;
  for (const word of command.words) {
    const token = tokens[i];
    if (token === undefined) {
      if (negated && isArg(word) && command.words[command.words.length - 1] === word) return { command, args, exact, read: read.join(" ") };
      return i > 0 ? "incomplete" : null;
    }
    if (word === "<...>") {
      const rest = tokens.slice(i).join(" ");
      return { command, args: [...args, rest], exact, read: [...read, rest].join(" ") };
    }
    if (isArg(word)) {
      args.push(token);
      read.push(token);
    } else {
      const typed = token.toLowerCase();
      if (typed !== word && (typed.length < 2 || !word.startsWith(typed))) return null;
      if (typed === word) exact++;
      read.push(word);
    }
    i++;
  }
  return i === tokens.length ? { command, args, exact: exact + 1, read: read.join(" ") } : null;
}

const literals = (words: string[]) => words.filter((w) => !isArg(w)).length;

function find<T>(commands: Command<T>[], tokens: string[], negated: boolean) {
  let incomplete = false;
  const hits: Exclude<Match<T>, "incomplete" | null>[] = [];
  for (const command of commands) {
    const m = match(command, tokens, negated);
    if (m === "incomplete") incomplete = true;
    else if (m && (negated ? command.unset : command.set)) hits.push(m);
  }
  // "allowed vlan add 50" also fits "allowed vlan <list>"; the pattern with more fixed words is the real one.
  hits.sort((a, b) => literals(b.command.words) - literals(a.command.words) || b.exact - a.exact);
  const [best, next] = hits;
  if (best && next && literals(best.command.words) === literals(next.command.words) && best.exact === next.exact)
    throw new Refused("Short form fits two commands.");
  return { best, incomplete };
}

const OPENS_BLOCK =
  /^(router|line|ip access-list|ip dhcp pool|ip sla|ip vrf|vrf|class-map|policy-map|route-map|aaa|crypto|archive|control-plane|template|flow|monitor|macro|redundancy|key|spanning-tree mst configuration|parameter-map|interface)\b/i;

function openPorts(sw: Switch, text: string, building: boolean): { ports: string[]; made: boolean } {
  if (/^(po|lo|tu|bd|app|mg)/i.test(text)) throw new Unjudged("Only physical ports and VLAN interfaces are modelled.");
  const ports = portRange(text);
  let made = false;
  for (const port of ports) {
    if (Object.hasOwn(sw.ports, port)) continue;
    if (isSvi(port)) vlanId(port.slice(4));
    else if (!building) throw new Refused(`${sw.name} has no port ${port}.`);
  }
  for (const port of ports) {
    if (Object.hasOwn(sw.ports, port)) continue;
    sw.ports[port] = blankPort();
    made = true;
  }
  return { ports, made };
}

function apply(sw: Switch, ctx: Context, line: string, building: boolean): Omit<LineResult, "kind"> & { kind?: LineKind } {
  let tokens = line.split(/\s+/);
  let text = tokens.join(" ");
  if (/^(conf(igure)?\s+t(erm(inal)?)?|end|exit|do\s+sh(ow)?\s.*|sh(ow)?\s.*|ter(minal)?\s.*|en(able)?|y(es)?)$/i.test(text))
    return { ctx: /^(end|exit|conf)/i.test(text) ? GLOBAL : ctx, kind: "noop", read: text, note: "" };
  if (/^(do\s+)?(wr(ite)?(\s+mem(ory)?)?|copy\s+run\S*\s+start\S*)$/i.test(text))
    return { ctx, kind: "noop", read: text, note: "Saves the change before anyone has checked it." };
  if (/^(do\s+)?reload\s+(in\s+\d+|cancel)$/i.test(text)) return { ctx, kind: "noop", read: text, note: "" };
  if (/^(do\s+)?reload\b/i.test(text)) throw new Unjudged("Restarts the whole switch and everything on it.");

  const reset = /^default\s+int\w*\s+(.+)$/i.exec(text);
  if (reset) {
    const { ports } = openPorts(sw, reset[1].replace(/^range\s+/i, ""), false);
    for (const port of ports) sw.ports[port] = blankPort();
    return { ctx: GLOBAL, read: `default interface ${ports.join(",")}`, note: "" };
  }

  const negated = tokens[0].toLowerCase() === "no";
  if (negated) {
    tokens = tokens.slice(1);
    text = tokens.join(" ");
    if (!text) throw new Refused("Incomplete command.");
  }
  const no = negated ? "no " : "";

  const open = /^int(?:e|er|erf|erfa|erfac|erface)?\s+(.+)$/i.exec(text);
  if (open) {
    if (negated) {
      const port = portName(open[1]);
      if (!port) throw new Refused("That is not a port name.");
      if (!isSvi(port)) throw new Refused("A physical port cannot be removed.");
      delete sw.ports[port];
      return { ctx: GLOBAL, read: `no interface ${port}`, note: "" };
    }
    const { ports, made } = openPorts(sw, open[1].replace(/^ra(nge)?\s+/i, ""), building);
    return { ctx: { mode: "port", ports }, kind: made ? "ok" : "noop", read: `interface ${ports.join(",")}`, note: "" };
  }
  if (/^int\w*$/i.test(text)) throw new Refused("Incomplete command.");

  const vlan = /^vl(?:an?)?\s+([\d,\s-]+)$/i.exec(text);
  if (vlan) {
    const ids = vlanList(vlan[1]);
    if (negated) {
      if (ids.some((id) => id === 1 || (id >= 1002 && id <= 1005))) throw new Refused("The default VLANs cannot be deleted.");
      for (const id of ids) delete sw.vlans[id];
      return { ctx: GLOBAL, read: `no vlan ${formatVlans(ids)}`, note: "" };
    }
    for (const id of ids) sw.vlans[id] ??= "";
    return { ctx: { mode: "vlan", ids }, read: `vlan ${formatVlans(ids)}`, note: "" };
  }

  if (ctx.mode === "other") throw new Unjudged("Belongs to a block this tool does not model.");

  if (ctx.mode === "vlan") {
    const name = /^na(?:me?)?(?:\s+(\S+))?$/i.exec(text);
    if (name) {
      if (!negated && !name[1]) throw new Refused("Incomplete command.");
      for (const id of ctx.ids) sw.vlans[id] = negated ? "" : name[1];
      return { ctx, read: `${no}name ${name[1] ?? ""}`.trim(), note: "" };
    }
  }

  const port = find(PORT_COMMANDS, tokens, negated);
  if (ctx.mode === "port" && port.best) {
    const { command, args, read } = port.best;
    const run = (negated ? command.unset : command.set)!;
    for (const name of ctx.ports) {
      if (command.where === "svi" && !isSvi(name)) throw new Unjudged("Routed ports are not modelled.");
      if (command.where === "physical" && isSvi(name)) throw new Refused("A VLAN interface does not take this command.");
    }
    const draft = ctx.ports.map((name) => ({ name, port: structuredClone(sw.ports[name]) }));
    for (const d of draft) run(d.port, args, sw);
    for (const d of draft) sw.ports[d.name] = d.port;
    return { ctx, read: no + read, note: "" };
  }

  const global = find(GLOBAL_COMMANDS, tokens, negated);
  if (global.best) {
    const { command, args, read } = global.best;
    (negated ? command.unset : command.set)!(sw, args, sw);
    return { ctx: GLOBAL, read: no + read, note: "" };
  }

  if (port.best) throw new Refused("No port is open at this point: an interface line is missing or was refused.");
  if (port.incomplete || global.incomplete) throw new Refused("Incomplete command.");
  throw new Unjudged("This tool does not model this command.");
}

export function runLine(sw: Switch, ctx: Context, raw: string, building = false): LineResult {
  const line = raw.trim();
  const before = JSON.stringify(sw);
  try {
    const { kind, ...result } = apply(sw, ctx, line, building);
    return { ...result, kind: JSON.stringify(sw) !== before ? "ok" : kind === "ok" ? "ok" : "noop" };
  } catch (error) {
    if (error instanceof Refused) return { ctx, kind: "refused", read: line, note: error.message };
    if (error instanceof Unjudged)
      return { ctx: OPENS_BLOCK.test(line) ? { mode: "other" } : ctx, kind: "unjudged", read: line, note: error.message };
    throw error;
  }
}

const NOT_SETTINGS = /^(building configuration|current configuration|version|service|boot|end$|last configuration|ntp clock-period)/i;

const OPAQUE =
  /^(channel-group|no switchport$|ip access-group|ip vrf|vrf forwarding|service-policy|switchport (voice|port-security|mode (private|dot1q))|authentication|dot1x|mab)\b/i;

export function parseConfig(text: string): { sw: Switch; unread: { n: number; text: string }[]; opaque: Record<string, string> } {
  const sw = blankSwitch("");
  const unread: { n: number; text: string }[] = [];
  const opaque: Record<string, string> = {};
  let ctx: Context = GLOBAL;
  let skipUntil: ((line: string) => boolean) | null = null;
  text.split(/\r?\n/).forEach((raw, i) => {
    const line = raw.trim();
    if (skipUntil) {
      if (skipUntil(line)) skipUntil = null;
      return;
    }
    if (!line || line.startsWith("!") || NOT_SETTINGS.test(line)) return;
    const banner = /^banner\s+\S+\s+(\^C|\S)(.*)$/i.exec(line);
    if (banner) {
      if (!banner[2].includes(banner[1])) skipUntil = (l) => l.includes(banner[1]);
      return;
    }
    if (/^certificate\s/i.test(line)) {
      skipUntil = (l) => l === "quit";
      return;
    }
    if (!/^\s/.test(raw) && ctx.mode === "other") ctx = GLOBAL;
    const result = runLine(sw, ctx, line, true);
    ctx = result.ctx;
    if (result.kind !== "refused" && result.kind !== "unjudged") return;
    unread.push({ n: i + 1, text: line });
    if (ctx.mode === "port" && OPAQUE.test(line)) for (const port of ctx.ports) opaque[port] ??= line;
  });
  return { sw, unread, opaque };
}
