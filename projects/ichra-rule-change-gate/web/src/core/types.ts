/** All money is in whole cents. */
export type PayType = "hourly" | "salary";
export type Market = "on" | "off";
export type Harbor = "poverty line" | "rate of pay";

export interface Plan {
  id: string;
  employer: string;
  className: string;
  start: string;
  selfAllowance: number;
  perDependent: number;
  agePricing: "flat" | "by age";
  pretaxPayroll: boolean;
}

export interface Person {
  id: string;
  planId: string;
  payType: PayType;
  /** Hourly rate, or salary for one month. */
  pay: number;
  age: number;
  dependents: number;
  /** Lowest cost silver plan, self-only, at this person's age and address. */
  silverPremium: number;
  market: Market;
  /** Monthly premium of the plan the person chose. */
  premium: number;
  /** Total allowance in the notice already sent, or null when none has gone out. */
  notice: number | null;
}

export interface Tables {
  ageCurve: number[];
}

export interface Quote {
  selfAllowance: number;
  allowance: number;
  requiredShare: number;
  affordable: boolean;
  harbor: Harbor | null;
  employerPays: number;
  deduction: number;
  deductionTax: "pre-tax" | "post-tax" | "none";
}

export type Outcome = { quote: Quote } | { error: string };

export type RuleId = "answer" | "affordable" | "share" | "lost" | "ratio" | "same-terms" | "notice" | "payroll-tax" | "money";

export interface Break {
  rule: RuleId;
  people: string[];
  message: string;
  /** Yearly employer payment at risk, in cents. */
  exposure: number;
  /** How far over the limit, in cents. Orders the list, worst first. */
  gap: number;
}

export type Area = "allowance" | "affordability" | "payroll";

export interface Scope {
  payType: PayType | "any";
  market: Market | "any";
  planYear: number | "any";
  agePricing: Plan["agePricing"] | "any";
  areas: Area[];
}

export interface OwnTest {
  name: string;
  person: Person;
  plan: Plan;
  expect: Partial<Quote>;
}

/** A rule that must hold for these exact people, kept from a failed replay. */
export interface KeptTest {
  name: string;
  rule: RuleId;
  people: Person[];
  plans: Plan[];
}

export interface Book {
  plans: Plan[];
  people: Person[];
}
