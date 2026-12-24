import { dayFromInput } from "./dates";
import type { Agreed } from "./plan";
import { random } from "./random";
import type { Settings, Study } from "./types";

/** Every trust, device, reader and study here is invented. */
export interface Site {
  id: string;
  name: string;
  short: string;
  settings: Settings;
}

const day = (d: string) => dayFromInput(d)!;
const LOG_START = day("2026-09-21");
export const LOG_END = day("2026-11-29");

const base = { include: "chest", exclude: "lateral, CT", minAge: 16, windowDays: 28, freezeFrom: day("2026-12-18"),
  freezeTo: day("2027-01-04"), promisedMinutes: 10, displayOpenRate: 0.7 };

export const SITES: Site[] = [
  { id: "harrowfell", name: "Harrowfell Teaching Hospitals", short: "Harrowfell",
    settings: { ...base, target: 0.75, reviewDay: day("2027-01-15"), daysAvailable: 2 } },
  { id: "saltmere", name: "Saltmere District Hospitals", short: "Saltmere",
    settings: { ...base, target: 0.5, reviewDay: day("2027-02-10"), daysAvailable: 3 } },
  { id: "brackenholt", name: "Brackenholt General", short: "Brackenholt",
    settings: { ...base, target: 0.65, reviewDay: day("2027-01-20"), daysAvailable: 2 } },
];

interface Shape {
  seed: number;
  perDay: number;
  readers: Record<string, number>;
  /** Readers who cover nights and weekends. */
  outOfHours: string[];
  devices: Record<string, string[]>;
  slow: number;
  flagHelps: boolean;
}
const SHAPES: Record<string, Shape> = {
  harrowfell: { seed: 11, perDay: 44, readers: { R01: 0.88, R02: 0.84, R03: 0.9, R04: 0.86, R05: 0.71, R06: 0.87, T01: 0, T02: 0 },
    outOfHours: ["T01", "T02", "R06"], devices: { ED: ["DR-ED"], GP: ["DR-1", "DR-2"], INPATIENT: ["MOB-1", "MOB-2", "DR-2"] },
    slow: 0, flagHelps: false },
  saltmere: { seed: 23, perDay: 38, readers: { R11: 0.24, R12: 0.31, R13: 0.18, R14: 0.35, R15: 0.27 },
    outOfHours: ["R14", "R15"], devices: { ED: ["DR-A"], GP: ["DR-B"], INPATIENT: ["MOB-7", "DR-B"] }, slow: 0.35, flagHelps: true },
  brackenholt: { seed: 37, perDay: 34, readers: { R21: 0.92, R22: 0.88, R23: 0.9, R24: 0.86 },
    outOfHours: ["R24"], devices: { ED: ["DX-1"], GP: ["DX-2", "DX-4"], INPATIENT: ["DX-3", "DX-2"] }, slow: 0, flagHelps: true },
};

/**
 * The log from September up to `end`, with each agreed fix taking effect on the day it lands. Every day has its own
 * seed, so a later log starts with exactly the same studies as the earlier one.
 */
export function sampleLog(siteId: string, end = LOG_END, agreed: Agreed[] = []): Study[] {
  const shape = SHAPES[siteId], out: Study[] = [];
  for (let d = LOG_START; d <= end; d++) {
    const live = agreed.filter((a) => a.lands <= d).map((a) => a.fix);
    const has = (kind: string) => live.some((f) => f.kind === kind);
    const r = random(shape.seed * 100003 + d);
    const pick = <T>(list: T[]) => list[Math.floor(r() * list.length)];
    const between = (lo: number, hi: number) => Math.round(lo + r() * (hi - lo));
    const weekend = (d + 4) % 7 === 0 || (d + 4) % 7 === 6;
    const count = Math.round(shape.perDay * (weekend ? 0.6 : 1) * (0.9 + r() * 0.2));
    for (let i = 0; i < count; i++) {
      const p = r();
      const source = weekend ? (p < 0.55 ? "ED" : "INPATIENT") : p < 0.33 ? "ED" : p < 0.68 ? "GP" : "INPATIENT";
      const hour = source === "GP" ? between(8, 16) : between(0, 23);
      const acquired = d * 1440 + hour * 60 + between(0, 59);
      const device = pick(shape.devices[source]);
      const mobile = device.startsWith("MOB");
      const age = r() < 0.05 ? between(1, 15) : between(22, 94);
      const lateral = !mobile && r() < 0.04;
      const renamed = siteId === "harrowfell" && mobile && d >= day("2026-10-12");
      const description = lateral ? "XR Chest lateral" : renamed ? "XR Chest mobile" : mobile ? "XR Chest AP" : "XR Chest PA";

      let sends = r() >= 0.012;
      if (renamed) {
        const rules = live.filter((f) => f.kind === "route");
        // The first routing change reaches only one of the two mobile units.
        const second = rules.length > 1 || rules.some((f) => f.segment?.value === "MOB-2");
        sends = sends && rules.length > 0 && (device === "MOB-1" || second);
      }
      const rejected = r() < (siteId === "brackenholt" && device === "DX-4" && !has("reject") ? 0.42 : 0.01);
      const slow = r() < shape.slow && !has("speed");
      // Every random number is drawn whether or not it is used, so one changed outcome never shifts the studies after it.
      const queue = between(1, 3), slowRun = between(35, 160), fastRun = between(2, 7), glance = between(1, 12), rush = r() * 0.05;
      const sent = sends ? acquired + queue : null;
      const result = sent !== null && !rejected ? sent + (slow ? slowRun : fastRun) : null;

      const urgent = r() < (source === "ED" ? 0.3 : source === "INPATIENT" ? 0.24 : 0.07);
      const night = weekend || hour < 8 || hour >= 18;
      const names = Object.keys(shape.readers);
      const covers = r() < 0.7, rushed = r() < 0.05, wait = r();
      const reader = pick(night && source !== "GP" && covers ? shape.outOfHours : names.filter((n) => !n.startsWith("T")));
      const waitHours = source === "ED" ? (rushed ? 0.05 + rush : 0.4 + wait * 3.2)
        : source === "INPATIENT" ? 3 + wait * 20 : 20 + wait * 72;
      const helped = shape.flagHelps && urgent && result !== null && !slow ? (source === "GP" ? 0.5 : 0.75) : 1;
      let signed: number | null = acquired + Math.max(3, Math.round(waitHours * 60 * helped));
      if (signed >= (end + 1) * 1440) signed = null;

      let rate = shape.readers[reader];
      if (has("access") && reader.startsWith("T")) rate = 0.85;
      if (has("display")) rate = Math.max(rate, 0.72);
      if (has("training") && !reader.startsWith("T")) rate = Math.max(rate, siteId === "saltmere" ? 0.27 : 0.86);
      const opens = r() < rate;
      const opened = signed !== null && result !== null && result < signed && opens
        ? Math.max(result, signed - glance) : null;
      out.push({ id: `${siteId.slice(0, 2).toUpperCase()}${d - LOG_START + 100}-${String(i + 1).padStart(3, "0")}`, acquired, device, description,
        age, source, sent, result, status: result !== null ? "OK" : sent !== null ? "REJECTED no view position" : "",
        urgent: urgent && result !== null, opened, signed, reader: signed === null ? "" : reader });
    }
  }
  return out;
}
