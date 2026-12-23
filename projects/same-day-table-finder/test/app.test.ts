import { test } from "node:test";
import assert from "node:assert/strict";
import type { AddressInfo } from "node:net";
import { ingest, minutes } from "../src/ingest.js";
import { byRules, checked, understand } from "../src/ask.js";
import { Book } from "../src/book.js";
import { server } from "../src/server.js";

test("feeds in three formats merge into one list", () => {
  const out = ingest();
  assert.equal(out.read, out.slots.length + out.duplicates + out.rejected.length);
  const lume = out.slots.find((s) => s.key === "osterialume" && s.time === 19 * 60)!;
  assert.equal(lume.source, "Harbor, Perch");
  assert.equal(out.slots.filter((s) => s.key === "masaandbrasa").length, 1);
  assert.deepEqual(out.rejected.map((r) => r.row), ["Night Owl Diner", "Green Door"]);
  assert.equal(minutes("12:00 AM"), 0);
});

test("a plain request becomes filters, and the model cannot override the words", () => {
  const text = "Quiet dinner for two in the West Village after 7, under $100";
  assert.deepEqual(byRules(text), { party: 2, area: "West Village", cuisine: null, maxPrice: 3, quiet: true, after: 1140 });
  assert.deepEqual(checked({ area: "SoHo", quiet: false, cuisine: "klingon" }, text), byRules(text));
});

test("search falls back to rules when the model is unreachable", async () => {
  assert.equal((await understand("sushi for 2", "http://127.0.0.1:1")).by, "rules");
});

test("one table is sold once, retries are safe and a cancellation reopens it", async () => {
  const book = await Book.open();
  const all = byRules("dinner for 2");
  const [first] = await book.search(all);
  const race = await Promise.all([book.reserve(first.id, "A", 2, "k1"), book.reserve(first.id, "B", 2, "k2")]);
  assert.deepEqual(race.map((r) => r.status).sort(), [201, 409]);
  const winner = race[0].status === 201 ? "k1" : "k2";
  assert.equal((await book.reserve(first.id, "A", 2, winner)).status, 200);
  assert.ok(!(await book.search(all)).some((t) => t.id === first.id));
  const [r] = (await book.state()).reservations;
  assert.equal(r.deposit, 50);
  assert.ok(await book.cancel(r.id));
  assert.equal(await book.cancel(r.id), false);
  assert.ok((await book.search(all)).some((t) => t.id === first.id));
  assert.equal((await book.reserve(first.id, "C", 9, "k3")).status, 400);
});

test("an editor can take a venue off the list", async () => {
  const book = await Book.open();
  await book.setHidden("osterialume", true);
  assert.ok(!(await book.search(byRules("italian for 2"))).length);
});

test("http: health, page, ask and bad input", async () => {
  delete process.env.LLM_GATEWAY_URL;
  const app = server(await Book.open()).listen(0);
  const base = `http://127.0.0.1:${(app.address() as AddressInfo).port}`;
  try {
    assert.equal((await fetch(`${base}/health`)).status, 200);
    assert.match(await (await fetch(base)).text(), /table tonight/);
    const ask = await fetch(`${base}/api/ask`, { method: "POST", body: JSON.stringify({ text: "french for 2" }) });
    assert.equal(((await ask.json()) as { tables: unknown[] }).tables.length, 2);
    assert.equal((await fetch(`${base}/api/ask`, { method: "POST", body: "{" })).status, 400);
    assert.equal((await fetch(`${base}/api/ask`, { method: "POST", body: "null" })).status, 400);
    assert.equal((await fetch(`${base}/../package.json`)).status, 404);
  } finally {
    app.close();
  }
});
