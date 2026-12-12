import { CARRIER_FEED, TERMINAL_FEED } from "./data.ts";
import type { CarrierRow, TerminalRow } from "./data.ts";

export interface Ev {
  c: string;
  k: string;
  d: string;
}

export interface FeedHealth {
  terminalRows: number;
  carrierRows: number;
  repeatsDropped: number;
  confirmedByBoth: number;
  unmapped: { source: string; container: string; code: string }[];
  conflicts: { container: string; event: string; dates: string[] }[];
}

const TERMINAL_CODES: Record<string, string> = {
  AVL: "available", OGF: "gate_out", IGE: "empty_return", "CUS-H": "hold_on",
  "CUS-R": "hold_off", CLOSED: "closed", NOAPPT: "no_appointment",
};
const CARRIER_NAMES: Record<string, string> = {
  "Available for pickup": "available", "Full out": "gate_out", "Empty returned": "empty_return",
  "Customs hold": "hold_on", "Hold released": "hold_off",
};
const SINGLE = new Set(["available", "gate_out", "empty_return"]);

const carrierDay = (s: string): string => {
  const [m, d, y] = s.split("/");
  return `${y}-${m}-${d}`;
};

export function ingest(terminal: TerminalRow[] = TERMINAL_FEED, carrier: CarrierRow[] = CARRIER_FEED) {
  const rows: [string, string, string | undefined, string, string][] = [
    ...terminal.map(([c, code, ts]): [string, string, string | undefined, string, string] =>
      ["terminal", c, TERMINAL_CODES[code], code, ts.slice(0, 10)]),
    ...carrier.map(([c, name, d]): [string, string, string | undefined, string, string] =>
      ["carrier", c, CARRIER_NAMES[name], name, carrierDay(d)]),
  ];
  const seen = new Map<string, { ev: Ev; sources: Set<string> }>();
  const unmapped: FeedHealth["unmapped"] = [];
  let repeats = 0;
  for (const [source, c, kind, raw, d] of rows) {
    if (kind === undefined) {
      unmapped.push({ source, container: c, code: raw });
      continue;
    }
    const key = `${c}|${kind}|${d}`;
    let e = seen.get(key);
    if (!e) {
      e = { ev: { c, k: kind, d }, sources: new Set() };
      seen.set(key, e);
    }
    if (e.sources.has(source)) repeats += 1;
    e.sources.add(source);
  }
  const single = new Map<string, Set<string>>();
  for (const { ev } of seen.values()) {
    if (SINGLE.has(ev.k)) {
      const k = `${ev.c}|${ev.k}`;
      single.set(k, (single.get(k) ?? new Set()).add(ev.d));
    }
  }
  const conflicts = [...single.entries()]
    .filter(([, ds]) => ds.size > 1)
    .sort(([a], [b]) => (a < b ? -1 : a > b ? 1 : 0))
    .map(([k, ds]) => {
      const [container, event] = k.split("|");
      return { container, event, dates: [...ds].sort() };
    });
  const health: FeedHealth = {
    terminalRows: terminal.length,
    carrierRows: carrier.length,
    repeatsDropped: repeats,
    confirmedByBoth: [...seen.values()].filter((e) => e.sources.size === 2).length,
    unmapped,
    conflicts,
  };
  return { events: [...seen.values()].map((e) => e.ev), health };
}
