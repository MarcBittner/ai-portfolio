import assert from 'node:assert/strict';
import { test } from 'node:test';
import { buildApp } from '../src/app.js';

const proof = { eventId: 'e1', screenId: 'N01-entrance', campaignId: 'C1', daypart: 'morning', plays: 5 };
const post = (app: ReturnType<typeof buildApp>, vendor: string, payload: object) =>
  app.inject({ method: 'POST', url: `/vendor/${vendor}/proof-of-play`, payload });

test('a repeated proof of play is counted once', async () => {
  const app = buildApp();
  assert.equal((await post(app, 'northlight', proof)).statusCode, 201);
  assert.deepEqual((await post(app, 'northlight', proof)).json(), { result: 'duplicate' });
  const state = (await app.inject('/api/state')).json();
  assert.equal(state.pacing[0].confirmed, 5);
});

test('the contract rejects other vendors, unknown fields, future dayparts and over-reporting', async () => {
  const app = buildApp();
  assert.equal((await post(app, 'brightaisle', proof)).statusCode, 409);
  assert.equal((await post(app, 'northlight', { ...proof, extra: 1 })).statusCode, 400);
  assert.equal((await post(app, 'northlight', { ...proof, plays: '5' })).statusCode, 400);
  assert.equal((await post(app, 'northlight', { ...proof, daypart: 'evening' })).statusCode, 409);
  assert.equal((await post(app, 'northlight', { ...proof, plays: 100000 })).statusCode, 409);
  assert.equal((await post(app, 'nobody', proof)).statusCode, 400);
});

test('delivery intent lists only the vendor screens', async () => {
  const app = buildApp();
  const body = (await app.inject('/vendor/brightaisle/delivery-intent?daypart=morning')).json();
  assert.equal(body.loopSeconds, 120);
  assert.deepEqual([...new Set(body.screens.map((s: { screenId: string }) => s.screenId.slice(0, 3)))], ['N03', 'S02', 'S03']);
});

test('the screen is served', async () => {
  const app = buildApp();
  for (const url of ['/', '/app.js', '/style.css', '/health']) assert.equal((await app.inject(url)).statusCode, 200, url);
});
