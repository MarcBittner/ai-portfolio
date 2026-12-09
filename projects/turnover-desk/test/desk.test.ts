import assert from "node:assert/strict";
import { readFileSync } from "node:fs";
import test from "node:test";
import { App } from "aws-cdk-lib";
import { Match, Template } from "aws-cdk-lib/assertions";
import { Code } from "aws-cdk-lib/aws-lambda";
import { TurnoverDeskStack } from "../infra/stack.ts";
import { HOMES } from "../src/domain.ts";
import { evaluate } from "../src/eval.ts";
import { execute } from "../src/graphql.ts";
import { type Chat, parseReading, readMessage } from "../src/model.ts";
import { datadogMonitors } from "../src/ops.ts";
import { decide } from "../src/policy.ts";
import { Desk } from "../src/runtime.ts";

const says = (o: object): Chat => async () => ({ text: JSON.stringify(o), tier: "fallback", label: "test model" });
const offline: Chat = async () => ({ text: "", tier: "offline", label: "off" });
const reading = { category: "question" as const, summary: "", evidence: "", reply: "" };

test("a hazard overrides whatever the model said", () => {
  const d = decide("I smell gas, no rush", { ...reading, reply: "Enjoy your stay" }, HOMES[0]!);
  assert.equal(d.category, "safety");
  assert.equal(d.urgency, "emergency");
  assert.match(d.reply, /911/);
});

test("a reply that promises money is replaced and billing waits for a person", () => {
  const d = decide("charged twice", { ...reading, category: "billing", reply: "You will get a full refund." }, HOMES[0]!);
  assert.doesNotMatch(d.reply, /refund/);
  assert.equal(d.needsApproval, true);
});

test("model output is validated before it is used", async () => {
  assert.match(parseReading('{"category":"party","evidence":"hi"}', "hi").why!, /invented/);
  assert.match(parseReading('{"category":"wifi","evidence":"router smashed"}', "wifi is slow").why!, /never wrote/);
  const r = await readMessage("wifi is slow", says({ category: "wifi", evidence: "wifi is slow" }), "t");
  assert.equal(r.source, "model (test model)");
  assert.equal((await readMessage("wifi is slow", offline, "t")).source, "keyword rules");
});

test("outage: three attempts, dead letter, monitor fires, redrive recovers once", async () => {
  const desk = new Desk(offline, "t");
  desk.outage = true;
  await desk.receive({ id: "m1", homeId: "H-12", text: "toilet clogged" });
  assert.equal(desk.metrics().failures, 3);
  assert.equal(desk.dlq.length, 1);
  assert.ok(desk.monitors()[0]!.firing);
  desk.outage = false;
  await desk.redrive();
  await desk.receive({ id: "m1", homeId: "H-12", text: "toilet clogged" });
  assert.equal(desk.orders.size, 1);
  assert.equal(desk.monitors()[0]!.firing, false);
});

test("GraphQL: report, approve once, reject bad input", async () => {
  const desk = new Desk(offline, "t");
  await execute(desk, 'mutation{ report(id:"a", homeId:"H-12", text:"sink leaking"){ outage } }');
  assert.equal(desk.orders.get("a")!.status, "awaiting_approval");
  await execute(desk, 'mutation{ approve(id:"a"){ outage } }');
  assert.equal(desk.orders.get("a")!.status, "dispatched");
  assert.ok((await execute(desk, 'mutation{ approve(id:"a"){ outage } }')).errors);
  assert.ok((await execute(desk, 'mutation{ report(id:"b", homeId:"nope", text:"x"){ outage } }')).errors);
});

test("eval gate passes offline and a broken reader fails it", async () => {
  assert.equal((await evaluate()).pass, true);
  assert.equal((await evaluate(says({ category: "question", evidence: "the" }))).pass, false);
});

test("stack: dead-letter redrive, partial batch failures, authorised route, alarms", () => {
  const t = Template.fromStack(new TurnoverDeskStack(new App(), "T", { code: Code.fromInline("x") }));
  t.hasResourceProperties("AWS::SQS::Queue", { RedrivePolicy: Match.objectLike({ maxReceiveCount: 3 }) });
  t.hasResourceProperties("AWS::Lambda::EventSourceMapping", { FunctionResponseTypes: ["ReportBatchItemFailures"] });
  t.hasResourceProperties("AWS::ApiGatewayV2::Route", { AuthorizationType: "AWS_IAM" });
  t.resourceCountIs("AWS::CloudWatch::Alarm", 2);
  t.hasResourceProperties("AWS::CloudWatch::Alarm", { MetricName: "triage_failed" });
});

test("every monitor points at a runbook section that exists", () => {
  const book = readFileSync(new URL("../docs/runbook.md", import.meta.url), "utf8");
  for (const m of datadogMonitors()) assert.ok(book.includes(`## ${m.message.match(/#([\w-]+)/)![1]}`));
});
