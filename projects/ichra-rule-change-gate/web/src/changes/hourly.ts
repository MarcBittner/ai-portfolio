import type { Harbor, Person, Plan, Quote, Tables } from "../core/types";

const PERCENT: Record<number, number> = { 2025: 0.0902, 2026: 0.0996 };
const POVERTY_LINE: Record<number, number> = { 2025: 15_060_00, 2026: 15_650_00 };
const LATEST = 2026;
const HOURS_PER_MONTH = (40 * 52) / 12;

export function quoteMonth(person: Person, plan: Plan, tables: Tables): Quote {
  const year = Number(plan.start.slice(0, 4));
  const percent = PERCENT[year] ?? PERCENT[LATEST];
  const povertyLine = POVERTY_LINE[year] ?? POVERTY_LINE[LATEST];

  const selfAllowance = plan.selfAllowance;
  const allowance = selfAllowance + plan.perDependent * person.dependents;

  const requiredShare = Math.max(0, person.silverPremium - selfAllowance);
  const incomes: [Harbor, number][] = [["poverty line", povertyLine / 12]];
  if (person.payType === "salary") incomes.push(["rate of pay", person.pay]);
  if (person.payType === "hourly") incomes.push(["rate of pay", person.pay * HOURS_PER_MONTH]);
  const passed = incomes.find(([, income]) => requiredShare <= Math.round(income * percent));

  const employerPays = Math.min(allowance, person.premium);
  const deduction = person.premium - employerPays;
  const pretax = plan.pretaxPayroll && person.market === "off";

  return {
    selfAllowance,
    allowance,
    requiredShare,
    affordable: passed !== undefined,
    harbor: passed ? passed[0] : null,
    employerPays,
    deduction,
    deductionTax: deduction === 0 ? "none" : pretax ? "pre-tax" : "post-tax",
  };
}
