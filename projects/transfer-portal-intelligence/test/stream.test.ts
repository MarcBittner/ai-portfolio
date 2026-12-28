import { createServer, type Server } from "http";
import { type AddressInfo } from "net";
import { partialAnswer } from "../lib/ask";
import { claudeJson, obj } from "../lib/claude";

const REPLY = '{"answer":"Al Bo is the best fit.","picks":[],"caveat":""}';
let server: Server;
let cut = false;
let finish: () => void = () => {};

beforeAll(async () => {
  server = createServer((req, res) => {
    req.resume();
    const send = (type: string, data: object) => res.write(`event: ${type}\ndata: ${JSON.stringify({ type, ...data })}\n\n`);
    const text = (t: string) => send("content_block_delta", { index: 0, delta: { type: "text_delta", text: t } });
    res.writeHead(200, { "content-type": "text/event-stream" });
    send("message_start", { message: { id: "m", type: "message", role: "assistant", model: "test", content: [], stop_reason: null, stop_sequence: null, usage: { input_tokens: 1, output_tokens: 1 } } });
    send("content_block_start", { index: 0, content_block: { type: "text", text: "" } });
    text(REPLY.slice(0, 20));
    if (cut) return void setTimeout(() => res.destroy(), 20);
    finish = () => {
      text(REPLY.slice(20));
      send("content_block_stop", { index: 0 });
      send("message_delta", { delta: { stop_reason: "end_turn", stop_sequence: null }, usage: { output_tokens: 9 } });
      send("message_stop", {});
      res.end();
    };
  });
  await new Promise<void>((r) => server.listen(0, "127.0.0.1", r));
  process.env.ANTHROPIC_API_KEY = "test";
  process.env.ANTHROPIC_BASE_URL = `http://127.0.0.1:${(server.address() as AddressInfo).port}`;
});
afterAll(() => {
  delete process.env.ANTHROPIC_API_KEY;
  delete process.env.ANTHROPIC_BASE_URL;
  server.close();
  server.closeAllConnections();
});

it("hands over the start of the summary before the model has finished, then the whole reply", async () => {
  const seen: string[] = [];
  let first: () => void;
  const started = new Promise<void>((r) => { first = r; });
  const reply = claudeJson("s", "p", obj({}), "v1", (json) => { seen.push(partialAnswer(json)); first(); });
  await started;
  expect(seen[0]).toBe("Al Bo is ");
  finish();
  expect(await reply).toEqual(JSON.parse(REPLY));
  expect(seen.at(-1)).toBe("Al Bo is the best fit.");
});

it("does not shut everybody else out when one question runs out of time", async () => {
  expect(await claudeJson("s", "p", obj({}), "v3", undefined, 150)).toBeNull();
  const reply = claudeJson("s", "p", obj({}), "v4", () => finish());
  expect(await reply).toEqual(JSON.parse(REPLY));
});

it("gives no answer, not half of one, when the reply breaks off", async () => {
  cut = true;
  expect(await claudeJson("s", "p", obj({}), "v2", () => {})).toBeNull();
});
