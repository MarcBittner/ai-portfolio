import assert from "node:assert/strict";
import { test } from "node:test";
import { createApp } from "../src/app.ts";
import { generateAds } from "../src/data.ts";
import { runEval } from "../src/eval.ts";
import { checkText, templateText } from "../src/explain.ts";
import { decide, playbookFor } from "../src/playbook.ts";
import { stats } from "../src/schema.ts";
import { tagByRules } from "../src/tagger.ts";

delete process.env.LLM_GATEWAY_URL;
const by = (hook: string) => stats.find((s) => s.hook === hook)!;

test("data is reproducible", () => assert.deepEqual(generateAds(), generateAds()));

test("problem hooks win, offers lose, two founder ads are not enough to call", () => {
  assert.equal(by("problem").verdict, "winning");
  assert.equal(by("offer").verdict, "losing");
  assert.equal(by("founder_story").verdict, "not enough data");
});

test("an offer phrased as a question is an offer; an unknown line abstains", () => {
  assert.equal(tagByRules("Want 30% off today?").tag, "offer");
  assert.equal(tagByRules("Blue is a calm color.").tag, "unclear");
});

test("tagger regression gate, per hook", () => {
  for (const r of runEval()) {
    assert.ok(r.right >= 3, `${r.hook}: ${r.right}/${r.total}`);
    assert.equal(r.wrong, 0, r.hook);
  }
});

test("invented numbers and false winners are blocked; the template passes", () => {
  assert.match(checkText("Offer hooks have a ROAS of 9.9.", stats), /9\.9/);
  assert.match(checkText("Offer wins this week.", stats), /winner/);
  assert.equal(checkText(templateText(stats), stats), "");
});

test("a decision is remembered only for the session that made it", () => {
  const id = playbookFor("a", stats)[0]!.id;
  decide("a", id, true, stats);
  assert.equal(playbookFor("a", stats)[0]!.status, "approved");
  assert.equal(playbookFor("b", stats)[0]!.status, "proposed");
  assert.throws(() => decide("a", "nope", true, stats));
});

test("health and GraphQL over HTTP", async () => {
  const server = createApp(".").listen(0);
  const base = `http://127.0.0.1:${(server.address() as { port: number }).port}`;
  try {
    assert.equal((await fetch(`${base}/health`)).status, 200);
    const res = await fetch(`${base}/graphql`, {
      method: "POST",
      headers: { "content-type": "application/json" },
      body: JSON.stringify({ query: "mutation { explain { text source } }" }),
    });
    const body = (await res.json()) as any;
    assert.match(body.data.explain.source, /No model/);
  } finally {
    server.close();
  }
});
