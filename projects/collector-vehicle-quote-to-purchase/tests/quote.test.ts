import { computeQuote, validateQuoteInput, type QuoteInput } from "@/lib/quote";
import { GUIDED_QUOTE_INPUT } from "@/lib/cases";

describe("quote engine", () => {
  it("computes the guided 1994 Porsche 911 quote exactly", () => {
    const q = computeQuote(GUIDED_QUOTE_INPUT);
    expect(q.vehicleLabel).toBe("1994 Porsche 911 Carrera");
    expect(q.annualPremium).toBe(646.91);
    expect(q.policyFee).toBe(25);
    expect(q.totalDue).toBe(671.91);
    expect(q.quoteId).toMatch(/^Q-[0-9A-F]{8}$/);
    expect(q.steps[0]).toMatchObject({ rule: "BASE-RATE", multiplier: 1, amount: 608 });
    expect(q.steps.map((s) => s.rule)).toContain("MILEAGE");
  });

  it("is deterministic and changes the id when an input changes", () => {
    const a = computeQuote(GUIDED_QUOTE_INPUT);
    const b = computeQuote({ ...GUIDED_QUOTE_INPUT });
    const c = computeQuote({ ...GUIDED_QUOTE_INPUT, agreedValue: 96000 });
    expect(a).toEqual(b);
    expect(a.quoteId).not.toBe(c.quoteId);
    expect(c.annualPremium).toBeGreaterThan(a.annualPremium);
  });

  it("charges more for tickets, no prior insurance, young drivers and high mileage", () => {
    const base = computeQuote(GUIDED_QUOTE_INPUT).annualPremium;
    expect(computeQuote({ ...GUIDED_QUOTE_INPUT, cleanRecord: false }).annualPremium).toBeGreaterThan(base);
    expect(computeQuote({ ...GUIDED_QUOTE_INPUT, priorInsurance: false }).annualPremium).toBeGreaterThan(base);
    expect(computeQuote({ ...GUIDED_QUOTE_INPUT, driverAge: 21 }).annualPremium).toBeGreaterThan(base);
    expect(computeQuote({ ...GUIDED_QUOTE_INPUT, annualMiles: 8000 }).annualPremium).toBeGreaterThan(base);
    expect(computeQuote({ ...GUIDED_QUOTE_INPUT, garaged: false }).annualPremium).toBeGreaterThan(base);
  });

  it("applies the minimum premium floor", () => {
    const cheap: QuoteInput = {
      ...GUIDED_QUOTE_INPUT,
      vehicleId: "1957-bel-air",
      agreedValue: 1000,
      annualMiles: 500,
      deductible: 2500,
    };
    const q = computeQuote(cheap);
    expect(q.annualPremium).toBe(150);
    expect(q.steps[q.steps.length - 1].rule).toBe("MIN-PREMIUM");
  });

  it("validates inputs and reports field errors", () => {
    const bad = validateQuoteInput({ vehicleId: "not-a-car", agreedValue: 5, annualMiles: -1, driverAge: 10, yearsLicensed: 0, garaged: true, cleanRecord: true, priorInsurance: true, liability: "1/2", deductible: 3 });
    expect(bad.input).toBeUndefined();
    expect(bad.errors.length).toBeGreaterThanOrEqual(6);
    const ok = validateQuoteInput({ ...GUIDED_QUOTE_INPUT });
    expect(ok.errors).toEqual([]);
    expect(ok.input).toEqual(GUIDED_QUOTE_INPUT);
  });
});
