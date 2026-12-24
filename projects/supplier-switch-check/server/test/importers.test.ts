import { join } from "node:path";
import { describe, expect, it } from "vitest";
import { cents, epochDate, writtenDate } from "../importers/fields.js";
import { importEntry, pairFiles, rawRecords, splitFile } from "../importers/index.js";
import { ALL_RULES, DRAFT_RULES, NotRecognised, type Entry } from "../importers/types.js";
import { ROOT } from "../paths.js";
import { readRates, samplePeople } from "../sample/generate.js";

const DAY = 86_400;
const DEC_10 = Date.UTC(2025, 11, 10) / 1000;
const current = (transactions: unknown[]): Entry => ({
  person: "A", format: "mastercard-open-finance-us", fetched_at: "2026-12-15",
  payload: { accounts: [{ id: "1", type: "checking", name: "Checking", accountNumberDisplay: "1111", balance: 10 }], transactions },
});
const tx = (id: number, amount: unknown, more: object = {}) => ({ id, amount, accountId: "1", customerId: "9", status: "active", description: "SHOP", postedDate: DEC_10, ...more });
const next = (transactions: object[]): Entry => ({
  person: "A", format: "fdx", fetched_at: "2026-12-15",
  payload: {
    accounts: [{ depositAccount: { accountId: "d", accountType: "CHECKING", balanceType: "ASSET" } }],
    transactions: transactions.map((t) => ({ depositTransaction: { accountId: "d", status: "POSTED", transactionType: "POSDEBIT", description: "COFFEE BAR", amount: -4.5, ...t } })),
  },
});
const coffee = (transactionId: string, day: string, status = "POSTED") => ({ transactionId, status, postedTimestamp: `${day}T00:00:00Z` });

describe("money and dates", () => {
  it("reads whole cents from the digits", () => {
    expect([-200, 51.74, 0.1, "1234567.89", -0.29, 1.1].map(cents)).toEqual([-20000, 5174, 10, 123456789, -29, 110]);
    expect([1.005, "1,000", "", null, NaN, 1e21, "12e3"].map(cents)).toEqual([null, null, null, null, null, null, null]);
  });
  it("keeps the calendar date in every time zone", () => {
    const before = process.env.TZ;
    for (const zone of ["America/Los_Angeles", "UTC", "Asia/Tokyo"]) {
      process.env.TZ = zone;
      expect(epochDate(DEC_10)).toBe("2025-12-10");
      expect(writtenDate("2025-12-10T00:00:00Z")).toBe("2025-12-10");
      expect(writtenDate("2025-12-10T21:30:00-05:00")).toBe("2025-12-10");
    }
    process.env.TZ = before;
    expect([writtenDate("2026-02-30"), writtenDate("12/10/2025"), epochDate("2025-12-10"), epochDate(DEC_10 * 1000)]).toEqual([null, null, null, null]);
  });
});

describe("every record ends in one of four places", () => {
  it("gives a shadow, a repeated and an unreadable record their reason", () => {
    const r = importEntry(current([tx(1, -5), tx(2, -5, { status: "shadow" }), tx(1, -5), tx(3, "five"), tx(4, -5, { status: "odd" }), tx(5, -5, { accountId: "7" }), "x", tx(6, 0)]), ALL_RULES);
    expect(r.counts).toEqual({ used: 1, joined: 0, dropped: 3, not_understood: 4 });
    expect(r.fates.find((f) => f.ref === 1)!.reason).toMatch(/no longer reports/);
    expect(r.fates.filter((f) => f.outcome !== "used").every((f) => f.reason)).toBe(true);
  });
  it("does the same for the whole sample, with and without the rules", () => {
    for (const p of samplePeople(readRates(join(ROOT, "sample/rates.json")))) {
      for (const [entry, rules] of [[p.current, ALL_RULES], [p.next, ALL_RULES], [p.next, DRAFT_RULES]] as const) {
        const r = importEntry(entry, rules);
        expect(r.fates.map((f) => f.ref)).toEqual(rawRecords(entry).map((_, i) => i));
        expect(Object.values(r.counts).reduce((a, b) => a + b)).toBe(rawRecords(entry).length);
        expect(r.records).toHaveLength(r.counts.used);
      }
    }
  });
});

describe("pending and posted", () => {
  it("joins a pending record that came back under a new id, only with the rule on", () => {
    const file = next([coffee("a", "2026-03-30", "PENDING"), coffee("b", "2026-04-01")]);
    expect(importEntry(file, DRAFT_RULES).records).toHaveLength(2);
    const r = importEntry(file, ALL_RULES);
    expect(r.records.map((x) => x.date)).toEqual(["2026-04-01"]);
    expect(r.fates[0]).toEqual({ ref: 0, outcome: "joined", reason: "pending copy of record 2, new id" });
  });
  it("joins the same id even in the first draft", () => {
    expect(importEntry(next([coffee("a", "2026-03-30", "PENDING"), coffee("a", "2026-03-31")]), DRAFT_RULES).counts).toMatchObject({ used: 1, joined: 1 });
  });
  it("keeps two equal coffees, and joins one pending record to one of them", () => {
    expect(importEntry(next([coffee("a", "2026-03-30"), coffee("b", "2026-03-30")]), ALL_RULES).records).toHaveLength(2);
    expect(importEntry(next([coffee("p", "2026-03-30", "PENDING"), coffee("a", "2026-03-30"), coffee("b", "2026-03-30")]), ALL_RULES).counts).toMatchObject({ used: 2, joined: 1 });
  });
  it("leaves a pending record alone when nothing was posted within five days", () => {
    expect(importEntry(next([coffee("a", "2026-03-30", "PENDING"), coffee("b", "2026-04-05"), coffee("c", "2026-03-29")]), ALL_RULES).counts.joined).toBe(0);
  });
});

describe("files a visitor brings", () => {
  it("makes several customers of one raw answer several people, although their ids repeat", () => {
    const file = JSON.stringify({ transactions: [tx(1, -5), tx(1, -5, { customerId: "10" })] });
    const people = splitFile(file);
    expect(people.map((p) => p.person)).toEqual(["9", "10"]);
    expect(people.map((p) => importEntry(p, ALL_RULES).counts.used)).toEqual([1, 1]);
  });
  it("reads the plain table, quotes and balance row included", () => {
    const [p] = splitFile('person,account,account_type,date,amount,direction,description,status\nA,1,checking,2026-03-31,"1200.50",in,"PAY, MARCH",posted\nA,1,checking,2026-12-15,88.10,in,,balance\nA,1,checking,2026-03-31,5,sideways,X,posted\n');
    const r = importEntry(p!, ALL_RULES);
    expect(r.records).toMatchObject([{ date: "2026-03-31", cents: 120050, direction: "in", text: "PAY, MARCH" }]);
    expect(r.accounts[0]!.balance_cents).toBe(8810);
    expect(r.counts).toEqual({ used: 1, joined: 0, dropped: 1, not_understood: 1 });
    expect(p!.fetched_at).toBe("2026-12-15");
  });
  it("measures both files from one day and names people who are missing", () => {
    const [a, b] = [current([tx(1, -5)]), next([coffee("a", "2026-03-30")])];
    expect(pairFiles([a], [{ ...b, person: "B", fetched_at: "2026-12-14" }]).fetched_on).toBe("2026-12-14");
    const two = pairFiles([a, { ...a, person: "C" }], [b]);
    expect(two.people.map((p) => p.person)).toEqual(["A", "C"]);
    expect(two.notes).toEqual(["1 person is missing in the new file"]);
    const undated = pairFiles([{ ...a, fetched_at: null }], [{ ...b, fetched_at: null }]);
    expect(undated.fetched_on).toBe("2026-03-31");
    expect(epochDate(DEC_10 + DAY)).toBe("2025-12-11");
  });
  it("says what is wrong with a file that is not a table", () => {
    expect(() => splitFile(" \n")).toThrow("The file is empty");
    expect(() => splitFile("hello")).toThrow(/^The file is neither JSON nor a CSV with the columns person, account/);
    expect(() => splitFile("a,b\n1,2")).toThrow(/^A CSV file needs the columns person, account/);
  });
  it("refuses what it does not know", () => {
    for (const text of ["", "{", "[]", "{}", '{"transactions":[{"a":1}]}', "a,b\n1,2"]) expect(() => splitFile(text)).toThrow(NotRecognised);
  });
});
