const test = require('node:test');
const assert = require('node:assert');
const { BIDDERS, decide } = require('../plugin/auction.js');

test('the highest bid that is on time and above the floor wins', () => {
  const r = decide(BIDDERS, 800, 1);
  assert.equal(r.winner.name, 'Harbor Media');
  assert.deepEqual(r.rows.map((x) => x.status), ['lost', 'won', 'too late', 'below floor']);
  assert.equal(r.waited, 800);
});

test('a longer timeout lets the slow bidder win and costs the wait', () => {
  const r = decide(BIDDERS, 1500, 1);
  assert.equal(r.winner.name, 'Slowpoke Network');
  assert.equal(r.waited, 1400);
});

test('no bid above the floor leaves the house ad', () => {
  assert.equal(decide(BIDDERS, 800, 10).winner, null);
});
