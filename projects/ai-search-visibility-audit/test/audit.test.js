import test from 'node:test';
import assert from 'node:assert/strict';
import { audit, brief } from '../src/audit.js';
import { parseRobots, access } from '../src/robots.js';
import { checkJsonLd } from '../src/jsonld.js';
import { ROBOTS } from '../src/data.js';

test('a named bot group replaces the * group', () => {
  const g = parseRobots('User-agent: *\nDisallow: /\n\nUser-agent: ClaudeBot\nDisallow: /private');
  assert.equal(access(g, 'ClaudeBot', '/guides/a').allowed, true);
  assert.equal(access(g, 'Googlebot', '/guides/a').allowed, false);
});

test('longest rule wins and Allow wins a tie', () => {
  const g = parseRobots('User-agent: *\nDisallow: /g\nAllow: /g/open\nDisallow: /x\nAllow: /x');
  assert.equal(access(g, 'GPTBot', '/g/open/1').allowed, true);
  assert.equal(access(g, 'GPTBot', '/g/shut').allowed, false);
  assert.equal(access(g, 'GPTBot', '/x').allowed, true);
});

test('wildcards and end anchors, and no runaway on many stars', () => {
  const g = parseRobots('User-agent: *\nDisallow: /*.pdf$');
  assert.equal(access(g, 'x', '/a/b.pdf').allowed, false);
  assert.equal(access(g, 'x', '/a/b.pdf?x').allowed, true);
  const many = parseRobots(`User-agent: *\nDisallow: /${'*a'.repeat(3000)}b`);
  assert.equal(access(many, 'x', `/${'a'.repeat(5000)}`).allowed, true);
});

test('JSON-LD: broken JSON, missing fields, nested types, valid', () => {
  assert.match(checkJsonLd('{"a":1,}').problems[0], /Not valid JSON/);
  const bad = checkJsonLd('{"@context":"https://schema.org","@type":"Product","name":"n","offers":{"@type":"Offer","price":"1"}}');
  assert.deepEqual(bad.problems, ['Offer needs "priceCurrency".']);
  assert.equal(checkJsonLd('{"@context":"https://schema.org","@type":"Organization","name":"n"}').ok, true);
  assert.equal(checkJsonLd('null').ok, false);
});

test('each question gets the action its page state calls for', () => {
  const by = Object.fromEntries(audit().rows.map((r) => [r.id, r]));
  assert.equal(by.q1.action, 'unblock');
  assert.deepEqual(by.q1.blocked, ['PerplexityBot']);
  assert.equal(by.q5.action, 'unblock');
  assert.equal(by.q9.action, 'render');
  assert.equal(by.q11.action, 'create');
  assert.equal(by.q8.action, 'earn');
  assert.equal(by.q13.action, 'keep');
  assert.equal(by.q14.action, 'optimize');
});

test('fixing robots.txt and rendering raises what can be read, never what is cited', () => {
  const before = audit();
  const after = audit({ robots: 'User-agent: *\nDisallow: /cart', serverRender: true });
  assert.ok(after.summary.answerable > before.summary.answerable);
  assert.equal(after.summary.technical, 0);
  assert.equal(after.summary.cited, before.summary.cited);
});

test('blocking the training bot alone changes no answer', () => {
  const open = audit({ robots: '' });
  const training = audit({ robots: 'User-agent: GPTBot\nDisallow: /' });
  assert.equal(training.summary.answerable, open.summary.answerable);
  assert.notEqual(ROBOTS, '');
});

test('the brief names the rule, the missing terms and valid JSON', () => {
  assert.match(brief('q1'), /Let PerplexityBot read \/guides\/lead-in-tap-water \(robots\.txt says "Disallow: \/guides\/"\)/);
  assert.match(brief('q11'), /\(new\)/);
  const text = brief('q9');
  assert.match(text, /words arrive without JavaScript/);
  assert.doesNotThrow(() => JSON.parse(text.split('(replace the [brackets])\n')[1].split('\n\nHow we')[0]));
  assert.equal(brief('nope'), null);
});
