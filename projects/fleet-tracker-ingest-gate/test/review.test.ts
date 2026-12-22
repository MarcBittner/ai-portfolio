import assert from "node:assert/strict";
import test from "node:test";
import { CONTRACT_V1, validate } from "../src/contract.js";
import { recordedCorpus } from "../src/fleet.js";
import { parseContract, PROPOSALS, review } from "../src/review.js";

const proposal = (id: string) => review(PROPOSALS.find((p) => p.id === id)!.contract, recordedCorpus());

test("the current contract accepts everything recorded from the field", () => {
  assert.equal(review(CONTRACT_V1, recordedCorpus()).verdict, "approved");
});

test("renaming a stored field is blocked for every tracker", () => {
  const r = proposal("rename");
  assert.equal(r.verdict, "blocked");
  assert.equal(r.trackersAffected, 10);
});

test("requiring a field that old firmware never sends names that firmware", () => {
  const r = proposal("battery");
  assert.equal(r.trackersAffected, 4);
  assert.deepEqual(r.byFirmware.map((f) => f.firmware), ["3.8"]);
});

test("adding an optional field is approved", () => {
  assert.equal(proposal("fuel").verdict, "approved");
});

test("making the idempotency key optional is blocked although every message still passes", () => {
  const r = review({ ...CONTRACT_V1, event_id: { type: "string", required: false } }, recordedCorpus());
  assert.equal(r.rejected, 0);
  assert.equal(r.verdict, "blocked");
});

test("a number sent as text is rejected and a malformed contract is refused", () => {
  assert.deepEqual(validate(CONTRACT_V1, { ...recordedCorpus()[0], engine_hours: "12" }), ["engine_hours is not a number"]);
  assert.throws(() => parseContract({ a: { type: "bytes", required: true } }));
});
