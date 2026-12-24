import assert from "node:assert/strict";
import { createServer } from "node:http";
import type { AddressInfo } from "node:net";
import { after, before, test } from "node:test";
import { size } from "../src/llm.js";

let reply: Record<string, unknown> = {};
let status = 200;
let asked = "";
const gateway = createServer((req, res) => {
  asked = "";
  req.on("data", (d) => (asked += d));
  req.on("end", () => res.writeHead(status, { "content-type": "application/json" }).end(JSON.stringify(reply)));
});
const answer = (limits: object, rest: object = {}) => {
  reply = { x_tier: "fallback", x_label: "small fallback model (CPU, qwen2.5-3b-instruct) - shorter and less capable than the free hosted models",
    choices: [{ message: { content: JSON.stringify({ memoryMb: 64, timeoutMs: 500, concurrency: 2, rps: 5, why: "it leaks", ...limits }) } }], ...rest };
};

before(async () => {
  await new Promise<void>((r) => gateway.listen(0, "127.0.0.1", r));
  process.env.LLM_GATEWAY_URL = `http://127.0.0.1:${(gateway.address() as AddressInfo).port}`;
});
after(() => {
  delete process.env.LLM_GATEWAY_URL;
  gateway.close();
  gateway.closeAllConnections();
});

test("the model is told the traffic and cannot cut the rate below it", async () => {
  answer({ rps: 5 });
  const s = await size("code", "memory", "", "t", true, 15);
  assert.match(asked, /15 requests per second/);
  assert.equal(s.limits.rps, 15);
  assert.match(s.notes.join(" "), /asked for 5 requests per second.*receives 15/);
});

test("the page repeats the number the model really asked for, not the one it was raised to", async () => {
  answer({ rps: 2 });
  const s = await size("code", "memory", "", "t", true, 15);
  assert.equal(s.modelAsked?.rps, 2);
  assert.match(s.notes.join(" "), /asked for 2 requests per second/);
});

test("what the model made stricter is listed", async () => {
  answer({ memoryMb: 32, rps: 20 });
  assert.deepEqual((await size("code", "memory", "", "t", true, 15)).notes, ["The model made this stricter: Memory (MB) from 64 to 32."]);
  answer({ rps: 20 });
  assert.deepEqual((await size("code", "memory", "", "t", true, 15)).notes, ["The model kept the rule limits."]);
});

test("a small model is named plainly", async () => {
  answer({});
  assert.equal((await size("code", "memory", "", "t", true, 15)).label,
    "Suggested by a small language model (Qwen 2.5 3B). It can only make the rule limits stricter.");
  answer({}, { x_label: "small fallback model (CPU, other-1b) - less capable" });
  assert.equal((await size("code", "memory", "", "t", true, 15)).label,
    "Suggested by a small language model. It can only make the rule limits stricter.");
});

test("a failing gateway falls back to the rules, and the next answer is used again", async () => {
  answer({});
  status = 500;
  const down = await size("code", "memory", "", "t", true, 15);
  status = 200;
  assert.equal(down.by, "rules");
  assert.equal(down.limits.rps, 20);
  assert.equal((await size("code", "memory", "", "t", true, 15)).by, "model+rules");
});
