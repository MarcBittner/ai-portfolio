import assert from "node:assert/strict";
import { test } from "node:test";
import { Engine, Refused, type Mapped } from "../src/engine.js";
import { transformSample, transformXml } from "../src/transform.js";

const fresh = () => new Engine(transformSample);
const rec = (e: Engine, iface: string) => e.reconciliation().find((r) => r.iface === iface)!;

test("XSLT maps every voucher and keeps the control totals", () => {
  const file = transformSample("vouchers");
  assert.equal(file.records.length, file.controlCount);
  assert.equal(file.records[0]!.InvoiceNumber, "TRV-40110");
});

test("XSLT trims the payee id", () => {
  const xml = `<TravelVoucherFile fileId="F"><Control><Count>1</Count><Amount>1</Amount></Control><Voucher component="FMA"><VoucherNumber>1</VoucherNumber><Traveler><Name>n</Name><PayeeId> PAY1000 </PayeeId></Traveler><Total>1</Total><ApprovedOn>2026-12-02</ApprovedOn><Purpose>p</Purpose></Voucher></TravelVoucherFile>`;
  assert.equal(transformXml("vouchers", xml).records[0]!.SupplierId, "PAY1000");
});

test("bad records are held with a reason and totals still balance", () => {
  const e = fresh();
  e.run("vouchers");
  assert.deepEqual(e.faults.map((f) => f.code).sort(), ["NO_CROSSWALK", "NO_CROSSWALK", "PERIOD_CLOSED", "UNKNOWN_SUPPLIER"]);
  assert.equal(rec(e, "vouchers").posted, 6);
  assert.equal(rec(e, "vouchers").balanced, true);
});

test("an endpoint outage posts nothing and the retry posts once", () => {
  const e = fresh();
  assert.equal(e.run("grants").status, "FAULTED");
  assert.equal(e.posted.size, 0);
  assert.equal(e.run("grants").status, "COMPLETED");
  assert.equal(e.posted.size, 8);
  e.run("grants");
  assert.equal(e.posted.size, 8);
  assert.equal(rec(e, "grants").balanced, true);
});

test("fixing every fault posts the whole file", () => {
  const e = fresh();
  e.run("vouchers");
  e.mapComponent("OIG", "0300-Oversight");
  for (const f of [...e.faults]) e.fix(f.id, { supplierId: "PAY1185", accountingDate: "2026-12-01" });
  assert.equal(e.faults.length, 0);
  assert.equal(rec(e, "vouchers").posted, 10);
  assert.equal(rec(e, "vouchers").balanced, true);
});

test("a correction that does not fix the problem is refused", () => {
  const e = fresh();
  e.run("vouchers");
  const closed = e.faults.find((f) => f.code === "PERIOD_CLOSED")!;
  assert.throws(() => e.fix(closed.id, { accountingDate: "2026-11-01" }), Refused);
});

test("a file whose control totals are wrong loads nothing", () => {
  const bad: Mapped = { ...transformSample("vouchers"), controlAmount: 1 };
  const e = new Engine(() => bad);
  assert.equal(e.run("vouchers").status, "FAULTED");
  assert.equal(e.posted.size + e.faults.length, 0);
});
