import type { Check, Undo } from "./change";
import { formatVlans, isSvi } from "./ios";
import { clock } from "./site";
import type { Change, Site, Switch } from "./types";

export interface Look {
  sw: string;
  command: string;
  expect: string;
}

export interface RunSheet {
  start: number;
  /** Switches that get a timed restart as a safety net, because the change touches the way to reach them. */
  guard: string[];
  looks: Look[];
  ask: string[];
  text: string;
}

const same = (a: unknown, b: unknown) => JSON.stringify(a) === JSON.stringify(b);

function touchesTheWayIn(site: Site, a: Switch, b: Switch): boolean {
  const cabled = site.links.flatMap((l) => [l.a, l.b]).filter((e) => e.sw === a.name).map((e) => e.port);
  const ports = [...new Set([...Object.keys(a.ports), ...Object.keys(b.ports)])].filter((p) => !same(a.ports[p], b.ports[p]));
  return ports.some((p) => isSvi(p) || cabled.includes(p)) || a.routing !== b.routing || a.gateway !== b.gateway
    || Object.keys(a.vlans).some((id) => b.vlans[id] === undefined);
}

export function runSheet(site: Site, change: Change, check: Check, undo: Undo): RunSheet {
  const looks: Look[] = [];
  const guard: string[] = [];
  const multicast = site.services.filter((s) => s.kind !== "office" && check.touched.includes(s.name));
  for (const [name, a] of Object.entries(site.switches)) {
    const b = check.switches[name];
    if (same(a, b)) continue;
    if (touchesTheWayIn(site, a, b)) guard.push(name);
    const fresh = Object.keys(b.vlans).filter((id) => a.vlans[id] === undefined).map(Number);
    if (fresh.length) looks.push({ sw: name, command: "show vlan brief", expect: `VLAN ${formatVlans(fresh)} is listed as active` });
    for (const port of Object.keys(b.ports).filter((p) => !isSvi(p) && !same(a.ports[p], b.ports[p]))) {
      const p = b.ports[port];
      if (p.shutdown) looks.push({ sw: name, command: `show interfaces ${port} status`, expect: "disabled" });
      else if (p.mode === "trunk") looks.push({ sw: name, command: `show interfaces ${port} trunk`, expect: `VLANs allowed: ${formatVlans(p.allowed)}` });
      else looks.push({ sw: name, command: `show interfaces ${port} status`, expect: `connected, VLAN ${p.access}` });
    }
  }
  if (multicast.length) {
    const vlans = [...new Set(multicast.map((s) => site.devices.find((d) => d.name === s.from)!.vlan))].sort((a, b) => a - b);
    const sw = guard[0] ?? Object.keys(site.switches)[0];
    looks.push({ sw, command: "show ip igmp snooping querier", expect: `a querier for VLAN ${vlans.join(" and ")}, again after 5 minutes` });
  }
  const ask = [...new Set([change.goal, ...check.touched].filter(Boolean))];
  const start = check.window.start ?? 0;
  const { paste, watch, undo: back } = check.need;
  const lines = [
    `RUN SHEET: ${change.title}`,
    `Start ${clock(start)}. Decide by ${clock(start + paste + watch)}. Undone by ${clock(start + paste + watch + back)}.`,
    "",
    ...(guard.length ? [
      `1. Safety net on ${guard.join(", ")}: type "write memory" to keep today's config, then "reload in ${paste + watch}".`,
      "   If you lose the switch, it restarts by itself with that config. Everything plugged into it drops while it boots.",
    ] : ["1. No safety net needed: the change does not touch the way you reach the switch."]),
    "",
    "2. Paste, one switch at a time:",
    change.text.trim(),
    "",
    "3. Check:",
    ...looks.map((l) => `   ${l.sw}# ${l.command}   (expect: ${l.expect})`),
    ...(ask.length ? ["   Ask on site whether these work:", ...ask.map((a) => `   [ ] ${a}`)] : []),
    "",
    `4. All good: ${guard.length ? `type "reload cancel", then ` : ""}type "write memory" on each switch.`,
    `   Not good: paste this undo.${undo.reachable ? "" : " It needs a console cable, the network path is gone."}`,
    undo.text.trim(),
    "",
  ];
  return { start, guard, looks, ask, text: lines.join("\n") };
}
