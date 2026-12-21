import assert from "node:assert/strict";
import { test } from "node:test";
import { createApp } from "../src/app";

test("api: ask, run gate, promote a trace into the suite", async () => {
  const app = await createApp(async () => ({ text: "Pure functions are predictable.", tier: "model", label: "stub" }));
  await app.listen(0);
  const base = (await app.getUrl()).replace("[::1]", "127.0.0.1");
  const post = (p: string, b: object) => fetch(base + p, { method: "POST", headers: { "content-type": "application/json" }, body: JSON.stringify(b) }).then((r) => r.json());

  const a: any = await post("/api/ask", { input: "What is a pure function?" });
  assert.equal(a.action, "answer");
  assert.match(a.answer, /\[kb1\]/);

  const st: any = await fetch(base + "/api/state").then((r) => r.json());
  const before = st.cases.length;
  const p: any = await post("/api/evals/cases", { traceId: st.traces[0].id, expectAction: "answer" });
  assert.equal(p.cases, before + 1);

  const g: any = await post("/api/evals/run", { config: { grounding: false } });
  assert.equal(g.verdict, "block");
  await app.close();
});
