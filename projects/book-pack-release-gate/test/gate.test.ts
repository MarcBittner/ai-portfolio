import assert from "node:assert/strict";
import { test } from "node:test";
import { BOOKS, RUNS, STUDENTS } from "../web/data.ts";
import { PACK, blockers, check, gate, payload, score, toCsv } from "../web/gate.ts";

const kid = (code: string) => STUDENTS.find((s) => s.code === code)!;
const raw = (picks: unknown) => JSON.stringify({ picks });

test("a book with an untaught skill never reaches the pack", () => {
  const r = check(kid("S-01"), raw([{ book: "B08", practises: "silent-e" }]));
  assert.match(r.rejected[0]!.reasons.join(), /not taught yet/);
  assert.ok(!r.pack.some((x) => x.book.id === "B08"));
  assert.equal(r.pack.length, PACK);
});

test("an out of stock book is rejected", () => {
  const r = check(kid("S-06"), RUNS.current["S-06"]!.raw);
  assert.deepEqual(r.rejected, [{ book: "B14", reasons: ["out of stock"] }]);
});

test("a confident claim the book does not support is rejected", () => {
  const r = check(kid("S-02"), RUNS.candidate["S-02"]!.raw);
  assert.deepEqual(r.rejected.map((x) => x.book), ["B05"]);
});

test("a broken answer is replaced by rule picks that pass every check", () => {
  for (const bad of ['{"picks": [', "null", raw([{ bookId: "B03" }])]) {
    const r = check(kid("S-04"), bad);
    assert.ok(r.unusable);
    assert.equal(r.pack.length, PACK);
    for (const x of r.pack) assert.deepEqual([x.source, blockers(x.book, kid("S-04"))], ["rules", []]);
  }
});

test("every packed book is decodable, unread, in stock and in the right language", () => {
  for (const run of [RUNS.current, RUNS.candidate])
    for (const s of STUDENTS) for (const x of check(s, run[s.code]!.raw).pack) assert.deepEqual(blockers(x.book, s), []);
});

test("the new prompt is blocked, and passes once its faults are repaired", () => {
  const current = score(STUDENTS, RUNS.current);
  assert.equal(gate(current, score(STUDENTS, RUNS.candidate), 0, 4000).ship, false);
  const fixed = structuredClone(RUNS.candidate);
  const good: Record<string, string[]> = { "S-02": ["B08", "B09", "B06"], "S-03": ["B11", "B10", "B12"], "S-04": ["B03", "B02", "B01"] };
  for (const [code, ids] of Object.entries(good))
    fixed[code]!.raw = raw(ids.map((id) => ({ book: id, practises: BOOKS.find((b) => b.id === id)!.needs.at(-1) })));
  assert.deepEqual(gate(current, score(STUDENTS, fixed), 0, 4000), { ship: true, why: [] });
});

test("nothing that identifies a child is sent to the model or exported", () => {
  const sent = STUDENTS.map((s) => JSON.stringify(payload(s))).join() + toCsv(STUDENTS, RUNS.current, "spring");
  for (const s of STUDENTS)
    for (const secret of [...s.name.split(" "), s.school, s.note].filter(Boolean)) assert.ok(!sent.includes(secret), secret);
});
