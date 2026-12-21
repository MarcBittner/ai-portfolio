import assert from "node:assert/strict";
import test from "node:test";
import { ChatMsg, describeError, formatViewers, lastId, mergeMessages } from "../src/chatState";
import { BROWSER_CHECK_IDS, runBrowserCheck } from "../src/acceptance";

const m = (id: number): ChatMsg => ({ id, user: "u", text: `t${id}`, kind: "viewer", t: id });

test("merge dedupes by id and keeps order", () => {
  const out = mergeMessages([m(1), m(2)], [m(2), m(3)]);
  assert.deepEqual(out.map((x) => x.id), [1, 2, 3]);
});

test("merge keeps only the newest max messages", () => {
  const many = Array.from({ length: 10 }, (_, i) => m(i + 1));
  assert.deepEqual(mergeMessages([], many, 3).map((x) => x.id), [8, 9, 10]);
});

test("lastId of an empty list is 0", () => {
  assert.equal(lastId([]), 0);
  assert.equal(lastId([m(4), m(9)]), 9);
});

test("viewer counts are shortened", () => {
  assert.deepEqual([999, 1240, 12400].map(formatViewers), ["999", "1.2K", "12K"]);
});

test("error text prefers the server's sentence, falls back for outages", () => {
  assert.equal(describeError(429, { message: "Slow down." }), "Slow down.");
  assert.match(describeError(502, null), /unavailable/);
});

test("every browser acceptance check passes", () => {
  assert.equal(BROWSER_CHECK_IDS.length, 4);
  for (const id of BROWSER_CHECK_IDS) {
    const r = runBrowserCheck(id);
    assert.ok(r.pass, `${id}: ${r.detail}`);
  }
  assert.equal(runBrowserCheck("nope").pass, false);
});
