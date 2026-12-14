import assert from "node:assert/strict";
import { test } from "node:test";
import { translate } from "../src/mt.ts";
import { validate } from "../src/phrases.ts";

const ok = { slowFirstTry: false, dropsPlaceholders: false };

test("glossary translation passes the validator", async () => {
  const r = await translate("Your cart has {count} items", "de", 0, ok);
  assert.match(r.provider, /glossary/);
  assert.equal(validate("Your cart has {count} items", r.text).ok, true);
});

test("slow-first-try fault throws only on attempt 0", async () => {
  const f = { ...ok, slowFirstTry: true };
  await assert.rejects(translate("Checkout", "es", 0, f), /timed out/);
  assert.equal((await translate("Checkout", "es", 1, f)).text, "Pagar");
});

test("placeholder-dropping fault is caught by the validator", async () => {
  const r = await translate("Your cart has {count} items", "fr", 0, { ...ok, dropsPlaceholders: true });
  assert.equal(validate("Your cart has {count} items", r.text).ok, false);
});

test("unknown phrase without a model errors instead of inventing text", async () => {
  delete process.env.LLM_GATEWAY_URL;
  await assert.rejects(translate("Something new", "es", 0, ok), /no model configured/);
});
