import assert from 'node:assert/strict';
import { test } from 'node:test';
import { createDesk } from '../src/desk.ts';
import { draftFlow, liveFlow } from '../src/flow.ts';
import { agentFor } from '../src/routing.ts';
import { runTests } from '../src/tests-calls.ts';

const failing = async (flow: ReturnType<typeof liveFlow>) => (await runTests(flow)).filter((r) => !r.pass).map((r) => r.name);

test('every branch of both flows points at a block that exists', () => {
  for (const flow of [liveFlow(), draftFlow()]) {
    const ids = new Set(flow.Actions.map((a) => a.Identifier));
    assert.ok(ids.has(flow.StartAction));
    for (const a of flow.Actions) {
      const t = a.Transitions;
      for (const next of [t.NextAction, ...(t.Conditions ?? []).map((c) => c.NextAction), ...(t.Errors ?? []).map((e) => e.NextAction)]) {
        if (next) assert.ok(ids.has(next), `${a.Identifier} -> ${next}`);
      }
    }
  }
});

test('the live flow passes all test calls and the waiting change fails three', async () => {
  assert.deepEqual(await failing(liveFlow()), []);
  assert.deepEqual(await failing(draftFlow()), ['Spanish caller asks for a person', 'Claims system is slow', 'Claims system is down, Spanish caller']);
});

test('publishing is refused until both branches are rewired, then can be rolled back', async () => {
  const desk = await createDesk();
  await assert.rejects(desk.publish(), /stays out of production/);
  desk.rewire('lookup', 'error', 'pick-queue');
  await assert.rejects(desk.publish());
  desk.rewire('pick-queue', 'es', 'queue-es');
  await desk.publish();
  assert.equal(desk.state().liveVersion, 8);
  assert.throws(() => desk.rewire('lookup', 'error', 'end'), /published/);
  desk.rollback();
  assert.equal(desk.state().liveVersion, 7);
});

test('a held payment reaches an agent with the claim on screen', async () => {
  const desk = await createDesk();
  const call = await desk.call({ phone: '+15550100103', language: '1', choice: '1', system: 'up', open: true, flow: 'live' });
  assert.equal(call.screenPop?.claimId, 'UC-40391');
  assert.equal(call.screenPop?.holdReason, 'identity document missing');
  desk.wrap(call.screenPop!.contactId, 'Documents requested');
  assert.equal(desk.state().records[0].disposition, 'Documents requested');
});

test('a slow claims system is retried once and then sent to a person', async () => {
  const desk = await createDesk();
  const call = await desk.call({ phone: '+15550100101', language: '1', choice: '1', system: 'slow', open: true, flow: 'live' });
  assert.deepEqual(call.logs.map((l) => l.level), ['WARN', 'WARN', 'ERROR']);
  assert.equal(call.outcome, 'queued');
});

test('calls on the waiting change are not recorded', async () => {
  const desk = await createDesk();
  const before = desk.state().metrics.contacts;
  const call = await desk.call({ phone: '+15550100101', language: '1', choice: '1', system: 'down', open: true, flow: 'draft' });
  assert.equal(call.outcome, 'dropped');
  assert.equal(desk.state().metrics.contacts, before);
});

test('bilingual agents take Spanish calls and only overflow to English', () => {
  assert.equal(agentFor('claims-es', 0), 'A. Salazar');
  assert.notEqual(agentFor('claims-en', 2), 'A. Salazar');
});

test('the CloudFormation template carries the flow and takes the Lambda ARN per stage', async () => {
  const content = (await createDesk()).cfn().Resources.BenefitsLineFlow.Properties.Content['Fn::Sub'];
  assert.ok(content.includes('${ClaimLookupArn}'));
  assert.equal(JSON.parse(content).StartAction, 'language');
});
