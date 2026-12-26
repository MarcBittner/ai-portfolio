import { DAY } from "./engine";
import type { Arm, Plan, Session } from "./engine";

export interface Release { switchTested: boolean; oldReads: boolean; watcher: string; notes: boolean }
export interface Experiment { id: string; name: string; idea: string; people: string[]; plan: Plan; log: Session[]; release: Release; own?: boolean }

/** Homes per hundred: fixed and stayed away; said fixed, called the same day; said fixed, called on day 2 to 6;
 *  not fixed, called; not fixed, silent; not fixed, technician sent. */
type Mix = [number, number, number, number, number, number];
interface Cell { provider: string; app: string; fresh: number; old: number; mixNew: Mix; mixOld: Mix }

const KINDS = 6;
/** Fixed counts in a shuffled order, so the totals are chosen by hand and the days are not. */
function cell(c: Cell, arm: Arm, code: string, days: number, now: number, rnd: () => number): Session[] {
  const n = arm === "new" ? c.fresh : c.old, mix = arm === "new" ? c.mixNew : c.mixOld;
  const kinds: number[] = [];
  let left = n;
  for (let k = 0; k < KINDS; k++) { const m = k === KINDS - 1 ? left : Math.round((n * mix[k]) / 100); left -= m; for (let i = 0; i < m; i++) kinds.push(k); }
  for (let i = kinds.length - 1; i > 0; i--) { const j = Math.floor(rnd() * (i + 1)); [kinds[i], kinds[j]] = [kinds[j], kinds[i]]; }
  return kinds.map((k, i) => {
    const started = Math.round((now - ((i + rnd()) / n) * days * DAY) / 60_000) * 60_000;
    const after = (from: number, to: number) => { const t = started + (from + rnd() * (to - from)) * DAY; return t > now ? null : Math.round(t / 60_000) * 60_000; };
    return {
      home: `${code}-${c.provider[0]}${c.app.replace(/\D/g, "")}${arm[0]}${i + 1}`, provider: c.provider, app: c.app, arm, started,
      saidFixed: k < 3, called: k === 1 ? after(0.02, 0.9) : k === 2 ? after(1.5, 6) : k === 3 ? after(0.01, 0.6) : k === 5 ? after(0.01, 0.4) : null,
      technician: k === 5 ? after(1, 4) : null,
    };
  });
}

const BASE: Mix = [48, 4, 5, 24, 12, 7];

/** `now` is the moment the log ends. */
export function sample(now: number): Experiment[] {
  let seed = 20_011;
  const rnd = () => (seed = (seed * 48_271) % 2_147_483_647) / 2_147_483_647;
  const make = (id: string, name: string, idea: string, people: string[], days: number, daysLeft: number, minGain: number, cells: Cell[], release: Partial<Release> = {}): Experiment => ({
    id, name, idea, people, plan: { share: 0.5, minGain, window: 7, lastDay: now + daysLeft * DAY, leaveOut: [] },
    log: cells.flatMap((c) => [...cell(c, "new", id, days, now, rnd), ...cell(c, "old", id, days, now, rnd)]).sort((a, b) => a.started - b.started),
    release: { switchTested: false, oldReads: true, watcher: "", notes: true, ...release },
  });
  const both = (provider: string, app: string, n: number, mixNew: Mix, mixOld: Mix = BASE): Cell => ({ provider, app, fresh: n, old: n, mixNew, mixOld });
  const restart: Mix = [48, 3, 21, 11, 10, 7], walk: Mix = [57, 4, 4, 18, 11, 6], mesh: Mix = [33, 6, 9, 30, 13, 9], outage: Mix = [57, 3, 4, 14, 16, 6];
  return [
    make("RS", "Restart the router first", "The app restarts the router before it asks a single question.", ["Ines", "Tomas"], 42, 14, 0.03,
      [both("Alder", "6.1", 4300, restart), both("Birch", "6.1", 3700, restart), both("Cedar", "6.1", 1400, restart)]),
    make("OC", "Check for an outage first", "The app asks the provider for a known outage before it tests the home.", ["Kofi"], 28, 21, 0.03,
      [both("Alder", "6.1", 1900, outage), both("Birch", "6.1", 1700, outage),
        { provider: "Alder", app: "6.2", fresh: 410, old: 690, mixNew: [66, 3, 4, 10, 12, 5], mixOld: BASE }, { provider: "Birch", app: "6.2", fresh: 350, old: 570, mixNew: [66, 3, 4, 10, 12, 5], mixOld: BASE }]),
    make("SW", "Signal walk to the weak room", "The subscriber walks to the room with bad WiFi and the app says where to put the router.", ["Priya"], 35, 21, 0.03,
      [both("Alder", "6.1", 2600, walk), both("Birch", "6.1", 2300, walk), both("Cedar", "6.1", 1100, mesh)], { switchTested: true }),
    make("OQ", "One question at a time", "Each screen asks one thing, with a picture of the cable or light it means.", ["Lena"], 17, 42, 0.03,
      [both("Alder", "6.1", 950, [53, 4, 6, 20, 11, 6]), both("Birch", "6.1", 800, [53, 4, 6, 20, 11, 6])]),
    make("LB", "Read the router label by camera", "The camera reads make and model, so nobody has to type them.", ["Lena", "Tomas"], 30, 28, 0.03,
      [both("Birch", "6.1", 260, [50, 4, 6, 22, 11, 7])]),
  ];
}
