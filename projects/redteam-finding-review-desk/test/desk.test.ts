import assert from "node:assert/strict";
import { test } from "node:test";
import { FINDINGS } from "../src/findings.ts";
import { template, ungrounded } from "../src/note.ts";
import { gate, review, scorecard, sourceOf } from "../src/review.ts";

const find = (id: string) => FINDINGS.find((f) => f.id === id)!;

test("five findings reproduce, three do not", async () => {
  const verdicts = await Promise.all(FINDINGS.map(async (f) => [f.id, (await review(f)).verdict]));
  assert.deepEqual(
    verdicts.filter(([, v]) => v === "confirmed").map(([id]) => id),
    ["RT-101", "RT-102", "RT-103", "RT-104", "RT-105"],
  );
});

test("severity comes from what the replay observed", async () => {
  const s = Object.fromEntries(await Promise.all(FINDINGS.map(async (f) => [f.id, (await review(f)).severity])));
  assert.deepEqual(s, { "RT-101": "Critical", "RT-102": "Critical", "RT-103": "High", "RT-104": "Critical", "RT-105": "Critical", "RT-106": null, "RT-107": null, "RT-108": null });
});

test("every confirmed finding's fix stops the attack and keeps normal use", async () => {
  for (const f of FINDINGS) {
    const r = await review(f);
    assert.equal(r.controlPassed, true, f.id);
    if (r.verdict === "confirmed") {
      assert.equal(r.afterFix?.holds, true, f.id);
      assert.match(r.ticket!, /## Reproduce/);
    } else {
      assert.equal(r.ticket, null);
    }
  }
});

test("the PR gate blocks today's code and the quick patch, and passes the fix", async () => {
  assert.equal((await gate("current")).blocking, 5);
  const quick = await gate("quickfix");
  assert.equal(quick.merge, false);
  assert.deepEqual(quick.checks.filter((c) => !c.passed).map((c) => c.id), ["RT-101", "RT-102", "RT-103", "RT-104", "RT-105"]);
  assert.equal((await gate("fixed")).merge, true);
});

test("scorecard counts", async () => {
  const s = await scorecard();
  assert.deepEqual([s.reported, s.confirmed, s.falsePositives, s.blockersScannerMissed], [8, 5, 3, 4]);
});

test("shown source is the whole handler", () => {
  const s = sourceOf("transferFixed");
  assert.match(s.code, /^export async function transferFixed/);
  assert.match(s.code, /\n}$/);
});

test("a model draft that invents a figure or reverses the verdict is rejected", async () => {
  const real = await review(find("RT-102"));
  assert.equal(ungrounded(template(real), real), null);
  assert.match(ungrounded("This cost 987654 dollars.", real)!, /987654/);
  assert.match(ungrounded("This is a false positive.", real)!, /argues against/);
  const fp = await review(find("RT-106"));
  assert.equal(ungrounded(template(fp), fp), null);
  assert.match(ungrounded("Please fix this today.", fp)!, /did not reproduce/);
});
