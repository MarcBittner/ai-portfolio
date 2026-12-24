import type { Claim, Connector, Row } from "./types";

const WEEKS = 12;

interface Spec {
  task: string; team: string; code: string; start: number; connector: Connector;
  claims: [string, number][];
  /** People: regular, regular with little AI, tried and stopped, never used it. */
  people: [number, number, number, number];
  items: number; minutes: number;
  /** Minutes per item: change for everybody after the start, and extra change on items done with AI. */
  common: number; withAi: number;
  returned: number; returnedWithAi: number;
}

const SPECS: Spec[] = [
  { task: "Broker email replies", team: "Sales support", code: "S", start: 5, connector: "none",
    claims: [["Email reply skill", 240]], people: [14, 3, 3, 12], items: 42, minutes: 11,
    common: -4.2, withAi: -0.8, returned: 0.03, returnedWithAi: 0.03 },
  { task: "Claim file summaries", team: "Claims", code: "C", start: 5, connector: "approved",
    claims: [["Claim summary skill", 130], ["Prompting basics class", 80]], people: [13, 2, 4, 19], items: 9, minutes: 36,
    common: -1.5, withAi: -14, returned: 0.05, returnedWithAi: 0.06 },
  { task: "Meeting notes to actions", team: "Operations", code: "O", start: 4, connector: "none",
    claims: [["Meeting notes class", 130]], people: [4, 5, 16, 7], items: 10, minutes: 26,
    common: -0.5, withAi: -14, returned: 0.03, returnedWithAi: 0.03 },
  { task: "Renewal quote comparison", team: "Underwriting", code: "U", start: 6, connector: "open",
    claims: [["Quote comparison plugin, pilot", 100]], people: [9, 0, 1, 21], items: 8, minutes: 50,
    common: -1, withAi: -21, returned: 0.04, returnedWithAi: 0.05 },
  { task: "Policy change letters", team: "Policy service", code: "P", start: 5, connector: "none",
    claims: [["Letter drafting skill", 90]], people: [13, 0, 2, 11], items: 15, minutes: 22,
    common: -0.5, withAi: -6, returned: 0.03, returnedWithAi: 0.46 },
  { task: "Month-end commentary", team: "Finance", code: "F", start: 4, connector: "approved",
    claims: [["Office hours, finance", 45]], people: [7, 4, 2, 11], items: 5, minutes: 42,
    common: -1, withAi: -20, returned: 0.02, returnedWithAi: 0.02 },
  { task: "Contract clause search", team: "Legal", code: "L", start: 6, connector: "approved",
    claims: [["Clause search site", 35]], people: [4, 0, 0, 8], items: 6, minutes: 45,
    common: 0, withAi: -18, returned: 0.02, returnedWithAi: 0.02 },
];

/** Small seeded generator, so every visitor starts from the same table. */
function random(seed: number) {
  return () => {
    seed = (seed + 0x6d2b79f5) | 0;
    let t = Math.imul(seed ^ (seed >>> 15), 1 | seed);
    t = (t + Math.imul(t ^ (t >>> 7), 61 | t)) ^ t;
    return ((t ^ (t >>> 14)) >>> 0) / 4294967296;
  };
}

export const sampleClaims = (): Claim[] => SPECS.flatMap((s) => s.claims.map(([claim, hours]) => ({
  task: s.task, team: s.team, claim, hours, start: s.start, connector: s.connector,
})));

export function sampleLog(): Row[] {
  const next = random(20260);
  const around = (x: number, spread: number) => x * (1 + spread * (next() + next() - 1));
  const rows: Row[] = [];
  for (const s of SPECS) {
    const kinds = s.people.flatMap((n, kind) => Array.from({ length: n }, () => kind));
    kinds.forEach((kind, i) => {
      const pace = around(s.minutes, 0.2);
      const load = around(s.items, 0.25);
      const gain = around(1, 0.5);
      const drift = around(1, 0.3);
      const begin = s.start + Math.floor(next() * 2);
      const stop = kind === 2 ? begin + 2 + Math.floor(next() * 2) : WEEKS + 1;
      const share = kind === 3 ? 0 : kind === 1 ? 0.36 : around(0.72, 0.2);
      for (let week = 1; week <= WEEKS; week++) {
        const away = next() < 0.03;
        const items = away ? 0 : Math.max(2, Math.round(around(load, 0.3)));
        const ai = week >= begin && week < stop ? Math.min(items, Math.round(items * share)) : 0;
        const minutes = items * around(pace + (week >= s.start ? s.common * drift : 0), 0.08) + ai * s.withAi * gain;
        let returned = 0;
        for (let k = 0; k < items; k++) if (next() < (k < ai ? s.returnedWithAi : s.returned)) returned++;
        rows.push({
          task: s.task, person: `${s.code}${String(i + 1).padStart(2, "0")}`, week, items,
          minutes: Math.round(minutes), returned, ai,
        });
      }
    });
  }
  return rows;
}
