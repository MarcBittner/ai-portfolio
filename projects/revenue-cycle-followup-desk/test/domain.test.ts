import assert from "node:assert/strict";
import { test } from "node:test";
import { entryHash, verifyChain, GENESIS } from "../src/domain/audit";
import { position } from "../src/domain/claims";
import { checkDelivery } from "../src/domain/contract";
import { deliveries } from "../src/domain/platform";
import { USERS, refusal } from "../src/domain/policy";

const now = new Date("2026-03-10T12:00:00Z");
const check = (scenario: Parameters<typeof deliveries>[0]) => {
  const known = new Set(deliveries("good", 0, now)[0].rows.map((r) => String(r.claim_no)));
  return deliveries(scenario, 0, now).map((d) => checkDelivery(d, now, known));
};

test("a normal delivery passes both contracts", () => {
  assert.deepEqual(check("good"), [[], []]);
});

test("a renamed column, a short file and an old extract are each refused", () => {
  assert.match(check("renamed_column")[0].join(" "), /paid_cents is missing/);
  assert.match(check("short_file")[0].join(" "), /declared 48 rows and 39 arrived.*/);
  assert.match(check("short_file")[0].join(" "), /Control total on billed_cents does not match/);
  assert.match(check("old_extract")[0].join(" "), /31 hours old/);
});

test("claim position comes from the remittances", () => {
  const base = { expectedCents: 1000, serviceDate: new Date("2026-01-01"), followUp: "none", remits: [] };
  assert.equal(position(base, now).position, "no_response");
  assert.equal(position({ ...base, remits: [{ paidCents: 0, reasonCode: "CO-16" }] }, now).position, "denied");
  assert.equal(position({ ...base, remits: [{ paidCents: 600, reasonCode: "CO-45" }] }, now).openCents, 400);
  assert.equal(position({ ...base, followUp: "written_off" }, now).openCents, 0);
});

test("write-offs need a second person and auditors change nothing", () => {
  const [analyst, lead, auditor] = USERS;
  const claim = { followUp: "writeoff_pending", openCents: 500, writeoffRequester: lead.name };
  assert.match(refusal(analyst, "approve_writeoff", claim)!, /analyst role/);
  assert.match(refusal(lead, "approve_writeoff", claim)!, /someone other/);
  assert.equal(refusal(lead, "approve_writeoff", { ...claim, writeoffRequester: analyst.name }), null);
  assert.match(refusal(auditor, "note")!, /auditor role/);
});

test("editing a past audit row breaks the chain", () => {
  const make = (seq: number, prevHash: string) => {
    const e = { seq, at: now.toISOString(), actor: "a", role: "lead", action: "note", claimNo: null, detail: `row ${seq}`, prevHash };
    return { ...e, hash: entryHash(e) };
  };
  const first = make(1, GENESIS);
  const chain = [first, make(2, first.hash)];
  assert.equal(verifyChain(chain).ok, true);
  assert.deepEqual(verifyChain([{ ...first, detail: "changed" }, chain[1]]), { ok: false, checked: 0, brokenAt: 1 });
});
