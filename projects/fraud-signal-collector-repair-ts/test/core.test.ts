import assert from "node:assert/strict";
import { test } from "node:test";
import { check, priceOf } from "../src/contract.ts";
import { run } from "../src/extract.ts";
import { parse, select, text } from "../src/html.ts";
import { induceHtml, induceJson } from "../src/repair.ts";
import { SOURCES } from "../src/sources.ts";

test("html parser decodes entities and selects descendants", () => {
  const doc = parse('<div class="a b"><p data-x="1">Fish &amp; Chips</p><p>two</p></div>');
  assert.equal(select(doc, "div.a p[data-x=1]").length, 1);
  assert.equal(text(select(doc, "p")[0]), "Fish & Chips");
  assert.equal(select(doc, "p").length, 2);
});

test("every source passes its contract on the original layout", () => {
  for (const s of SOURCES) {
    const rows = run(s.page(1), s.v1);
    assert.ok(rows.length >= 4, s.id);
    assert.equal(check(rows, s.fieldKinds, rows).ok, true, s.id);
  }
});

test("every layout change breaks the old extractor, quietly for the price feed", () => {
  for (const s of SOURCES) {
    const good = run(s.page(1), s.v1);
    const rows = run(s.page(2), s.v1);
    const v = check(rows, s.fieldKinds, good);
    assert.equal(v.ok, false, s.id);
    if (s.id === "brand-api") {
      assert.equal(rows.length, good.length);
      assert.match(v.failures.join(" "), /median moved/);
    }
  }
});

test("rule-based repair rebuilds an extractor that matches the last good rows", () => {
  for (const s of SOURCES.filter((x) => x.format === "html")) {
    const good = run(s.page(1), s.v1);
    const spec = induceHtml(s.page(2), s, good);
    assert.ok(spec, s.id);
    const rows = run(s.page(2), spec);
    assert.equal(rows.length, good.length, s.id);
    assert.equal(check(rows, s.fieldKinds, good).ok, true, s.id);
    for (const [i, r] of rows.entries()) {
      for (const f of Object.keys(s.fieldKinds)) {
        if (s.fieldKinds[f] === "price") assert.equal(priceOf(r[f]), priceOf(good[i][f]));
        else assert.equal(r[f], good[i][f]);
      }
    }
  }
});

test("unit drift is repaired with a scale factor, not a selector change", () => {
  const s = SOURCES.find((x) => x.id === "brand-api")!;
  const good = run(s.page(1), s.v1);
  const spec = induceJson(s.page(2), s, good, s.v1);
  assert.ok(spec);
  assert.equal(spec.fields.price.scale, 0.01);
  const rows = run(s.page(2), spec);
  assert.deepEqual(rows.map((r) => Number(r.price)), good.map((r) => Number(r.price)));
});

test("repair refuses a page that contains none of the known values", () => {
  const s = SOURCES[0];
  const good = run(s.page(1), s.v1);
  assert.equal(induceHtml("<div><p>maintenance</p></div>", s, good), null);
});
