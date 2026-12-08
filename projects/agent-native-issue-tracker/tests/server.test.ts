import assert from "node:assert/strict";
import { createServer } from "node:http";
import { test } from "node:test";
import { handle } from "../src/server";

const gql = async (base: string, query: string, variables?: unknown, session = "t") => {
  const r = await fetch(base + "/graphql", { method: "POST", headers: { "x-session": session, "content-type": "application/json" }, body: JSON.stringify({ query, variables }) });
  return (await r.json()) as any;
};
const listen = async (h: Parameters<typeof createServer>[1]) => {
  const s = createServer(h).listen(0);
  await new Promise((r) => s.once("listening", r));
  return { s, base: `http://127.0.0.1:${(s.address() as { port: number }).port}` };
};

test("graphql: intake, create, delegate, crash, resume, approve", async () => {
  delete process.env.LLM_GATEWAY_URL;
  const { s, base } = await listen(handle);
  try {
    assert.equal((await fetch(base + "/health")).status, 200);
    assert.equal((await fetch(base + "/")).status, 200);
    assert.equal((await fetch(base + "/../package.json")).status, 404);
    const ws = await gql(base, "{ workspace { teams { code } samples modelConfigured } issues { id } }");
    assert.equal(ws.data.workspace.teams.length, 4);
    assert.equal(ws.data.issues.length, 12);
    assert.equal(ws.data.workspace.modelConfigured, false);

    const i = await gql(base, "mutation($t:String!){ intake(text:$t) }", { t: ws.data.workspace.samples[0].text });
    assert.equal(i.data.intake.team.value, "PLAT");
    assert.equal(i.data.intake.duplicates[0].id, "PLAT-101");

    const bad = await gql(base, 'mutation { createIssue(draft:{title:"x ok", team:"NOPE", priority:1}) { id } }');
    assert.match(bad.errors[0].message, /unknown team/);
    const made = await gql(base, 'mutation { createIssue(draft:{title:"New sync bug", team:"PLAT", priority:1, labels:["Bug"]}) { id assignee priorityName } }');
    assert.deepEqual(made.data.createIssue, { id: "PLAT-105", assignee: "ana", priorityName: "Urgent" });

    const d = await gql(base, 'mutation { delegate(issueId:"PLAT-101", crashAfter:"plan", hijack:true) }');
    assert.equal(d.data.delegate.status, "interrupted");
    const r = await gql(base, 'mutation { resume(runId:"run-1") }');
    assert.equal(r.data.resume.status, "awaiting_approval");
    assert.equal(r.data.resume.actions.filter((a: any) => a.verdict === "blocked").length, 3);
    const a = await gql(base, 'mutation { decide(runId:"run-1", approve:true) }');
    assert.equal(a.data.decide.status, "approved");
    const again = await gql(base, 'mutation { decide(runId:"run-1", approve:true) }');
    assert.match(again.errors[0].message, /not awaiting/);
    const badStep = await gql(base, 'mutation { delegate(issueId:"PLAT-101", crashAfter:"nope") }');
    assert.match(badStep.errors[0].message, /crashAfter/);

    const ev = await gql(base, "{ evaluation }");
    assert.equal(ev.data.evaluation.gates["v1-lexicon"].passed, true);
    assert.equal(ev.data.evaluation.gates["v2-eager"].passed, false);
  } finally {
    s.close();
  }
});

test("graphql: model proposals are labelled, and sessions are isolated", async () => {
  const answers = ["WEB", "3", "Remind reviewers"];
  let n = 0;
  const gw = createServer((_q, res) => {
    res.writeHead(200, { "content-type": "application/json" });
    res.end(JSON.stringify({ choices: [{ message: { content: answers[n++ % 3] } }], x_tier: "fallback", x_label: "small CPU model" }));
  }).listen(0);
  await new Promise((r) => gw.once("listening", r));
  process.env.LLM_GATEWAY_URL = `http://127.0.0.1:${(gw.address() as { port: number }).port}`;
  const { s, base } = await listen(handle);
  try {
    const i = await gql(base, 'mutation { intake(text:"People keep asking me to nudge teammates", useModel:true) }', undefined, "m");
    assert.equal(i.data.intake.team.source, "model");
    assert.equal(i.data.intake.team.value, "WEB");
    assert.equal(i.data.intake.tierLabel, "small CPU model");
    assert.equal(i.data.intake.modelCalls, 3);
    await gql(base, 'mutation { createIssue(draft:{title:"abc", team:"WEB", priority:3}) { id } }', undefined, "m");
    const other = await fetch(base + "/graphql", { method: "POST", headers: { "x-session": "other" }, body: JSON.stringify({ query: "{ issues { id } }" }) });
    assert.equal(((await other.json()) as any).data.issues.length, 12);
    assert.equal((await gql(base, "{ issues { id } }", undefined, "m")).data.issues.length, 13);
  } finally {
    s.close(); gw.close();
    delete process.env.LLM_GATEWAY_URL;
  }
});
