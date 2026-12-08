import assert from 'node:assert/strict';
import { test } from 'node:test';
import { PlanCache } from '../src/cache';
import { GOALS } from '../src/goals';
import { buildPrompt, parsePick } from '../src/llm';
import { groundRules, nameScore, tokens } from '../src/match';
import { describe, parseGoal } from '../src/rules';
import { El } from '../src/types';

const el = (ref: number, role: El['role'], name: string, context = '', extra: Partial<El> = {}): El => ({ ref, role, name, context, submit: false, testid: null, id: null, collapsed: false, ...extra });

test('goal parsing: cart goal', () => {
  const a = parseGoal(GOALS[0].text);
  assert.deepEqual(a.map((x) => x.kind), ['click', 'click', 'assert']);
  assert.equal(a[0].intent, 'add');
  assert.equal(a[0].context, 'Blue Mug');
  assert.equal(a[1].intent, 'cart');
  assert.equal(a[2].value, '$12.00');
  assert.equal(a[2].subject, 'total');
});

test('goal parsing: sign-in goal keeps commas inside quotes', () => {
  const a = parseGoal(GOALS[1].text);
  assert.deepEqual(a.map((x) => x.kind), ['click', 'fill', 'fill', 'click', 'assert']);
  assert.equal(a[1].value, 'demo@example.test');
  assert.equal(a[3].want, 'submit');
  assert.equal(a[4].value, 'Welcome back, Demo');
});

test('goal parsing: search expands to fill + click, count assertion', () => {
  const a = parseGoal(GOALS[2].text);
  assert.deepEqual(a.map((x) => x.kind), ['fill', 'click', 'assert']);
  assert.equal(a[0].value, 'tea');
  assert.equal(a[2].value, '2 products');
  assert.match(describe(a[0]), /type "tea"/);
});

test('goal parsing rejects unknown steps and goals with no check', () => {
  assert.throws(() => parseGoal('Dance wildly, then check that x is y'), /cannot understand/);
  assert.throws(() => parseGoal('Open the cart'), /check that/);
});

test('aliases: renamed labels still match the same intent', () => {
  assert.ok(nameScore('cart', 'Basket (2)') >= 0.9);
  assert.ok(nameScore('sign in', 'Log in') >= 0.9);
  assert.ok(nameScore('email', 'E-mail address') >= 0.5);
  assert.ok(nameScore('search', 'Find') >= 0.9);
  assert.equal(nameScore('cart', 'Notebook'), 0);
  assert.deepEqual(tokens('Cart (3)'), ['cart']);
});

test('grounding picks the nav cart, not an add-to-cart button', () => {
  const els = [el(0, 'button', 'Cart (0)'), el(1, 'button', 'Add to cart', 'Blue Mug'), el(2, 'button', 'Add to cart', 'Tea Tin')];
  const g = groundRules('button', 'cart', '', els);
  assert.equal(g.kind, 'found');
  if (g.kind === 'found') assert.equal(g.el.ref, 0);
});

test('grounding scopes by item context', () => {
  const els = [el(0, 'button', 'Add to cart', 'Blue Mug'), el(1, 'button', 'Add to cart', 'Tea Tin')];
  const g = groundRules('button', 'add', 'Tea Tin', els);
  assert.equal(g.kind === 'found' && g.el.ref, 1);
});

test('ambiguity is reported, not guessed', () => {
  const els = [el(0, 'button', 'Add to cart', 'Blue Mug'), el(1, 'button', 'Add to cart', 'Tea Tin')];
  const g = groundRules('button', 'add', '', els);
  assert.equal(g.kind, 'none');
});

test('hidden control falls back to a collapsed menu toggle', () => {
  const els = [el(0, 'button', 'Menu', '', { collapsed: true }), el(1, 'button', 'Shop')];
  const g = groundRules('button', 'cart', '', els);
  assert.equal(g.kind, 'disclosure');
});

test('submit grounding needs exactly one submit control', () => {
  assert.equal(groundRules('submit', 'submit', '', [el(0, 'button', 'Go', '', { submit: true })]).kind, 'found');
  assert.equal(groundRules('submit', 'submit', '', [el(0, 'button', 'A', '', { submit: true }), el(1, 'button', 'B', '', { submit: true })]).kind, 'none');
});

test('model answer is validated against the element list and role', () => {
  const a = parseGoal('Open the cart, and check that total is x')[0];
  const els = [el(0, 'textbox', 'Email'), el(1, 'button', 'Cart (0)')];
  assert.equal(parsePick('{"ref": 1}', els, a), 1);
  assert.equal(parsePick('{"ref": 0}', els, a), null);
  assert.equal(parsePick('{"ref": 9}', els, a), null);
  assert.equal(parsePick('sure! {"ref": 1} done', els, a), 1);
  assert.equal(parsePick('no json', els, a), null);
  assert.match(buildPrompt(a, els), /1: button "Cart \(0\)"/);
});

test('plan cache stores copies, counts hits, deletes', () => {
  const c = new PlanCache(null);
  const e = { key: 'g', goal: 'G', steps: [], recordedOn: 'original' as const, hits: 0, repairs: [], updatedAt: '' };
  c.put(e);
  e.goal = 'mutated';
  assert.equal(c.get('G')?.goal, 'G');
  c.hit('G');
  assert.equal(c.get('G')?.hits, 1);
  c.delete('G');
  assert.equal(c.get('G'), undefined);
});
