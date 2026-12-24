import { AGE_CURVE } from "./curve";
import type { Book, Person, Plan } from "./types";

function random(seed: number) {
  return () => {
    seed = (seed + 0x6d2b79f5) | 0;
    let t = Math.imul(seed ^ (seed >>> 15), 1 | seed);
    t = (t + Math.imul(t ^ (t >>> 7), 61 | t)) ^ t;
    return ((t ^ (t >>> 14)) >>> 0) / 4294967296;
  };
}

interface Seed {
  plan: Plan;
  size: number;
  payType: Person["payType"];
  pay: [number, number];
  ages: [number, number];
  /** Silver premium at age 21 where these people live. */
  silver21: number;
  noticed: boolean;
  fixedAges?: number[];
}

const terms = (id: string, employer: string, className: string, start: string, selfAllowance: number, agePricing: Plan["agePricing"] = "flat"): Plan => ({
  id, employer, className, start, selfAllowance, agePricing, perDependent: 100_00, pretaxPayroll: true,
});

const SEEDS: Seed[] = [
  { plan: terms("LK-H", "Larkspur Kitchens", "Hourly", "2026-07-01", 310_00), size: 62, payType: "hourly", pay: [13_00, 27_00], ages: [21, 61], silver21: 356_00, noticed: true },
  { plan: terms("LK-S", "Larkspur Kitchens", "Salaried", "2026-07-01", 330_00), size: 14, payType: "salary", pay: [3900_00, 7200_00], ages: [26, 60], silver21: 356_00, noticed: true },
  { plan: terms("QM-H", "Quillfen Machine Works", "Hourly", "2027-04-01", 290_00, "by age"), size: 44, payType: "hourly", pay: [19_00, 36_00], ages: [22, 62], silver21: 402_00, noticed: false, fixedAges: [19, 64, 64, 20] },
  { plan: terms("OF-H", "Ostrander Field Services", "Hourly", "2027-01-01", 340_00), size: 38, payType: "hourly", pay: [16_00, 31_00], ages: [21, 63], silver21: 371_00, noticed: true },
  { plan: terms("OF-S", "Ostrander Field Services", "Salaried", "2027-01-01", 340_00), size: 20, payType: "salary", pay: [3300_00, 6100_00], ages: [25, 63], silver21: 371_00, noticed: true },
  { plan: terms("WS-S", "Wrenlow Studio", "Salaried", "2027-01-01", 300_00), size: 18, payType: "salary", pay: [3400_00, 5900_00], ages: [23, 62], silver21: 419_00, noticed: true },
];

export function sampleBook(): Book {
  const next = random(4980);
  const between = ([low, high]: [number, number], step: number) => low + Math.floor((next() * (high - low + step)) / step) * step;
  const people: Person[] = [];
  for (const s of SEEDS)
    for (let i = 0; i < s.size; i++) {
      const age = s.fixedAges?.[i] ?? between(s.ages, 1);
      const pay = between(s.pay, s.payType === "hourly" ? 25 : 50_00);
      const dependents = next() < 0.6 ? 0 : 1 + Math.floor(next() * 3);
      const silverPremium = Math.round(s.silver21 * AGE_CURVE[age]);
      const premium = Math.round(silverPremium * (0.96 + next() * 0.4)) + dependents * Math.round(s.silver21 * AGE_CURVE[0]);
      const allowance = s.plan.selfAllowance + s.plan.perDependent * dependents;
      people.push({
        id: `${s.plan.id}-${String(i + 1).padStart(2, "0")}`, planId: s.plan.id, payType: s.payType, pay, age, dependents, silverPremium,
        market: next() < 0.45 ? "on" : "off", premium, notice: s.noticed ? allowance : null,
      });
    }
  return { plans: SEEDS.map((s) => s.plan), people };
}
