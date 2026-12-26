import { expect, it } from "vitest";
import { loadFiles } from "./files";

const usage = "event_id,account,used_at,received_at,units\n";
const contracts = "account,start_date,platform_fee,discount_pct,minimum,tiers\nA,2026-01-01,10.00,0,0,1000:1.50|*:1.00\n";
const invoices = "account,month,total\nA,2026-11,11.50\n";

it("reads three small files", () => {
  const got = loadFiles(`${usage}x,A,2026-11-02T10:00:00+01:00,2026-11-02T10:00:00+01:00,1000\n`, contracts, invoices);
  expect(got.errors).toEqual([]);
  expect(got.book!.invoices[0].total).toBe(1150);
  expect(got.book!.events.get("A")![0].used).toBe(Date.UTC(2026, 10, 2, 9));
});

it("accepts quoted names, dollar signs and Windows line ends", () => {
  const c = contracts.replace("\nA,", '\n"A, Inc",').replaceAll("\n", "\r\n");
  const got = loadFiles(usage, c, 'account,month,total\r\n"A, Inc",2026-11,"$1,011.50"\r\n');
  expect(got.errors).toEqual([]);
  expect(got.book!.invoices[0].total).toBe(101150);
});

it.each([
  ["a time without a zone", `${usage}x,A,2026-11-02T10:00:00,2026-11-02T10:00:00Z,5\n`, contracts, invoices, /Usage line 2: used_at.*time zone/],
  ["a decimal comma", usage, contracts, 'account,month,total\nA,2026-11,"427,66"\n', /Old invoices line 2: total "427,66" is not an amount/],
  ["half a unit", `${usage}x,A,2026-11-02T10:00:00Z,2026-11-02T10:00:00Z,5.5\n`, contracts, invoices, /Usage line 2: units/],
  ["a missing column", "event_id,account\n", contracts, invoices, /Usage.*used_at/],
  ["bands out of order", usage, contracts.replace("1000:1.50|*:1.00", "1000:1.50|500:1.20|*:1.00"), invoices, /Contracts line 2: tiers/],
  ["no last band", usage, contracts.replace("|*:1.00", ""), invoices, /Contracts line 2: tiers/],
  ["an impossible date", usage, contracts.replace("2026-01-01", "2026-02-30"), invoices, /Contracts line 2: start_date/],
  ["an invoice with no contract", usage, contracts, `${invoices}B,2026-11,1.00\n`, /Old invoices line 3: no contract/],
  ["the same invoice twice", usage, contracts, `${invoices}A,2026-11,1.00\n`, /Old invoices line 3: .*already/],
  ["an account that starts after its invoice", usage, contracts.replace("2026-01-01", "2026-12-01"), invoices, /Old invoices line 2: .*starts/],
  ["nothing at all", "", "", "", /Usage.*empty/],
])("refuses %s and names the line", (_name, u, c, i, message) => {
  const got = loadFiles(u, c, i);
  expect(got.book).toBeUndefined();
  expect(got.errors.join("\n")).toMatch(message);
});

it("counts one stray event as one", () => {
  const got = loadFiles(`${usage}x,B,2026-11-02T10:00:00Z,2026-11-02T10:00:00Z,5\n`, contracts, invoices);
  expect(got.book!.notes).toEqual(["1 usage event belongs to an account with no contract. It is not billed here."]);
});
