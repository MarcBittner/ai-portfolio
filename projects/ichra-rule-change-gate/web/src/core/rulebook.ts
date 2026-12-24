import type { Break, Harbor, Outcome, Person, Plan, Quote, RuleId } from "./types";

export interface Row {
  person: Person;
  plan: Plan;
  outcome: Outcome;
  /** Today's code called the offer affordable. */
  was?: boolean;
}

/** Typed in from the published figures and never shared with the quoting code, so one wrong table cannot hide in both. */
export const YEARS: Record<number, { percentTimes100: number; povertyLine: number; penalty: number }> = {
  2025: { percentTimes100: 902, povertyLine: 15_060_00, penalty: 4_350_00 },
  2026: { percentTimes100: 996, povertyLine: 15_650_00, penalty: 5_010_00 },
  2027: { percentTimes100: 1022, povertyLine: 15_960_00, penalty: 5_670_00 },
};
const HOURS = 130;
const HARBORS: Harbor[] = ["poverty line", "rate of pay"];

export const RULES: Record<RuleId, { name: string; source: string; headline: (n: string) => string }> = {
  answer: { name: "Every person gets a complete answer", source: "Gate rule", headline: (n) => `${n} would get no usable quote.` },
  affordable: {
    name: "Affordable means affordable",
    source: "26 CFR 1.36B-2(c)(5); safe harbors in 26 CFR 54.4980H-5(e)",
    headline: (n) => `${n} would be told their offer is affordable when it fails the test.`,
  },
  share: {
    name: "Their share is the silver plan less the self-only allowance",
    source: "26 CFR 1.36B-2(c)(5)",
    headline: (n) => `${n} would have the wrong share of the silver plan.`,
  },
  lost: {
    name: "Nobody loses an affordable answer a safe harbor still supports",
    source: "Gate rule; safe harbors in 26 CFR 54.4980H-5(e)",
    headline: (n) => `${n} would lose an affordable offer that still passes a safe harbor.`,
  },
  ratio: {
    name: "Oldest gets at most three times the youngest",
    source: "26 CFR 54.9802-4(c)(3)",
    headline: (n) => `${n} would sit in a class that breaks the 3 to 1 age limit.`,
  },
  "same-terms": {
    name: "Same age and family, same allowance",
    source: "26 CFR 54.9802-4(c)(3)",
    headline: (n) => `${n} would get different allowances on the same terms.`,
  },
  notice: {
    name: "Allowance matches the notice already sent",
    source: "26 CFR 54.9802-4(c)(6)",
    headline: (n) => `${n} would get an allowance that differs from their notice.`,
  },
  "payroll-tax": {
    name: "No pre-tax deduction for an on-Exchange plan",
    source: "26 USC 125(f)(3)",
    headline: (n) => `${n} would have the wrong payroll tax treatment.`,
  },
  money: {
    name: "Employer pays up to the allowance, payroll pays the rest",
    source: "Gate rule; reimbursement is capped at the premium",
    headline: (n) => `${n} would have their premium split wrongly between employer and payroll.`,
  },
};

export const dollars = (cents: number) =>
  (cents < 0 ? "-$" : "$") + (Math.abs(cents) / 100).toLocaleString("en-US", { minimumFractionDigits: 2, maximumFractionDigits: 2 });

export const planYear = (plan: Plan) => Number(plan.start.slice(0, 4));

/** The most a person may be left to pay each month under one safe harbor. */
export function harborLimit(harbor: Harbor, person: Person, plan: Plan): number {
  const y = YEARS[planYear(plan)];
  if (harbor === "poverty line") return Math.round((y.povertyLine * y.percentTimes100) / 120_000);
  const monthly = person.payType === "hourly" ? person.pay * HOURS : person.pay;
  return Math.round((monthly * y.percentTimes100) / 10_000);
}

function answerProblem(q: Quote): string {
  if (!q || typeof q !== "object") return "The code returned nothing.";
  for (const k of ["selfAllowance", "allowance", "requiredShare", "employerPays", "deduction"] as const)
    if (!Number.isInteger(q[k])) return `${k} is ${String(q[k])}, not a whole number of cents.`;
  if (typeof q.affordable !== "boolean") return "affordable is not true or false.";
  if (q.harbor !== null && !HARBORS.includes(q.harbor)) return `harbor is ${String(q.harbor)}, which is not a known test.`;
  if (q.affordable !== (q.harbor !== null)) return "affordable and harbor contradict each other.";
  if (!["pre-tax", "post-tax", "none"].includes(q.deductionTax)) return `deductionTax is ${String(q.deductionTax)}.`;
  if (q.selfAllowance < 0 || q.allowance < 0) return "The allowance is negative.";
  return "";
}

function checkPerson(person: Person, plan: Plan, q: Quote, was = false): Break[] {
  const out: Break[] = [];
  const add = (rule: RuleId, message: string, exposure = 0, gap = 0) => out.push({ rule, people: [person.id], message, exposure, gap });

  const share = Math.max(0, person.silverPremium - q.selfAllowance);
  if (q.requiredShare !== share)
    add("share", `The share used is ${dollars(q.requiredShare)}. The silver plan at ${dollars(person.silverPremium)} less the self-only allowance of ${dollars(q.selfAllowance)} leaves ${dollars(share)}.`);
  else if (q.harbor) {
    const limit = harborLimit(q.harbor, person, plan);
    if (share > limit) {
      const passes = HARBORS.some((h) => share <= harborLimit(h, person, plan));
      const basis = q.harbor === "rate of pay" && person.payType === "hourly" ? `${dollars(person.pay)} an hour for ${HOURS} hours` : q.harbor;
      add(
        "affordable",
        `Told affordable by ${q.harbor}. Their share is ${dollars(share)}, the limit on ${basis} is ${dollars(limit)}: ${dollars(share - limit)} over.` +
          (passes ? " Another safe harbor does pass, so the answer is right for the wrong reason." : ""),
        passes ? 0 : YEARS[planYear(plan)].penalty,
        share - limit,
      );
    }
  } else if (was) {
    const harbor = HARBORS.find((h) => share <= harborLimit(h, person, plan));
    if (harbor) {
      const limit = harborLimit(harbor, person, plan);
      add(
        "lost",
        `Today they are told the offer is affordable. Now they are told it is not, yet their share of ${dollars(share)} is within the ${harbor} limit of ${dollars(limit)}.`,
        0,
        limit - share,
      );
    }
  }

  if (person.notice !== null && q.allowance !== person.notice)
    add("notice", `The notice says ${dollars(person.notice)}, the quote says ${dollars(q.allowance)}.`);

  if (q.employerPays !== Math.min(q.allowance, person.premium) || q.deduction < 0 || q.employerPays + q.deduction !== person.premium)
    add("money", `Premium ${dollars(person.premium)}, allowance ${dollars(q.allowance)}. The employer pays ${dollars(q.employerPays)} and payroll takes ${dollars(q.deduction)}.`);
  else {
    const allowed = q.deduction === 0 ? "none" : plan.pretaxPayroll && person.market === "off" ? "pre-tax" : "post-tax";
    if (q.deductionTax !== allowed)
      add("payroll-tax", `The deduction is marked ${q.deductionTax}. For an ${person.market}-Exchange plan at this employer it must be ${allowed}.`);
  }
  return out;
}

function checkClass(rows: { person: Person; quote: Quote }[]): Break[] {
  const out: Break[] = [];
  const ages = rows.map((r) => r.person.age);
  const young = Math.min(...ages);
  const old = Math.max(...ages);
  const youngest = rows.filter((r) => r.person.age === young);
  const oldest = rows.filter((r) => r.person.age === old);
  const low = Math.min(...youngest.map((r) => r.quote.selfAllowance));
  const high = Math.max(...oldest.map((r) => r.quote.selfAllowance));
  if (old > young && high > 3 * low)
    out.push({
      rule: "ratio",
      people: [...youngest, ...oldest].map((r) => r.person.id),
      message: `Age ${old} gets ${dollars(high)}, age ${young} gets ${dollars(low)}. Three times the youngest is ${dollars(3 * low)}.`,
      exposure: 0,
      gap: high - 3 * low,
    });

  const alike = new Map<string, typeof rows>();
  for (const r of rows) {
    const key = `${r.person.age}/${r.person.dependents}`;
    alike.set(key, [...(alike.get(key) ?? []), r]);
  }
  for (const group of alike.values()) {
    const amounts = [...new Set(group.map((r) => r.quote.allowance))];
    if (amounts.length > 1)
      out.push({
        rule: "same-terms",
        people: group.map((r) => r.person.id),
        message: `Age ${group[0].person.age} with ${group[0].person.dependents} dependents gets ${amounts.map(dollars).join(" and ")} in one class.`,
        exposure: 0,
        gap: 0,
      });
  }
  return out;
}

export function checkRows(rows: Row[]): Break[] {
  const out: Break[] = [];
  const classes = new Map<string, { person: Person; quote: Quote }[]>();
  for (const { person, plan, outcome, was } of rows) {
    const problem = "error" in outcome ? `The code stopped: ${outcome.error}` : answerProblem(outcome.quote);
    if (problem || "error" in outcome) {
      out.push({ rule: "answer", people: [person.id], message: problem, exposure: 0, gap: 0 });
      continue;
    }
    out.push(...checkPerson(person, plan, outcome.quote, was));
    const members = classes.get(plan.id);
    if (members) members.push({ person, quote: outcome.quote });
    else classes.set(plan.id, [{ person, quote: outcome.quote }]);
  }
  for (const members of classes.values()) out.push(...checkClass(members));
  return out;
}
