import assert from "node:assert/strict";
import type { AddressInfo } from "node:net";
import { after, before, test } from "node:test";
import { createApp } from "../src/server.ts";

delete process.env.LLM_GATEWAY_URL;
let server: Awaited<ReturnType<typeof createApp>>;
let base = "";

before(async () => {
  server = await createApp();
  await new Promise<void>((ok) => server.listen(0, ok));
  base = `http://127.0.0.1:${(server.address() as AddressInfo).port}`;
});
after(() => {
  server.closeAllConnections();
  server.close();
});

async function gql(session: string, query: string, variables?: Record<string, unknown>) {
  const r = await fetch(`${base}/graphql`, {
    method: "POST",
    headers: { "content-type": "application/json", "x-session": session },
    body: JSON.stringify({ query, variables }),
  });
  return (await r.json()) as { data?: any; errors?: { message: string }[] };
}

test("health and page", async () => {
  assert.equal((await (await fetch(`${base}/health`)).json()).ok, true);
  assert.match(await (await fetch(`${base}/`)).text(), /Freight invoice auditor/);
});

test("guided path over GraphQL", async () => {
  const s = "walk";
  const st = await gql(s, "{ state { notices { key text } lines { line } } }");
  const congestion = st.data.state.notices.find((n: { key: string }) => n.key === "congestion").text;
  assert.equal(st.data.state.lines.length, 11);
  const audit = await gql(s, "mutation { runAudit { totals { dispute review } feeds { repeatsDropped } } }");
  assert.equal(audit.data.runAudit.totals.dispute, 3640);
  assert.equal(audit.data.runAudit.totals.review, 400);
  const read = await gql(s, "mutation($t: String!) { readNotice(text: $t) { proposal { from to } } }", { t: congestion });
  assert.deepEqual(read.data.readNotice.proposal, { from: "2026-11-11", to: "2026-11-12" });
  const applied = await gql(s, 'mutation { applyException(approver: "R") { before after } }');
  assert.equal(applied.data.applyException.after, 4240);
  const draft = await gql(s, "mutation { draftDispute { checksPassed } }");
  assert.equal(draft.data.draftDispute.checksPassed, true);
  const refused = await gql(s, 'mutation { sendDispute(approver: "") { sent } }');
  assert.equal(refused.errors?.[0].message, "a person has to approve the dispute before it is sent");
  const sent = await gql(s, 'mutation { sendDispute(approver: "R") { simulated heldForReview } }');
  assert.equal(sent.data.sendDispute.simulated, true);
  assert.equal((await gql(s, "{ evaluation { passed } }")).data.evaluation.passed, true);
  assert.equal((await gql(s, "{ log { chainOk } }")).data.log.chainOk, true);
});

test("sessions do not share state", async () => {
  await gql("a", "mutation($t: String!) { readNotice(text: $t) { source } }", { t: "No empty return appointments on November 11, 2026." });
  const r = await gql("b", 'mutation { applyException(approver: "R") { after } }');
  assert.equal(r.errors?.[0].message, "there is no checked exception to apply");
});

test("bad requests", async () => {
  const r = await fetch(`${base}/graphql`, { method: "POST", body: "not json" });
  assert.equal(r.status, 400);
  const q = await gql("c", "{ nope }");
  assert.ok(q.errors?.length);
});
