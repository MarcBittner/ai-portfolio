import assert from "node:assert/strict";
import test from "node:test";
import { escape, money, pct, title } from "../dist/format.js";

test("figures and labels read plainly", () => {
  assert.equal(pct(0.875), "88%");
  assert.equal(title("purchase_order"), "purchase order");
  assert.equal(money(0.00002), "under $0.001");
  assert.equal(escape("<img>"), "&#60;img&#62;");
});
