import { createHash } from "node:crypto";
import { BASE_RATE_BPS, findVehicle } from "./vehicles";

export const LIABILITY_LIMITS = ["50/100", "100/300", "250/500"] as const;
export type LiabilityLimit = (typeof LIABILITY_LIMITS)[number];

export const DEDUCTIBLES = [250, 500, 1000, 2500] as const;
export type Deductible = (typeof DEDUCTIBLES)[number];

export type QuoteInput = {
  vehicleId: string;
  agreedValue: number;
  annualMiles: number;
  garaged: boolean;
  driverAge: number;
  yearsLicensed: number;
  cleanRecord: boolean;
  priorInsurance: boolean;
  liability: LiabilityLimit;
  deductible: Deductible;
};

export type PremiumStep = {
  rule: string;
  label: string;
  multiplier: number; // 1.0 = no change
  amount: number; // running annual premium after this step, dollars
};

export type Quote = {
  quoteId: string;
  vehicleId: string;
  vehicleLabel: string;
  agreedValue: number;
  annualPremium: number;
  policyFee: number;
  totalDue: number;
  currency: "USD";
  steps: PremiumStep[];
};

// Money is kept in integer cents; multipliers are per-mille integers (1000 = 1.00).
const MIN_PREMIUM_CENTS = 15000;
const POLICY_FEE_CENTS = 2500;

function applyMultiplier(cents: number, perMille: number): number {
  return Math.floor((cents * perMille + 500) / 1000);
}

const mileageTier = (miles: number): { label: string; perMille: number } => {
  if (miles <= 2500) return { label: "2,500 miles a year or fewer", perMille: 1000 };
  if (miles <= 5000) return { label: "2,501-5,000 miles a year", perMille: 1120 };
  if (miles <= 7500) return { label: "5,001-7,500 miles a year", perMille: 1250 };
  return { label: "over 7,500 miles a year", perMille: 1450 };
};

const liabilityFactor = (limit: LiabilityLimit): number =>
  limit === "50/100" ? 1000 : limit === "100/300" ? 1120 : 1280;

const deductibleFactor = (deductible: Deductible): number =>
  deductible === 250 ? 1100 : deductible === 500 ? 1000 : deductible === 1000 ? 900 : 800;

export function validateQuoteInput(raw: unknown): { input?: QuoteInput; errors: string[] } {
  const errors: string[] = [];
  const o = (raw ?? {}) as Record<string, unknown>;
  const vehicle = typeof o.vehicleId === "string" ? findVehicle(o.vehicleId) : undefined;
  if (!vehicle) errors.push("vehicleId: choose a vehicle from the catalog");
  const num = (key: string): number | null => (typeof o[key] === "number" && Number.isFinite(o[key]) ? (o[key] as number) : null);
  const agreedValue = num("agreedValue");
  if (agreedValue === null || agreedValue < 1000 || agreedValue > 500000) errors.push("agreedValue: between 1,000 and 500,000 dollars");
  const annualMiles = num("annualMiles");
  if (annualMiles === null || annualMiles < 0 || annualMiles > 25000 || !Number.isInteger(annualMiles)) {
    errors.push("annualMiles: a whole number between 0 and 25,000");
  }
  const driverAge = num("driverAge");
  if (driverAge === null || driverAge < 16 || driverAge > 100) errors.push("driverAge: between 16 and 100");
  const yearsLicensed = num("yearsLicensed");
  if (yearsLicensed === null || yearsLicensed < 0 || yearsLicensed > 80) errors.push("yearsLicensed: between 0 and 80");
  if (typeof o.garaged !== "boolean") errors.push("garaged: true or false");
  if (typeof o.cleanRecord !== "boolean") errors.push("cleanRecord: true or false");
  if (typeof o.priorInsurance !== "boolean") errors.push("priorInsurance: true or false");
  if (!LIABILITY_LIMITS.includes(o.liability as LiabilityLimit)) errors.push(`liability: one of ${LIABILITY_LIMITS.join(", ")}`);
  if (!DEDUCTIBLES.includes(o.deductible as Deductible)) errors.push(`deductible: one of ${DEDUCTIBLES.join(", ")}`);
  if (errors.length) return { errors };
  return {
    errors: [],
    input: {
      vehicleId: o.vehicleId as string,
      agreedValue: agreedValue as number,
      annualMiles: annualMiles as number,
      garaged: o.garaged as boolean,
      driverAge: driverAge as number,
      yearsLicensed: yearsLicensed as number,
      cleanRecord: o.cleanRecord as boolean,
      priorInsurance: o.priorInsurance as boolean,
      liability: o.liability as LiabilityLimit,
      deductible: o.deductible as Deductible,
    },
  };
}

export function computeQuote(input: QuoteInput): Quote {
  const vehicle = findVehicle(input.vehicleId);
  if (!vehicle) throw new Error(`unknown vehicle ${input.vehicleId}`);
  const valueCents = Math.round(input.agreedValue * 100);
  const bps = BASE_RATE_BPS[vehicle.vehicleClass];
  const baseCents = Math.floor((valueCents * bps + 5000) / 10000);

  const steps: PremiumStep[] = [];
  let cents = baseCents;
  const step = (rule: string, label: string, perMille: number) => {
    cents = applyMultiplier(cents, perMille);
    steps.push({ rule, label, multiplier: perMille / 1000, amount: cents / 100 });
  };

  steps.push({ rule: "BASE-RATE", label: `${bps / 100}% of agreed value by vehicle class (${vehicle.vehicleClass})`, multiplier: 1, amount: cents / 100 });
  const mile = mileageTier(input.annualMiles);
  step("MILEAGE", `Annual mileage: ${mile.label}`, mile.perMille);
  step("GARAGING", input.garaged ? "Garaged at a private residence" : "Not garaged at a private residence", input.garaged ? 950 : 1100);
  const ageFactor = input.driverAge < 25 ? 1350 : input.driverAge >= 65 ? 1080 : 1000;
  step("DRIVER-AGE", `Driver age ${input.driverAge}`, ageFactor);
  step("EXPERIENCE", `${input.yearsLicensed} years licensed`, input.yearsLicensed < 3 ? 1200 : 1000);
  step("RECORD", input.cleanRecord ? "Clean driving record" : "At-fault accident or ticket on record", input.cleanRecord ? 1000 : 1250);
  step("PRIOR", input.priorInsurance ? "Continuous prior insurance" : "No prior insurance", input.priorInsurance ? 1000 : 1100);
  step("LIABILITY", `Liability limits ${input.liability}`, liabilityFactor(input.liability));
  step("DEDUCTIBLE", `Deductible ${input.deductible} dollars`, deductibleFactor(input.deductible));

  if (cents < MIN_PREMIUM_CENTS) {
    cents = MIN_PREMIUM_CENTS;
    steps.push({ rule: "MIN-PREMIUM", label: "Minimum annual premium floor", multiplier: 1, amount: cents / 100 });
  }

  const canonical = JSON.stringify([
    input.vehicleId, input.agreedValue, input.annualMiles, input.garaged, input.driverAge,
    input.yearsLicensed, input.cleanRecord, input.priorInsurance, input.liability, input.deductible,
  ]);
  const quoteId = "Q-" + createHash("sha256").update(canonical).digest("hex").slice(0, 8).toUpperCase();

  return {
    quoteId,
    vehicleId: vehicle.id,
    vehicleLabel: vehicle.label,
    agreedValue: input.agreedValue,
    annualPremium: cents / 100,
    policyFee: POLICY_FEE_CENTS / 100,
    totalDue: (cents + POLICY_FEE_CENTS) / 100,
    currency: "USD",
    steps,
  };
}
