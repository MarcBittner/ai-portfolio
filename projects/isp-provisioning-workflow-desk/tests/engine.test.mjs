import assert from 'node:assert/strict';
import { test } from 'node:test';

import { DISCOVERED, broken, draft, handover, nextFix, run, runOne, SUBSCRIBERS } from '../src/desk/static/engine.js';

const fixAll = (event, net = DISCOVERED) => {
  let d = draft(event);
  for (let i = 0; i < 20; i += 1) {
    const fix = nextFix(event, d, net);
    if (!fix) return d;
    d = fix.design;
  }
  throw new Error('fixes never end');
};

test('the first draft leaves subscribers broken and the fixes leave none', () => {
  for (const event of ['install', 'suspend', 'upgrade']) {
    assert.ok(broken(run(event, draft(event), DISCOVERED)) > 0, event);
    assert.equal(broken(run(event, fixAll(event), DISCOVERED)), 0, event);
  }
});

test('billing before the line works bills a dead line', () => {
  const sub = SUBSCRIBERS.find((s) => s.quirk === 'cpe-off');
  assert.equal(runOne('install', draft('install'), DISCOVERED, sub).problem, 'billed but has no service');
  const after = runOne('install', fixAll('install'), DISCOVERED, sub);
  assert.equal(after.verdict, 'clean-stop');
});

test('a technician ticket waits without billing', () => {
  const d = { ...fixAll('install'), dsl: 'technician' };
  const sub = SUBSCRIBERS.find((s) => s.id === 'S-108');
  assert.equal(runOne('install', d, DISCOVERED, sub).verdict, 'waiting');
  assert.match(handover('install', d, DISCOVERED), /technician ticket/);
});

test('a suspended subscriber with an open session needs it dropped', () => {
  const d = fixAll('suspend');
  const kept = { ...d, steps: d.steps.filter((s) => s !== 'disconnect') };
  assert.ok(run('suspend', kept, DISCOVERED).some((r) => r.problem.includes('open session')));
});

test('no suggested fix ever leaves more subscribers broken', () => {
  for (const event of ['install', 'suspend', 'upgrade']) {
    let d = draft(event);
    for (let fix = nextFix(event, d, DISCOVERED); fix; fix = nextFix(event, d, DISCOVERED)) {
      assert.ok(broken(run(event, fix.design, DISCOVERED)) <= broken(run(event, d, DISCOVERED)), fix.label);
      d = fix.design;
    }
  }
});

test('a message sent before the line test is not a clean stop', () => {
  const d = fixAll('install');
  const late = { ...d, steps: [...d.steps.filter((s) => s !== 'verify'), 'verify'] };
  const sub = SUBSCRIBERS.find((s) => s.quirk === 'cpe-off');
  assert.equal(runOne('install', late, DISCOVERED, sub).problem, 'was told it worked, it did not');
});
