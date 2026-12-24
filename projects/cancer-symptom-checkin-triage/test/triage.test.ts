import assert from "node:assert/strict";
import { test } from "node:test";
import { grades } from "../src/server/seed.js";
import { assertReading, triage } from "../src/server/triage.js";

test("a temperature of 38.0 is red", () => {
  assert.equal(triage(38, grades()).level, "red");
  assert.equal(triage(37.9, grades()).level, "amber");
  assert.equal(triage(37.4, grades()).level, "green");
});

test("severe symptoms and moderate breathlessness are red, other moderate ones amber", () => {
  assert.equal(triage(36.8, grades({ pain: 3 })).level, "red");
  assert.equal(triage(36.8, grades({ breathlessness: 2 })).level, "red");
  assert.equal(triage(36.8, grades({ nausea: 2 })).level, "amber");
});

test("a new mild symptom is amber only when there is an earlier check-in to compare", () => {
  assert.equal(triage(36.8, grades({ nausea: 1 }), grades()).level, "amber");
  assert.equal(triage(36.8, grades({ nausea: 1 })).level, "green");
  assert.equal(triage(36.8, grades({ nausea: 1 }), grades({ nausea: 1 })).level, "green");
});

test("readings out of range are refused", () => {
  assert.throws(() => assertReading(50, grades()), /Temperature/);
  assert.throws(() => assertReading(Number.NaN, grades()), /Temperature/);
  assert.throws(() => assertReading(37, grades({ pain: 4 })), /Pain/);
});
