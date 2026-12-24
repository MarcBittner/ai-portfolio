import type { Harbor, Person, Plan, Quote, Tables } from "../core/types";

const PERCENT: Record<number, number> = { 2025: 0.0902, 2026: 0.0996 };
const POVERTY_LINE: Record<number, number> = { 2025: 15_060_00, 2026: 15_650_00 };
const LATEST = 2026;

const planYear = (plan: Plan) => Number(plan.start.slice(0, 4));

export function quoteMonth(person: Person, plan: Plan, tables: Tables): Quote {
  const year = planYear(plan);
  const percent = PERCENT[year] ?? PERCENT[LATEST];
  const povertyLine = POVERTY_LINE[year] ?? POVERTY_LINE[LATEST];

  const selfAllowance = plan.selfAllowance;
  const allowance = selfAllowance + plan.perDependent * person.dependents;

  const requiredShare = Math.max(0, person.silverPremium - selfAllowance);
  const incomes: [Harbor, number][] = [["poverty line", povertyLine / 12]];
  if (person.payType === "salary") incomes.push(["rate of pay", person.pay]);
  const passed = incomes.find(([, income]) => requiredShare <= Math.round(income * percent));

  const employerPays = allowance;
  const deduction = person.premium - allowance;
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
