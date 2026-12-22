import { spotCheck } from "../lib/llm";

test("a rambling model reply is shown as its first word only", async () => {
  process.env.LLM_GATEWAY_URL = "http://gateway.test";
  global.fetch = jest.fn(async () => Response.json({ choices: [{ message: { content: "YES\nNO\nNO" } }] })) as unknown as typeof fetch;
  const out = await spotCheck(["note"], "t");
  expect(Array.isArray(out) && out[0].answer).toBe("YES");
});
