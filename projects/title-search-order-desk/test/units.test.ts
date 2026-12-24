import assert from "node:assert/strict";
import { test } from "node:test";
import { normalizeCourts } from "../src/adapters/courts-graphql.ts";
import { normalizeRecorder, readCorrelation, readTicket } from "../src/adapters/recorder-soap.ts";
import { commitmentDue } from "../src/deadlines.ts";
import { examine } from "../src/examine.ts";
import { plan } from "../src/notify.ts";
import { validate } from "../src/schema.ts";
import { recorderResult } from "../src/vendors.ts";

const c = { parcel: "684-12-044", county: "Cuyahoga", seller: "Dana Whitlock", scenario: "clean" as const };

test("recorder XML normalises into the canonical shape", () => {
  const xml = recorderResult(c, "corr-1", 1);
  const doc = normalizeRecorder(xml) as any;
  assert.deepEqual(validate("recorder", doc), []);
  assert.equal(readCorrelation(xml), "corr-1");
  assert.equal(doc.instruments[1].amountCents, 16960000);
  assert.equal(doc.instruments[1].recorded, "2014-05-02");
});

test("a malformed instrument is refused, not guessed at", () => {
  const errors = validate("recorder", normalizeRecorder(recorderResult({ ...c, scenario: "bad-payload" }, "corr-2", 1)));
  assert.ok(errors.some((e) => e.includes("amountCents")), errors.join());
  assert.ok(errors.some((e) => e.includes("type")), errors.join());
});

test("unknown fields do not pass the strict schema", () => {
  assert.notDeepEqual(validate("tax", { parcel: "1", years: [{ year: 2026, billedCents: 1, paidCents: 1 }], extra: 1 }), []);
});

test("SOAP faults and GraphQL errors are errors", () => {
  assert.throws(() => readTicket("<Envelope><Body><Fault><faultstring>offline</faultstring></Fault></Body></Envelope>"), /offline/);
  assert.throws(() => normalizeCourts('{"errors":[{"message":"rate limited"}]}'), /rate limited/);
});

test("an open mortgage, a short payment and a lien are exceptions", () => {
  const recorder = normalizeRecorder(recorderResult({ ...c, scenario: "open-mortgage" }, "corr-3", 1));
  const found = examine(recorder, { years: [{ year: 2026, billedCents: 100, paidCents: 40 }] }, {
    liens: [{ type: "judgment", docket: "CV-1", creditor: "Harbor", amountCents: 5 }],
  });
  assert.deepEqual(found.map((f) => f.code), ["OPEN_MORTGAGE", "TAX_DELINQUENT", "JUDGMENT_LIEN"]);
});

test("the commitment is due three business days before closing at 5 pm Eastern, across a DST change", () => {
  assert.equal(commitmentDue("2027-03-17").toInstant().toString(), "2027-03-12T22:00:00Z");
  assert.equal(commitmentDue("2027-03-18").toInstant().toString(), "2027-03-15T21:00:00Z");
});

test("an unreachable SMS number falls back to email", () => {
  assert.deepEqual(plan("vendor-late", false), [
    { channel: "in-app", status: "sent" },
    { channel: "sms", status: "failed" },
    { channel: "email", status: "sent" },
  ]);
});
