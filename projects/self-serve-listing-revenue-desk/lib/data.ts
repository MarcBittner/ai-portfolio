import { JOBS, JobId, ONE_TIME_PRICE, PRODUCTS, ProductId } from "./catalog";

export const MONTHS = ["Jul", "Aug", "Sep", "Oct", "Nov", "Dec"];
export const NOW = MONTHS.length - 1;

export interface Subscription {
  id: string;
  business: string;
  town: string;
  job: JobId;
  product: ProductId;
  plan: "monthly" | "one-time";
  start: number;
  /** month index of the first month not billed; null while active */
  end: number | null;
}

export interface Visitor {
  job: JobId;
  arm: "control" | "job-first";
  revenue: number;
}

export interface Store {
  subs: Subscription[];
  visitors: Visitor[];
}

export function rng(seed: number): () => number {
  let a = seed >>> 0;
  return () => {
    a = (a + 0x6d2b79f5) >>> 0;
    let t = Math.imul(a ^ (a >>> 15), 1 | a);
    t = (t + Math.imul(t ^ (t >>> 7), 61 | t)) ^ t;
    return ((t ^ (t >>> 14)) >>> 0) / 4294967296;
  };
}

const CHURN: Record<JobId, [first: number, later: number]> = {
  "fill-a-date": [0.22, 0.1],
  "be-found": [0.1, 0.05],
  announce: [0.62, 0.35],
  "slow-days": [0.17, 0.08],
};
const NEW_PER_MONTH: Record<JobId, number> = { "fill-a-date": 52, "be-found": 34, announce: 44, "slow-days": 26 };
const TRADES: Record<JobId, string[]> = {
  "fill-a-date": ["Pottery Studio", "Yoga Loft", "Playhouse", "Dance School"],
  "be-found": ["Plumbing", "Family Dental", "Tree Service", "Appliance Repair"],
  announce: ["Bakery", "Barber Shop", "Bike Shop", "Florist"],
  "slow-days": ["Taproom", "Diner", "Cafe", "Bowling Lanes"],
};
const NAMES = ["Maple", "Harbor", "Juniper", "Old Mill", "Cedar", "Lantern", "Bluebird", "Foundry", "Orchard", "Kestrel"];
export const TOWNS = ["Ashford", "Bellwood", "Cold Spring", "Dunmore", "Elm Grove"];

const pick = <T>(r: () => number, xs: T[]) => xs[Math.floor(r() * xs.length)];

export function seed(): Store {
  const r = rng(11);
  const subs: Subscription[] = [];
  let n = 1000;
  for (let start = 0; start <= NOW; start++) {
    for (const job of JOBS) {
      const count = Math.round(NEW_PER_MONTH[job.id] * (1 + start * 0.07));
      for (let i = 0; i < count; i++) {
        let end: number | null = null;
        for (let m = start + 1; m <= NOW; m++) {
          if (r() < CHURN[job.id][m === start + 1 ? 0 : 1]) {
            end = m;
            break;
          }
        }
        subs.push({ id: `S-${n++}`, business: `${pick(r, NAMES)} ${pick(r, TRADES[job.id])}`, town: pick(r, TOWNS), job: job.id, product: job.product, plan: "monthly", start, end });
      }
    }
  }
  return { subs, visitors: seedVisitors() };
}

/** Holdout test: half of checkout visitors are asked their job first and offered a one-time price for one-off jobs. */
function seedVisitors(): Visitor[] {
  const r = rng(29);
  const out: Visitor[] = [];
  const traffic: Record<JobId, number> = { "fill-a-date": 900, "be-found": 640, announce: 1100, "slow-days": 460 };
  for (const job of JOBS) {
    for (const arm of ["control", "job-first"] as const) {
      for (let i = 0; i < traffic[job.id]; i++) {
        const oneTime = arm === "job-first" && !job.recurringNeed;
        const buyRate = oneTime ? 0.17 : arm === "job-first" && job.recurringNeed ? 0.101 : 0.095;
        let revenue = 0;
        if (r() < buyRate) {
          if (oneTime) revenue = ONE_TIME_PRICE;
          else {
            const price = PRODUCTS[job.product].monthly;
            revenue = price;
            for (let m = 1; m < 3; m++) {
              if (r() < CHURN[job.id][m === 1 ? 0 : 1]) break;
              revenue += price;
            }
          }
        }
        out.push({ job: job.id, arm, revenue });
      }
    }
  }
  return out;
}
