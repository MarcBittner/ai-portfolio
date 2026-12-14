import assert from "node:assert/strict";
import { test } from "node:test";
import { cleanPhrase, phraseId, tokens, validate } from "../src/phrases.ts";

test("tokens lists placeholders and numbers", () => {
  assert.deepEqual(tokens("Hi {name}, you have 3 items"), ["3", "{name}"]);
});

test("validate accepts a translation that keeps placeholders", () => {
  assert.equal(validate("Your cart has {count} items", "Tu carrito tiene {count} artículos").ok, true);
});

test("validate refuses a dropped placeholder", () => {
  const v = validate("Your cart has {count} items", "Tu carrito tiene artículos");
  assert.equal(v.ok, false);
});

test("validate refuses a changed number and empty output", () => {
  assert.equal(validate("Save 10%", "Ahorra un 20%").ok, false);
  assert.equal(validate("Save 10%", "  ").ok, false);
});

test("validate refuses runaway length", () => {
  assert.equal(validate("Add to cart", "x".repeat(200)).ok, false);
});

test("phraseId is stable and cleanPhrase normalises", () => {
  assert.equal(phraseId("Add to cart"), phraseId("Add to cart"));
  assert.notEqual(phraseId("Add to cart"), phraseId("Checkout"));
  assert.equal(cleanPhrase("  Add   to\ncart "), "Add to cart");
  assert.equal(cleanPhrase("a"), null);
  assert.equal(cleanPhrase(5), null);
});
