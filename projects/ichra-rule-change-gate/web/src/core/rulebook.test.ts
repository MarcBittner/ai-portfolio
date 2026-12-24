import { describe, expect, it } from "vitest";
import { checkRows, harborLimit } from "./rulebook";
import type { Person, Plan, Quote } from "./types";

const plan: Plan = { id: "p", employer: "E", className: "Hourly", start: "2026-01-01", selfAllowance: 300_00, perDependent: 100_00, agePricing: "flat", pretaxPayroll: true };
const cook: Person = { id: "a", planId: "p", payType: "hourly", pay: 17_00, age: 45, dependents: 0, silverPremium: 562_00, market: "off", premium: 540_00, notice: null };
// $562.00 silver less $300.00 allowance leaves $262.00; $540.00 premium less $300.00 leaves $240.00.
const right: Quote = { selfAllowance: 300_00, allowance: 300_00, requiredShare: 262_00, affordable: false, harbor: null, employerPays: 300_00, deduction: 240_00, deductionTax: "pre-tax" };
const rules = (person: Person, quote: Quote, p = plan) => checkRows([{ person, plan: p, outcome: { quote } }]).map((b) => b.rule);

describe("affordability limits worked by hand", () => {
  it("uses 130 hours for an hourly employee: 15.00 x 130 x 9.96% = 194.22", () => {
    expect(harborLimit("rate of pay", { ...cook, pay: 15_00 }, plan)).toBe(194_22);
  });
  it("matches the published poverty line figures for three plan years", () => {
    const at = (start: string) => harborLimit("poverty line", cook, { ...plan, start });
    expect([at("2025-01-01"), at("2026-07-01"), at("2027-01-01")]).toEqual([113_20, 129_90, 135_93]);
  });
  it("uses the monthly salary as it is: 4,000.00 x 10.22% = 408.80", () => {
    expect(harborLimit("rate of pay", { ...cook, payType: "salary", pay: 4000_00 }, { ...plan, start: "2027-04-01" })).toBe(408_80);
  });
});

describe("affordable claims", () => {
  it("accepts a correct unaffordable answer", () => expect(rules(cook, right)).toEqual([]));
  it("rejects a false affordable claim, with the shortfall and the exposure", () => {
    // 17.00 x 130 x 9.96% = 220.12; 262.00 - 220.12 = 41.88 over.
    const [b] = checkRows([{ person: cook, plan, outcome: { quote: { ...right, affordable: true, harbor: "rate of pay" } } }]);
    expect(b.rule).toBe("affordable");
    expect(b.message).toContain("$220.12");
    expect(b.message).toContain("$41.88");
    expect(b.exposure).toBe(5010_00);
  });
  it("accepts a share exactly on the limit and rejects one cent more", () => {
    const at = { ...right, requiredShare: 220_12, affordable: true, harbor: "rate of pay" } as Quote;
    expect(rules({ ...cook, silverPremium: 520_12 }, at)).toEqual([]);
    expect(rules({ ...cook, silverPremium: 520_13 }, { ...at, requiredShare: 220_13 })).toEqual(["affordable"]);
  });
  it("puts no money at risk when only the named test is wrong", () => {
    // 7.25 x 130 x 9.96% = 93.87 fails, but the poverty line limit of 129.90 passes a 100.00 share.
    const person = { ...cook, pay: 7_25, silverPremium: 400_00 };
    const [b] = checkRows([{ person, plan, outcome: { quote: { ...right, requiredShare: 100_00, affordable: true, harbor: "rate of pay" } } }]);
    expect([b.rule, b.exposure]).toEqual(["affordable", 0]);
  });
  it("rejects taking away an answer of affordable while a safe harbor still passes", () => {
    // 100.00 share is under the 129.90 poverty line limit, and today's code said affordable.
    const person = { ...cook, silverPremium: 400_00 };
    const quote = { ...right, requiredShare: 100_00 };
    const [b] = checkRows([{ person, plan, outcome: { quote }, was: true }]);
    expect([b.rule, b.exposure, b.gap]).toEqual(["lost", 0, 29_90]);
    expect(checkRows([{ person, plan, outcome: { quote } }])).toEqual([]);
    expect(checkRows([{ person: cook, plan, outcome: { quote: right }, was: true }])).toEqual([]);
  });
  it("names a wrong required share as its own rule", () => {
    expect(rules(cook, { ...right, requiredShare: 162_00 })).toEqual(["share"]);
  });
  it("rejects a share worked out from the family allowance instead of the self-only one", () => {
    const parent = { ...cook, dependents: 2, premium: 900_00 };
    const quote: Quote = { ...right, allowance: 500_00, requiredShare: 62_00, affordable: true, harbor: "poverty line", employerPays: 500_00, deduction: 400_00 };
    expect(rules(parent, quote)).toEqual(["share"]);
  });
});

describe("class rules", () => {
  const row = (id: string, age: number, self: number, dependents = 0) => {
    const premium = 2000_00;
    const allowance = self + dependents * 100_00;
    const quote: Quote = { selfAllowance: self, allowance, requiredShare: 0, affordable: true, harbor: "poverty line", employerPays: allowance, deduction: premium - allowance, deductionTax: "pre-tax" };
    return { person: { ...cook, id, age, dependents, premium, silverPremium: self }, plan, outcome: { quote } };
  };
  it("rejects 960.00 at 64 against 301.12 at 19: three times the youngest is 903.36", () => {
    const [b] = checkRows([row("y", 19, 301_12), row("m", 40, 408_96), row("o", 64, 960_00)]);
    expect(b).toMatchObject({ rule: "ratio", people: ["y", "o"] });
    expect(b.message).toContain("$903.36");
  });
  it("accepts exactly three to one", () => expect(checkRows([row("y", 19, 320_00), row("o", 64, 960_00)])).toEqual([]));
  it("compares ages only inside one class", () => {
    const other = { ...plan, id: "q" };
    const old = row("o", 64, 960_00);
    expect(checkRows([row("y", 19, 301_12), { ...old, plan: other, person: { ...old.person, planId: "q" } }])).toEqual([]);
  });
  it("rejects two amounts for the same age and family size, but allows more for dependents", () => {
    expect(checkRows([row("a", 40, 300_00), row("b", 40, 310_00)]).map((b) => b.rule)).toEqual(["same-terms"]);
    expect(checkRows([row("a", 40, 300_00), row("b", 40, 300_00, 2)])).toEqual([]);
  });
});

describe("money and payroll", () => {
  it("rejects a pre-tax deduction for an on-Exchange plan", () => {
    expect(rules({ ...cook, market: "on" }, right)).toEqual(["payroll-tax"]);
    expect(rules({ ...cook, market: "on" }, { ...right, deductionTax: "post-tax" })).toEqual([]);
  });
  it("rejects paying more than the premium", () => {
    const quote: Quote = { ...right, employerPays: 300_00, deduction: -20_00 };
    expect(rules({ ...cook, premium: 280_00 }, quote)).toEqual(["money"]);
  });
  it("rejects an employer that pays less than the allowance covers", () => {
    expect(rules(cook, { ...right, employerPays: 0, deduction: 540_00 })).toEqual(["money"]);
  });
  it("rejects a split that does not add up, and fractions of a cent", () => {
    expect(rules(cook, { ...right, deduction: 239_00 })).toEqual(["money"]);
    expect(rules(cook, { ...right, employerPays: 299_99.5, deduction: 240_00.5 })).toEqual(["answer"]);
  });
  it("rejects an allowance that differs from the notice already sent", () => {
    expect(rules({ ...cook, notice: 325_00 }, right)).toEqual(["notice"]);
  });
  it("rejects missing, contradictory and failed answers", () => {
    expect(rules(cook, {} as Quote)).toEqual(["answer"]);
    expect(rules(cook, { ...right, affordable: true })).toEqual(["answer"]);
    expect(checkRows([{ person: cook, plan, outcome: { error: "boom" } }]).map((b) => b.rule)).toEqual(["answer"]);
  });
});
