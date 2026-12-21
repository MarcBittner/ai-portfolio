import assert from "node:assert/strict";
import { test } from "node:test";
import { TENANTS } from "../src/data.ts";
import type { Certificate } from "../src/data.ts";
import { evaluate } from "../src/rules.ts";

const county = TENANTS[0];
const today = "2026-12-20";
const cert = (coverage: Certificate["coverage"], limit: number, expiresOn: string, id = coverage + expiresOn): Certificate =>
  ({ _id: id, tenantId: county._id, vendorId: "v", coverage, limit, issuedOn: "2025-01-01", expiresOn, insurer: "x" });
const good = [cert("GL", 1_000_000, "2027-06-01"), cert("AUTO", 500_000, "2027-06-01"), cert("WC", 500_000, "2027-06-01")];

test("all current and at limit is compliant", () => {
  assert.equal(evaluate(county, good, today).status, "compliant");
});
test("the newest certificate counts, not an older expired one", () => {
  const certs = [...good, cert("GL", 1_000_000, "2024-01-01")];
  assert.equal(evaluate(county, certs, today).status, "compliant");
});
test("expired beats everything", () => {
  const r = evaluate(county, [cert("GL", 1_000_000, "2026-12-01"), ...good.slice(1)], today);
  assert.equal(r.status, "expired");
  assert.match(r.findings[0].detail, /expired 19 days ago/);
});
test("a limit below the requirement is noncompliant", () => {
  const r = evaluate(county, [cert("GL", 500_000, "2027-06-01"), ...good.slice(1)], today);
  assert.equal(r.status, "noncompliant");
  assert.match(r.findings[0].detail, /500,000 is below the required 1,000,000/);
});
test("30 days out is expiring, 31 is not", () => {
  assert.equal(evaluate(county, [cert("GL", 1_000_000, "2027-01-19"), ...good.slice(1)], today).status, "expiring");
  assert.equal(evaluate(county, [cert("GL", 1_000_000, "2027-01-20"), ...good.slice(1)], today).status, "compliant");
});
test("a required coverage with no certificate is missing", () => {
  const r = evaluate(county, good.slice(0, 2), today);
  assert.equal(r.status, "missing");
  assert.equal(r.findings[2].coverage, "WC");
});
test("a coverage the customer does not require is ignored", () => {
  assert.equal(evaluate(county, [...good, cert("UMBRELLA", 1, "2020-01-01")], today).findings.length, 3);
});
