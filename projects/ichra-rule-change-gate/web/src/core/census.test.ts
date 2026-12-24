import { describe, expect, it } from "vitest";
import { sampleBook } from "./book";
import { parseCensus, writeCensus } from "./census";

const head = "id,employer,class,plan_start,self_allowance,per_dependent,age_pricing,pretax_payroll,pay_type,pay,age,dependents,silver_premium,market,premium,notice";
const row = "a1,Test Co,Hourly,2026-01-01,300,100,flat,yes,hourly,17.00,45,0,562.00,off,540,";
const errors = (text: string) => {
  const r = parseCensus(text);
  return "errors" in r ? r.errors.join("\n") : "";
};

describe("census text", () => {
  it("reads back what it wrote", () => expect(parseCensus(writeCensus(sampleBook()))).toEqual({ book: sampleBook() }));
  it("reads money, quotes, a byte order mark and Windows line ends", () => {
    const r = parseCensus(`\uFEFF${head}\r\n${row.replace("Test Co", '"Test, Co"').replace("17.00", '"$1,017.05"')}\r\n`);
    if ("errors" in r) throw new Error(r.errors.join());
    expect(r.book.plans[0].employer).toBe("Test, Co");
    expect(r.book.people[0]).toMatchObject({ pay: 1017_05, silverPremium: 562_00, notice: null });
  });
  it("names the line and the column of a bad value", () => {
    expect(errors(`${head}\n${row.replace("17.00", "seventeen")}`)).toBe('Line 2, pay: "seventeen" is not an amount');
    expect(errors(`${head}\n${row.replace("2026-01-01", "2031-01-01")}`)).toContain("Line 2, plan_start");
    expect(errors(`${head}\n${row.replace(",45,", ",450,")}`)).toContain("Line 2, age");
    expect(errors(`${head}\n${row.replace("off", "maybe")}`)).toContain("Line 2, market");
  });
  it("refuses a repeated id and one class with two sets of terms", () => {
    expect(errors(`${head}\n${row}\n${row}`)).toContain("Line 3, id");
    expect(errors(`${head}\n${row}\n${row.replace("a1", "a2").replace(",300,", ",350,")}`)).toContain("Line 3, self_allowance");
  });
  it("refuses empty text and missing columns", () => {
    expect(errors("")).toContain("no people");
    expect(errors("id,pay\na,1")).toContain("Missing column");
  });
});
