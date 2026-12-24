import { createServer, type Server } from "node:http";
import type { AddressInfo } from "node:net";
import { afterEach, describe, expect, it } from "vitest";
import { byRules, draft } from "@/lib/draft";
import { evaluate } from "@/lib/engine/evaluate";
import { seedVersions } from "@/lib/seed";

const doc = seedVersions()[3].doc;
let server: Server | undefined;
const asked: { messages: { content: string }[]; model?: string; key?: string }[] = [];

/** A gateway that gives these answers in turn. */
async function gateway(...answers: (string | number)[]) {
  asked.length = 0;
  server = createServer((req, res) => {
    let raw = "";
    req.on("data", (d) => (raw += d)).on("end", () => {
      asked.push({ ...JSON.parse(raw), key: req.headers.authorization });
      const a = answers.shift() ?? 500;
      if (typeof a === "number") return void res.writeHead(a).end();
      res.setHeader("content-type", "application/json");
      res.end(JSON.stringify({ choices: [{ message: { content: a } }], x_label: "Test model" }));
    });
  });
  await new Promise<void>((ok) => server!.listen(0, "127.0.0.1", ok));
  process.env.LLM_GATEWAY_URL = `http://127.0.0.1:${(server.address() as AddressInfo).port}`;
}
afterEach(() => {
  delete process.env.LLM_MODEL;
  delete process.env.LLM_API_KEY;
  delete process.env.LLM_GATEWAY_URL;
  server?.close();
});
const reply = (quote: string, clause = "9.1") => JSON.stringify({ title: "Notices", edits: [{ action: "replace", clause, quote, wording: "in writing and signed" }] });
const status = (ops: Parameters<typeof evaluate>[0]["ops"], instruction: string) => evaluate({ ops, instruction, at: () => doc, current: doc }).status;

describe("a model's draft", () => {
  it("is used when it passes the checks", async () => {
    await gateway("```json\n" + reply("in writing") + "\n```");
    const d = await draft(doc, 4, "Notices must be signed");
    expect(d).toMatchObject({ by: "Test model", note: "" });
    expect(status(d.ops, "Notices must be signed")).toBe("ready");
  });
  it("is asked for with a model name and a key when they are set, and without them when not", async () => {
    await gateway(reply("in writing"), reply("in writing"));
    await draft(doc, 4, "Notices must be signed");
    process.env.LLM_MODEL = "some-model";
    process.env.LLM_API_KEY = "k";
    await draft(doc, 4, "Notices must be signed");
    expect(asked.map((a) => [a.model, a.key])).toEqual([[undefined, undefined], ["some-model", "Bearer k"]]);
  });
  it("is sent back once with what the checks found", async () => {
    await gateway(reply("in written form"), reply("in writing"));
    const d = await draft(doc, 4, "Notices must be signed");
    expect(asked[1].messages.at(-1)!.content).toContain("Quotes words that are not in clause 9.1");
    expect(d.note).toContain("second");
    expect(status(d.ops, "Notices must be signed")).toBe("ready");
  });
  it("stays blocked when the second one is wrong too", async () => {
    await gateway(reply("in written form"), reply("by post only"));
    expect(status((await draft(doc, 4, "Notices must be signed")).ops, "")).toBe("blocked");
  });
  it("falls back to rules when the gateway fails, talks nonsense or names a clause that is not there", async () => {
    for (const a of [[500], ["I would suggest", "Sorry"], [reply("in writing", "77.1"), reply("in writing", "78.1")]]) {
      await gateway(...a);
      const d = await draft(doc, 4, 'Replace "in writing" with "in writing and signed"');
      expect(d).toMatchObject({ by: "Rules", note: "The model did not give a usable draft." });
      server!.close();
    }
  });
});

describe("rules", () => {
  it("draft only what they can do without guessing", () => {
    expect(status(byRules(doc, 4, "Delete clause 3.4").ops, "")).toBe("blocked");
    expect(status(byRules(doc, 4, "Add after clause 9.3: Each party pays its own costs of signing.").ops, "")).toBe("ready");
    expect(status(byRules(doc, 4, "Change 125% to 150% in clause 7.2").ops, "150%")).toBe("ready");
    expect(() => byRules(doc, 4, 'Replace "The Supplier" with "The Host"')).toThrow(/Name one/);
    for (const no of ["Do not change 45 days to 60 days in clause 4.2", 'Don’t replace "in writing" with "by post"', "Never change 45 days to 60 days in clause 4.2"])
      expect(() => byRules(doc, 4, no)).toThrow(/understands/);
    expect(() => byRules(doc, 4, "Delete clause 12")).toThrow("no clause 12");
    expect(() => byRules(doc, 4, "Change 10 days to 20 days in clause 4.2")).toThrow("no figure 10");
  });
});
