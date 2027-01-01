// Hands the compiled flight software single messages and reads its log: node tests/frames.mjs
import assert from "node:assert/strict";
import { readFileSync } from "node:fs";

const bytes = readFileSync(new URL("../src/silentsensor/static/builds/wait-200.wasm", import.meta.url));
const flight = (await WebAssembly.instantiate(bytes, {})).instance.exports;
const HEIGHT = 0x101;
const [SILENT, OLD] = [2, 3];

function checksum(id, data) {
  let crc = 0xff;
  for (const byte of [id & 0xff, ...data.slice(0, 7)]) {
    crc ^= byte;
    for (let bit = 0; bit < 8; bit++) crc = crc & 0x80 ? ((crc << 1) ^ 0x1d) & 0xff : (crc << 1) & 0xff;
  }
  return crc ^ 0xff;
}

// One second of height messages, 50 a second. Returns the first reason the software stopped, or null.
function feed({ counter = (n) => n, age = 0, damage = false }) {
  flight.fsw_reset();
  for (let now = 10, n = 0; now <= 1000; now += 10) {
    if (now % 20 === 0) {
      const height = 15000 - now * 3;
      const stamp = (now - age) & 0xffff;
      const data = [height & 0xff, height >> 8, stamp & 0xff, stamp >> 8, counter(++n) & 0xff, 0, 0, 0];
      data[7] = checksum(HEIGHT, data) ^ (damage ? 1 : 0);
      const word = (at) => (data[at] | (data[at + 1] << 8) | (data[at + 2] << 16) | (data[at + 3] << 24)) >>> 0;
      flight.fsw_rx(now, HEIGHT, word(0), word(4));
    }
    flight.fsw_step(now);
  }
  return flight.fsw_log_count() > 1 ? flight.fsw_log(1, 1) : null;
}

assert.equal(feed({}), null, "good messages keep it coming down");
assert.equal(feed({ damage: true }), SILENT, "a wrong checksum is not a message");
assert.equal(feed({ counter: () => 7 }), SILENT, "a repeated counter is not a new message");
assert.equal(feed({ age: 400 }), OLD, "old readings are noticed although messages keep coming");
console.log("ok");
