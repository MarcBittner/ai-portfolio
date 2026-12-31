import { test } from 'node:test';
import assert from 'node:assert/strict';
import { run } from '../src/evening.js';
import { evening } from '../src/traffic.js';
import { TODAY, cleanRules, Limiter } from '../src/limiter.js';

const better = cleanRules({ device: { limit: 30 }, range: { on: true, limit: 20, count: 'wrong', stops: 'guests' }, account: { limit: 20 } });
const tight = cleanRules({ device: { limit: 8 }, range: { on: true, limit: 60 }, account: { limit: 30 } });

test('today the burst starves real shoppers', () => {
  const r = run(TODAY);
  assert.ok(r.shopper.noAnswer > 0);
  assert.equal(r.shopper.blocked, 0);
});

test('a better rule stops most bots, keeps the store app answering and blocks fewer shoppers than a tight one', () => {
  const b = run(better);
  const t = run(tight);
  assert.ok(b.bot.blocked > 0.9 * b.bot.sent);
  assert.equal(b.store.blocked + b.store.noAnswer, 0);
  assert.equal(b.shopper.noAnswer, 0);
  assert.ok(b.shopper.blocked < t.shopper.blocked);
  assert.ok(b.cardsReadByBots < run(TODAY).cardsReadByBots);
});

test('every check is accounted for', () => {
  const r = run(better);
  for (const k of [r.bot, r.shopper, r.store]) assert.equal(k.answered + k.blocked + k.noAnswer, k.sent);
  assert.equal(r.bot.sent + r.shopper.sent + r.store.sent, r.requests);
});

test('no rule reads the answer key', () => {
  const traffic = evening();
  const decide = (reqs) => {
    const l = new Limiter(better);
    return reqs.map((q) => l.check(q));
  };
  assert.deepEqual(decide(traffic.requests.map(({ kind, ...q }) => q)), decide(traffic.requests));
});

test('a window slides: the limit frees up again', () => {
  const l = new Limiter(cleanRules({ device: { limit: 2, windowSec: 10 } }));
  const at = (t) => l.check({ t, device: 'd', account: null, card: '1234567' });
  assert.deepEqual([at(0), at(1), at(2)], [null, null, 'device']);
  assert.equal(at(13), null);
});

test('rule values are checked and name the field', () => {
  assert.throws(() => cleanRules({ device: { limit: 0 } }), /device\.limit/);
  assert.throws(() => cleanRules({ range: { count: 'some' } }), /range\.count/);
  assert.throws(() => cleanRules({ account: { windowSec: 1.5 } }), /account\.windowSec/);
});
