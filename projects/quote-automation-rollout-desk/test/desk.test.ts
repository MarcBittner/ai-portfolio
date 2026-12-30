import { PGlite } from "@electric-sql/pglite";
import assert from "node:assert/strict";
import { test } from "node:test";
import { makeData } from "../web/data.ts";
import { load, QUERIES, saveDecisions } from "../web/db.ts";
import { ASKS, answerAsk, decide, EVERYTHING, goLive, PROPOSED, replay, type Rules } from "../web/rules.ts";

const data = makeData();
const SAFE: Rules = PROPOSED;

test("sending everything is wrong often and fails the gate", () => {
  const s = replay(data, EVERYTHING);
  assert.equal(s.auto, 240);
  assert.ok(s.wrong > 80);
  assert.equal(goLive(s), false);
});

test("the safe rules send only quotes the buyer would have sent", () => {
  const s = replay(data, SAFE);
  assert.equal(s.wrong, 0);
  assert.ok(s.coveragePct >= 30, String(s.coveragePct));
  assert.equal(goLive(s), true);
});

test("each rule is what stops its own kind of mistake", () => {
  const off: [Partial<Rules>, string][] = [
    [{ holdExport: false }, "Sent a quote the buyer refused"],
    [{ requireCert: false }, "Sent a quote the buyer held back"],
    [{ requireStock: false }, "Sent a quote the buyer held back"],
    [{ maxPriceAgeDays: 730 }, "Priced below the buyer"],
    [{ tierADiscountPct: 0 }, "Priced above the buyer"],
    [{ maxLineValue: 1_000_000 }, "Priced above the buyer"],
    [{ minMarginPct: 0 }, "Priced below the buyer"],
  ];
  for (const [change, kind] of off) assert.ok(replay(data, { ...SAFE, ...change }).byWrong.some(([k]) => k === kind), JSON.stringify(change));
});

test("an export-controlled line without a licence goes to a buyer", () => {
  const line = data.lines.find((l) => l.buyerAction === "declined")!;
  assert.equal(decide(line, data, SAFE).reason, "Export hold");
});

test("every customer ask is refused from a safe start, with its numbers", () => {
  for (const a of ASKS) {
    const r = answerAsk(data, SAFE, a);
    assert.equal(r.verdict, "no", a.id);
    assert.match(r.text, new RegExp(`goes up by ${r.score.wrong}`));
  }
});

test("an ask is refused while the visitor's own rules still send everything", () => {
  for (const a of ASKS) assert.equal(answerAsk(data, EVERYTHING, a).verdict, "no", a.id);
});

test("every ready query runs in Postgres", async () => {
  const db = new PGlite();
  await load(db, data);
  const seen = new Set<string>();
  for (const rules of [EVERYTHING, SAFE]) {
    await saveDecisions(db, replay(data, rules).decisions);
    for (const [name, sql] of QUERIES) if ((await db.query(sql)).rows.length) seen.add(name);
  }
  assert.equal(seen.size, QUERIES.length);
  await db.close();
});
