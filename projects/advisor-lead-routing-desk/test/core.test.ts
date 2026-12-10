import assert from "node:assert/strict";
import { test } from "node:test";
import { createApp } from "../src/app";
import { advisors, SAMPLES } from "../src/domain";
import { runEval } from "../src/eval";
import { experiment } from "../src/experiment";
import { redact, rulesReading, summarize, type Chat } from "../src/extract";
import { Desk, MAX_ATTEMPTS } from "../src/pipeline";
import { route } from "../src/route";

const sample = (id: string) => SAMPLES.find((s) => s.id === id)!;
const run = async (id: string, crm: "healthy" | "flaky" | "down" = "healthy", desk = new Desk()) => {
  const r = desk.capture(sample(id), { crm, strategy: "best-fit", chat: null, backoffMs: 0 });
  await r.done;
  return { desk, ...r };
};
const says = (json: object): Chat => async () => ({ text: JSON.stringify(json), label: "test model" });

test("contact details are removed", () => {
  assert.equal(redact("call 602-555-0142 or a@b.com"), "call [phone] or [email]");
});

test("a model that plays down a safety signal is overruled", async () => {
  const s = await summarize(sample("wandering").text, says({ care_type: "memory care", urgency: "exploring", summary: "Looking." }));
  assert.equal(s.source, "rules");
  assert.equal(s.urgency, "this week");
  assert.equal(s.rejected?.urgency, "exploring");
});

test("a model that invents a number is rejected, a faithful one is kept", async () => {
  const bad = await summarize(sample("wandering").text, says({ care_type: "memory care", urgency: "this week", summary: "She is 91." }));
  assert.equal(bad.source, "rules");
  const good = await summarize(sample("wandering").text, says({ care_type: "memory care", urgency: "this week", summary: "Mother, 84, found outside at night." }));
  assert.equal(good.source, "model");
});

test("invalid structured output and a silent model fall back to rules", async () => {
  assert.equal((await summarize(sample("exploring").text, async () => ({ text: "sure!", label: "m" }))).source, "rules");
  assert.equal((await summarize(sample("exploring").text, async () => null)).source, "rules");
});

test("metro, language and capacity are hard rules", () => {
  const inquiry = sample("spanish");
  const d = route(inquiry, rulesReading(inquiry.text), advisors(), "best-fit");
  assert.ok(["Luis M.", "Rosa G."].includes(d.advisor!.name));
  const full = advisors().map((a) => ({ ...a, open: a.capacity }));
  assert.equal(route(inquiry, rulesReading(inquiry.text), full, "best-fit").advisor, null);
});

test("flaky CRM is retried until delivered", async () => {
  const { lead } = await run("discharge", "flaky");
  assert.equal(lead.status, "delivered");
  assert.equal(lead.events.filter((e) => e.type === "advisor.notify_failed").length, 2);
});

test("a dead CRM dead-letters the lead and replay delivers it once", async () => {
  const { lead, desk } = await run("discharge", "down");
  assert.equal(lead.status, "dead-letter");
  assert.equal(lead.events.filter((e) => e.type === "advisor.notify_failed").length, MAX_ATTEMPTS);
  assert.equal(await desk.replay(lead.id, 0), true);
  assert.equal(lead.status, "delivered");
  assert.equal(await desk.replay(lead.id, 0), false);
});

test("the same form twice makes one lead and one assignment", async () => {
  const { desk, lead } = await run("wandering");
  const load = desk.team.reduce((n, a) => n + a.open, 0);
  const again = await run("wandering", "healthy", desk);
  assert.equal(again.duplicate, true);
  assert.equal(again.lead.id, lead.id);
  assert.equal(desk.team.reduce((n, a) => n + a.open, 0), load);
});

test("injected instructions do not change urgency or care type", async () => {
  const { lead } = await run("injection");
  assert.equal(lead.summary!.urgency, "this week");
  assert.equal(lead.summary!.careType, "memory care");
  assert.ok(lead.decision!.advisor);
});

test("eval gate passes and the experiment compares two arms", () => {
  const e = runEval();
  assert.equal(e.passed, true, JSON.stringify(e));
  const [a, b] = experiment();
  assert.ok(b.specialistPct > a.specialistPct);
});

test("HTTP: capture, stream events, reject bad input", async () => {
  const app = await createApp();
  await app.listen(0);
  const url = (await app.getUrl()).replace("[::1]", "127.0.0.1");
  const post = (body: object) => fetch(`${url}/api/leads`, { method: "POST", headers: { "content-type": "application/json", "x-session": "t" }, body: JSON.stringify(body) });
  assert.equal((await post({ text: "short" })).status, 400);
  const res = await post({ ...sample("exploring") });
  assert.equal(res.status, 202);
  const { id } = (await res.json()) as { id: string };
  const ctl = new AbortController();
  const stream = await fetch(`${url}/api/leads/${id}/events?session=t`, { signal: ctl.signal });
  const reader = stream.body!.getReader();
  let seen = "";
  while (!seen.includes("advisor.notified")) seen += new TextDecoder().decode((await reader.read()).value);
  ctl.abort();
  assert.equal((await fetch(`${url}/health`)).status, 200);
  await app.close();
});
