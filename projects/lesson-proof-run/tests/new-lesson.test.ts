import { afterEach, expect, test } from "bun:test";
import { writeNew } from "../src/server/model.ts";

let stop = () => {};
afterEach(() => { stop(); delete process.env.LLM_GATEWAY_URL; });

/** Refuses what the shared gateway refuses: an answer of more than 1024 tokens. */
function gatewayThatSays(content: string) {
  const asked: { max_tokens: number; messages: { content: string }[] }[] = [];
  const server = Bun.serve({ port: 0, async fetch(req) {
    const b = await req.json();
    asked.push(b);
    if (b.max_tokens > 1024) return Response.json({ detail: "max_tokens" }, { status: 422 });
    return Response.json({ choices: [{ message: { content } }], x_label: "stand-in" });
  } });
  stop = () => server.stop(true);
  process.env.LLM_GATEWAY_URL = `http://127.0.0.1:${server.port}`;
  return asked;
}

// What a small model really answered on 2026-12-24 when it was asked for adding in grade 2.
const REAL = `{"blocks": [{"say": "Six times eight is forty-eight.", "show": "6 × 8 = 48"}], "practice": [{"question": "How many horses are in total if there are six black horses and eight white horses?", "choices": ["14", "16", "24"], "answer": "24", "calculation": "6 × 8", "hint": "Remember, we add the number of black and white horses together.", "steps": ["6 × 8 = 48"]}]}`;

test("a new lesson is asked for within the limit of the gateway and proved with the same rules", async () => {
  const asked = gatewayThatSays("Here it is:\n```json\n" + REAL + "\n```");
  const r = await writeNew("adding", 2, "horses", "v1");
  expect(asked.length).toBe(1);
  expect(r.label).toBe("stand-in");
  expect(r.report.verdict).toBe("failed");
  expect(r.report.lines.find((l) => l.id === "p1.answer")).toMatchObject({ verdict: "wrong" });
});

test("an answer that is no lesson is thrown away with a reason", async () => {
  gatewayThatSays("I cannot do that.");
  await expect(writeNew("adding", 2, "horses", "v1")).rejects.toThrow("asked shape");
});
