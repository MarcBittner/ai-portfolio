// The button, the menu and the reset, driven through a very small stand-in for the page.
import assert from "node:assert/strict";
import fs from "node:fs";
import { test } from "node:test";
import zlib from "node:zlib";

const STATIC = new URL("../src/rolloutcheck/static/", import.meta.url);
const els = {};
const element = (id) => (els[id] ??= {
  id, value: id === "next" ? "all" : "", hidden: ["result", "tour", "counts"].includes(id), disabled: id === "check",
  textContent: "", innerHTML: "", open: false, on: {},
  addEventListener(type, fn) { this.on[type] = fn; },
  scrollIntoView() {}, focus() {},
  classList: { add() {}, remove() {} },
});
globalThis.document = { getElementById: element };
globalThis.location = { hash: "" };
globalThis.addEventListener = () => {};
globalThis.fetch = async (path) => {
  let body = fs.readFileSync(new URL(path, STATIC));
  if (path.endsWith(".gz")) body = zlib.gunzipSync(body);
  return { ok: true, text: async () => body.toString(), json: async () => JSON.parse(body) };
};
const app = await import(new URL("app.mjs", STATIC));
await app.ready;

const press = (id) => element(id).on.click();
const text = (id) => element(id).innerHTML.replace(/<[^>]+>/g, " ") + element(id).textContent;

test("nothing is answered before the button", () => {
  assert.equal(element("result").hidden, true);
  assert.equal(element("check").disabled, false);
});

test("the button gives the answer, and each of the three choices another", () => {
  press("check");
  assert.equal(element("result").hidden, false);
  assert.match(element("sentence").textContent, /^Stop: shops that share one counter computer .* 61 times in 100, before 92\.$/);
  element("next").value = "not_shared";
  press("check");
  assert.match(element("sentence").textContent, /^Go:/);
  assert.match(text("extra"), /620 shops .* Priya .* Thu 14 January/);
  element("next").value = "password_first";
  press("check");
  assert.match(element("sentence").textContent, /^Not yet:/);
  assert.match(text("extra"), /about \d+ shops of this kind for five days/);
  const seen = ["sentence", "pair", "speedline", "extra", "groups", "people"].map(text).join(" ");
  assert.doesNotMatch(seen, /\b(null|undefined|NaN|password_first|old_computer)\b/);
});

test("a changed menu takes the old answer away until the button is pressed again", () => {
  press("check");
  element("next").value = "all";
  element("next").on.change();
  assert.equal(element("result").hidden, true);
});

test("reset brings back the first visit", () => {
  element("next").value = "not_shared";
  press("check");
  press("reset");
  assert.equal(element("result").hidden, true);
  assert.equal(element("next").value, "all");
  assert.equal(element("tour").hidden, true);
});

test("the tour has at most four steps and its last one closes it", () => {
  press("start-tour");
  let steps = 1;
  while (!element("tour").hidden && steps < 10) {
    if (element("tour-next").textContent === "Close tour") break;
    press("tour-next");
    steps++;
  }
  assert.ok(steps <= 4, String(steps));
  press("tour-next");
  assert.equal(element("tour").hidden, true);
});
