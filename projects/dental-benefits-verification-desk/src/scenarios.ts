import type { Category } from "./x12.js";

export type Fault = "none" | "timeout-once" | "outage";

export type Scenario = {
  id: string;
  title: string;
  shows: string;
  patient: { pmsId: string; firstName: string; lastName: string; dob: string; memberId: string };
  payer: { id: string; name: string };
  procedure: { cdt: string; label: string; category: Category };
  fault: Fault;
  response: string[];
};

const plan = (over: { eb?: string; max?: number; remaining?: number; msg?: string[] } = {}) => [
  over.eb ?? "EB*1*IND*35",
  `EB*F*IND*35***23*${over.max ?? 1500}`,
  `EB*F*IND*35***29*${over.remaining ?? 1180}`,
  "EB*C*IND*35***23*50",
  "EB*C*IND*35***29*0",
  "EB*A*IND*41*****0",
  "EB*F*IND*41",
  "HSD*VS*2***23",
  "EB*A*IND*25*****.2",
  "EB*A*IND*36*****.5",
  ...(over.msg ?? []).map((m) => `MSG*${m}`),
];

const person = (n: number, firstName: string, lastName: string) => ({ pmsId: `PT-${n}`, firstName, lastName, dob: `19${60 + (n % 35)}-0${1 + (n % 8)}-1${n % 9}`, memberId: `W${8800000 + n * 137}` });

// Every patient, payer and plan here is invented.
export const SCENARIOS: Scenario[] = [
  { id: "clean", title: "Cleaning, plan answers cleanly", shows: "Verified and written to the practice system with no one touching it",
    patient: person(101, "Ana", "Rivera"), payer: { id: "NWD01", name: "NORTHWIND DENTAL" }, procedure: { cdt: "D1110", label: "Adult cleaning", category: "preventive" }, fault: "none", response: plan() },
  { id: "timeout", title: "Payer times out once", shows: "The queue retries with backoff, then finishes",
    patient: person(102, "Ben", "Okafor"), payer: { id: "CSC02", name: "CASCADE MUTUAL" }, procedure: { cdt: "D2391", label: "Posterior composite filling", category: "basic" }, fault: "timeout-once", response: plan({ remaining: 640 }) },
  { id: "missing-tooth", title: "Crown with a clause in free text", shows: "A missing tooth clause sits in an MSG note; a person decides",
    patient: person(103, "Chloe", "Haddad"), payer: { id: "BLH03", name: "BLUE HARBOR DENTAL" }, procedure: { cdt: "D2740", label: "Porcelain crown", category: "major" }, fault: "none",
    response: plan({ msg: ["MISSING TOOTH CLAUSE APPLIES TO TEETH EXTRACTED BEFORE EFFECTIVE DATE", "CROWNS REPLACED ONCE EVERY 5 YEARS"] }) },
  { id: "bad-math", title: "Payer sends numbers that cannot be true", shows: "Remaining benefit above the annual maximum: held, labelled payer data",
    patient: person(104, "Dana", "Lindqvist"), payer: { id: "PRC04", name: "PRAIRIE CARE" }, procedure: { cdt: "D1110", label: "Adult cleaning", category: "preventive" }, fault: "none", response: plan({ max: 1000, remaining: 1750 }) },
  { id: "member-id", title: "Member ID rejected", shows: "AAA 72 is not retried; the person sees what was sent",
    patient: person(105, "Eli", "Moreau"), payer: { id: "SMT05", name: "SUMMIT PLAN" }, procedure: { cdt: "D0274", label: "Four bitewing images", category: "preventive" }, fault: "none", response: ["AAA*N**72*C"] },
  { id: "terminated", title: "Coverage ended", shows: "Caught before the visit instead of as a denial weeks later",
    patient: person(106, "Fumi", "Tanaka"), payer: { id: "NWD01", name: "NORTHWIND DENTAL" }, procedure: { cdt: "D2740", label: "Porcelain crown", category: "major" }, fault: "none", response: ["EB*6*IND*35"] },
  { id: "outage", title: "Payer is down", shows: "Retries run out, the work goes to a person, one click sends it again",
    patient: person(107, "Gus", "Alvarez"), payer: { id: "CSC02", name: "CASCADE MUTUAL" }, procedure: { cdt: "D1110", label: "Adult cleaning", category: "preventive" }, fault: "outage", response: plan({ remaining: 1500 }) },
];

export const scenario = (id: string) => SCENARIOS.find((s) => s.id === id);
