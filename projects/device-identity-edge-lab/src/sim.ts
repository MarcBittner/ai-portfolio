import { BROWSERS, MODES, type Browser, type Mode, type Rules, type Store } from "./policy.ts";

const STORES: Store[] = ["cookie", "localStorage", "indexedDB"];

export function rng(seed: number): () => number {
  let s = seed >>> 0;
  return () => {
    s = (s + 0x6d2b79f5) >>> 0;
    let t = s;
    t = Math.imul(t ^ (t >>> 15), t | 1);
    t ^= t + Math.imul(t ^ (t >>> 7), t | 61);
    return ((t ^ (t >>> 14)) >>> 0) / 4294967296;
  };
}

export interface Cell {
  browser: Browser;
  mode: Mode;
  visits: number;
  newIds: number;
  churnPct: number;
  /** share of devices still carrying their first identifier after the window */
  retainedPct: number;
  /** median days an identifier lived before being replaced */
  medianLifeDays: number;
}

export const DEVICES = 400;
export const WINDOW_DAYS = 90;

/**
 * Each device visits with gaps drawn from a heavy-tailed distribution (most gaps a few
 * days, some weeks). An identifier survives a visit when at least one store written
 * at the previous visit is still inside its ttl and the user did not clear site data;
 * a surviving identifier is written back to every store, which is what the SDK's
 * self-heal does.
 */
export function simulateCell(rules: Rules, browser: Browser, mode: Mode, seed = 7): Cell {
  const ttl = rules[browser][mode].ttl;
  const best = Math.max(...STORES.map((s) => ttl[s]));
  const rand = rng(seed + BROWSERS.indexOf(browser) * 101 + MODES.indexOf(mode) * 13);
  let visits = 0;
  let newIds = 0;
  let firstKept = 0;
  const lives: number[] = [];
  for (let d = 0; d < DEVICES; d++) {
    let day = 0;
    let idBorn = 0;
    let first = true;
    let kept = true;
    newIds++;
    while (true) {
      const gap = Math.max(1, Math.round(-Math.log(1 - rand()) * 6 * (rand() < 0.2 ? 4 : 1)));
      day += gap;
      if (day > WINDOW_DAYS) break;
      visits++;
      const cleared = rand() < 1 - Math.pow(1 - 0.004, gap);
      if (cleared || gap > best) {
        lives.push(day - idBorn);
        idBorn = day;
        newIds++;
        if (first) kept = false;
      }
      first = false;
    }
    if (kept) firstKept++;
  }
  lives.sort((a, b) => a - b);
  return {
    browser,
    mode,
    visits,
    newIds,
    churnPct: round((100 * (newIds - DEVICES)) / Math.max(1, visits)),
    retainedPct: round((100 * firstKept) / DEVICES),
    medianLifeDays: lives.length ? lives[Math.floor(lives.length / 2)] : WINDOW_DAYS,
  };
}

export function simulate(rules: Rules): Cell[] {
  return BROWSERS.flatMap((b) => MODES.map((m) => simulateCell(rules, b, m)));
}

export interface Alert {
  browser: Browser;
  mode: Mode;
  baselineChurnPct: number;
  currentChurnPct: number;
  deltaPts: number;
  severity: "page" | "warn";
}

/** Alert when churn rises by at least 1.5 points and 25 % relative; page at 5 points. */
export function regressions(base: Cell[], cur: Cell[]): Alert[] {
  const out: Alert[] = [];
  for (const c of cur) {
    const b = base.find((x) => x.browser === c.browser && x.mode === c.mode);
    if (!b) continue;
    const delta = round(c.churnPct - b.churnPct);
    if (delta >= 1.5 && c.churnPct >= b.churnPct * 1.25)
      out.push({
        browser: c.browser,
        mode: c.mode,
        baselineChurnPct: b.churnPct,
        currentChurnPct: c.churnPct,
        deltaPts: delta,
        severity: delta >= 5 ? "page" : "warn",
      });
  }
  return out.sort((a, b) => b.deltaPts - a.deltaPts);
}

function round(n: number): number {
  return Math.round(n * 10) / 10;
}
