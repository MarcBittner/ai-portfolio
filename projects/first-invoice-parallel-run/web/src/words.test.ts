import { describe, expect, it } from "vitest";
import { type Contract, priceUnits, type Rules, STANDARD } from "./engine";
import { loadFiles, SAMPLES } from "./files";
import { type Choices, diagnose, findRules, goLive } from "./search";
import { explain, fixLabel, goLiveFile, howMade, note } from "./words";

const s = SAMPLES.fernway;
const book = loadFiles(s.usage, s.contracts, s.november).book!;

it("asks one question per open point, then states the agreed list", () => {
  const found = findRules(book, STANDARD, {});
  const why = (a: string) => diagnose(book, found.rules, a).map((c) => explain(c, book.contracts.get(a)!));
  const asks = note(book, found, goLive(book, found, {}), {}, why);
  expect(asks.match(/^\d\. /gm)).toHaveLength(5);
  expect(asks).toContain("We priced your 24 old invoices again");
  expect(asks).toContain("Harrow Dental: our total is $6.70 higher. The old invoices use a discount of 15%. The contract file says 10%.");
  expect(asks).toContain("Ostrava Print: our total is $37.19 higher. We found no single reason.");

  const settled = findRules(book, STANDARD, { fee: "thirty" });
  const choices: Choices = {
    "Harrow Dental": { kind: "fix", fix: { discount: 1500 } }, "Pinecrest Tutors": { kind: "hold" },
    "Ostrava Print": { kind: "hold" }, "Lumen Courier": { kind: "ours", difference: -1224 },
  };
  const status = goLive(book, settled, choices);
  expect(note(book, settled, status, choices, why)).toContain("22 of your accounts can be billed");
  expect(goLiveFile("Fernway", settled.rules, status, choices)).toMatchObject({
    account_changes: { "Harrow Dental": { discount_pct: 15 } },
    accepted_differences_cents: { "Lumen Courier": -1224 },
    stay_on_old_system: ["Ostrava Print", "Pinecrest Tutors"],
  });
});

it("names the change on the button", () => {
  expect(fixLabel({ discount: 1500 })).toBe("Change discount to 15%");
  expect(fixLabel({ start: "2026-11-04" })).toBe("Change start to 4 November 2026");
});

describe("how one total is made", () => {
  const made = (units: number, over: Partial<Contract>, over2: Partial<Rules>) => {
    const c: Contract = {
      account: "A", start: "2026-01-01", fee: 30000, discount: 0, minimum: 0,
      tiers: [{ upTo: 100_000, price: 900_000 }, { upTo: null, price: 720_000 }], ...over,
    };
    const r = { ...STANDARD, ...over2 };
    return howMade(priceUnits(c, units, "2026-10", r)!, c, r);
  };

  it("shows a volume price and the discount in force", () => {
    // 192 x 0.72 = 138.24, less 15% = 117.504
    expect(made(192_000, { discount: 1500 }, { tiers: "volume" })).toEqual([
      "192,000 billable units at $0.72 per 1,000 = $138.24. Less the 15% discount. Usage charge $117.50.",
      "Platform fee $300.00 (full month). Total $417.50.",
    ]);
  });

  it("shows each band, and the minimum on the side of the discount the rule puts it", () => {
    expect(made(120_000, {}, {})[0]).toBe("100,000 billable units at $0.90 + 20,000 at $0.72 per 1,000 = $104.40. Usage charge $104.40.");
    const small = { discount: 2000, minimum: 12000 };
    expect(made(10_000, small, { minimum: "before" })[0]).toBe("10,000 billable units at $0.90 per 1,000 = $9.00. Raised to the minimum of $120.00. Less the 20% discount. Usage charge $96.00.");
    expect(made(10_000, small, { minimum: "after" })[0]).toBe("10,000 billable units at $0.90 per 1,000 = $9.00. Less the 20% discount. Raised to the minimum of $120.00. Usage charge $120.00.");
  });

  it("does not round a small price away, and says when the discount is in the fee", () => {
    expect(made(1000, { tiers: [{ upTo: null, price: 4500 }], discount: 1000 }, { discount: "all" })).toEqual([
      "1,000 billable units at $0.0045 per 1,000 = $0.00. Less the 10% discount. Usage charge $0.00.",
      "Platform fee $270.00 (full month, less the 10% discount). Total $270.00.",
    ]);
  });
});
