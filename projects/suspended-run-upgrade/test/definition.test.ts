import { createServer } from "node:http";
import type { AddressInfo } from "node:net";
import { afterEach, describe, expect, it } from "vitest";
import { parse } from "../server/definition.js";
import { byRules, checked, read } from "../server/reader.js";
import { V3, V4 } from "../server/sample.js";

describe("a definition", () => {
  const wrong: [string, (s: string) => string, RegExp][] = [
    ["an unknown field", (s) => s.replace("if_missed", "if_mised"), /"if_mised" is not known in a tool step/],
    ["a missing value for a tool", (s) => s.replace(`, amount: "{{sum.amount}}" }\n  - id: bill_ok`, ` }\n  - id: bill_ok`), /payouts\.send needs amount/],
    ["an approval that shows nothing", (s) => s.replace(/    show: \{ creator.*\n/, ""), /nobody knows what they agree to/],
    ["the same step twice", (s) => s.replace("- id: bill\n", "- id: pay\n"), /Two steps are called pay/],
    ["two steps with one old name", (s) => s.replace("- id: bill\n", "- id: bill\n    was: pay\n"), /claim to be the old pay/],
    ["an input that one trigger does not fill", (s) => s.replace(`{ order: "{{event.order}}", text: "{{event.text}}" }`, `{ order: "{{event.order}}" }`), /input\.text.*not filled by the trigger slack\.message/],
    ["no steps", (s) => s.slice(0, s.indexOf("steps:")), /steps needs 1 to 30/],
    ["aliases", (s) => s.replace("version: 4", "version: &v 4").replace("- id: order", "- id: *v"), /aliases|id of small letters/],
    ["plain text", () => "hello", /Start with workflow/],
  ];
  it.each(wrong)("refuses %s", (_, change, text) => {
    const source = change(V4);
    expect(source).not.toBe(V4);
    expect(() => parse(source)).toThrow(text);
  });
  it("reads both versions of the sample", () => {
    expect(parse(V3).steps).toHaveLength(9);
    expect(parse(V4).steps.map((s) => s.id)).toEqual(["order", "claim", "contract", "sum", "hold", "pay_ok", "window", "pay", "bill_ok", "bill", "tell"]);
  });
});

describe("the rate in a message", () => {
  it.each([
    ["This order paid 10% but we agreed 15% in January.", 15],
    ["Got 8%, my contract says 14%.", 14],
    ["I was promised 20% on this one, I got 12%.", 20],
    ["Paid 10% instead of the agreed 15%.", 15],
    ["It should be 12.5 percent", 12.5],
    ["Paid 10%", null],
    ["Agreed 12% or was it agreed 14%?", null],
    ["Order 15 looks wrong", null],
  ])("%s", (text, rate) => expect(byRules(text)).toBe(rate));

  it("takes a model's answer only with a quote from the message that holds the number", () => {
    const text = "Got 8%, my contract says 14%.";
    expect(checked({ rate: 14, quote: "my contract says 14%" }, text)).toBe(14);
    expect(checked({ rate: 40, quote: "my contract says 14%" }, text)).toBeNull();
    expect(checked({ rate: 40, quote: "my contract says 40%" }, text)).toBeNull();
    expect(checked({ rate: "14", quote: "14%" }, text)).toBeNull();
    expect(checked(null, text)).toBeNull();
  });
});

describe("a model behind the gateway address", () => {
  afterEach(() => void delete process.env.LLM_GATEWAY_URL);
  const step = parse(V4).steps[1];
  const ask = async (content: string, status = 200) => {
    const server = createServer((_, res) => res.writeHead(status, { "content-type": "application/json" }).end(JSON.stringify({ choices: [{ message: { content } }], usage: { total_tokens: 240 } })));
    await new Promise<void>((r) => server.listen(0, "127.0.0.1", r));
    process.env.LLM_GATEWAY_URL = `http://127.0.0.1:${(server.address() as AddressInfo).port}`;
    try {
      return await read(step, { text: "Got 8%, my contract says 14%." });
    } finally {
      server.close();
    }
  };
  it("is used when its quote holds, and its tokens are counted for the run", async () => {
    expect(await ask('{"rate": 14, "quote": "my contract says 14%"}')).toEqual({ output: { rate: 14 }, tokens: 240, by: "model" });
  });
  it.each([['{"rate": 41, "quote": "my contract says 41%"}', 200], ["I think 14", 200], ["", 500]])("falls back to the rules for %s", async (content, status) => {
    expect(await ask(content, status)).toEqual({ output: { rate: 14 }, tokens: 0, by: "rules" });
  });
  it("falls back when nobody is there", async () => {
    process.env.LLM_GATEWAY_URL = "http://127.0.0.1:9";
    expect((await read(step, { text: "Got 8%, my contract says 14%." })).by).toBe("rules");
  });
});
