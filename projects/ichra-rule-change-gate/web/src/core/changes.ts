import CURRENT from "../changes/current.ts?raw";
import byAge from "../changes/by-age.ts?raw";
import hourly from "../changes/hourly.ts?raw";
import percent2027 from "../changes/percent-2027.ts?raw";
import tidy from "../changes/tidy.ts?raw";
import { NOTHING } from "./gate";
import type { OwnTest, Person, Plan, Quote, Scope } from "./types";

export { CURRENT };

export interface Change {
  id: string;
  title: string;
  says: string;
  code: string;
  scope: Scope;
  tests: OwnTest[];
}

const plan = (over: Partial<Plan> = {}): Plan => ({
  id: "test", employer: "Test", className: "Test", start: "2026-01-01", selfAllowance: 300_00, perDependent: 100_00, agePricing: "flat", pretaxPayroll: true, ...over,
});
const person = (over: Partial<Person>): Person => ({
  id: "test", planId: "test", payType: "hourly", pay: 24_00, age: 40, dependents: 0, silverPremium: 520_00, market: "off", premium: 540_00, notice: null, ...over,
});
const test = (name: string, who: Partial<Person>, expect: Partial<Quote>, terms: Partial<Plan> = {}): OwnTest => ({ name, person: person(who), plan: plan(terms), expect });

export const CHANGES: Change[] = [
  {
    id: "hourly",
    title: "Rate of pay test for hourly",
    says: "Adds the rate of pay safe harbor for hourly employees. Until now they could only pass on the poverty line.",
    code: hourly,
    scope: { ...NOTHING, payType: "hourly", areas: ["affordability"] },
    tests: [
      test("hourly at $24.00 passes on rate of pay", {}, { affordable: true, harbor: "rate of pay" }),
      test("hourly at $12.00 with a large share fails", { pay: 12_00, silverPremium: 700_00 }, { affordable: false, harbor: null }),
      test("small share still passes on the poverty line", { pay: 12_00, silverPremium: 400_00 }, { affordable: true, harbor: "poverty line" }),
      test("salaried staff are unchanged", { payType: "salary", pay: 4000_00 }, { affordable: true, harbor: "rate of pay" }),
      test("payroll split is unchanged", {}, { employerPays: 300_00, deduction: 240_00, deductionTax: "pre-tax" }),
    ],
  },
  {
    id: "by-age",
    title: "Allowance follows the age curve",
    says: "Classes signed on age-based terms get the class amount times the federal age curve. Flat classes stay as they are.",
    code: byAge,
    scope: { ...NOTHING, agePricing: "by age", areas: ["allowance", "affordability", "payroll"] },
    tests: [
      test("age 21 gets the class amount", { age: 21 }, { selfAllowance: 300_00 }, { agePricing: "by age" }),
      test("age 40 gets 1.278 times the class amount", { age: 40 }, { selfAllowance: 383_40 }, { agePricing: "by age" }),
      test("age 64 gets three times the class amount", { age: 64, premium: 1500_00 }, { selfAllowance: 900_00 }, { agePricing: "by age" }),
      test("flat classes ignore age", { age: 64 }, { selfAllowance: 300_00 }),
    ],
  },
  {
    id: "tidy",
    title: "Tidy the payroll split",
    says: "Refactor only. Moves the plan year into a helper and simplifies the split. No quote should change.",
    code: tidy,
    scope: NOTHING,
    tests: [
      test("premium is split between employer and payroll", {}, { employerPays: 300_00, deduction: 240_00 }),
      test("dependents raise the allowance", { dependents: 2, premium: 900_00 }, { allowance: 500_00, deduction: 400_00 }),
      test("on-Exchange deduction is post-tax", { market: "on" }, { deductionTax: "post-tax" }),
    ],
  },
  {
    id: "percent-2027",
    title: "2027 percentage and poverty line",
    says: "Plan years that begin in 2027 use 10.22 percent and the 2026 poverty line. Earlier plan years keep their own figures.",
    code: percent2027,
    scope: { ...NOTHING, planYear: 2027, areas: ["affordability"] },
    tests: [
      test("a 2027 plan allows $135.93 on the poverty line", { pay: 9_00, silverPremium: 435_92 }, { affordable: true }, { start: "2027-01-01" }),
      test("a 2026 plan still allows $129.90", { pay: 9_00, silverPremium: 435_92 }, { affordable: false }, { start: "2026-07-01" }),
    ],
  },
];
