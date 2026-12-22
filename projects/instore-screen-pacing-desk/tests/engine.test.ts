import assert from 'node:assert/strict';
import { test } from 'node:test';
import { Engine, type CampaignRequest } from '../src/engine.js';
import { SCREENS, adCapacitySeconds } from '../src/network.js';

const req = (over: Partial<CampaignRequest> = {}): CampaignRequest => ({
  advertiser: 'Test', category: 'snacks', spotSeconds: 10, region: 'all', zone: 'checkout',
  dayparts: ['morning', 'midday', 'evening'], goal: { type: 'share_of_loop', percent: 100 }, exclusive: false, ...over,
});

const assertWithinCapacity = (e: Engine) => {
  for (const s of SCREENS)
    for (const d of ['morning', 'midday', 'evening'] as const)
      assert.ok(e.usedSeconds(s.id, d) <= adCapacitySeconds(s.vendorId), `${s.id} ${d} is oversold`);
};

test('capacity follows each vendor loop template', () => {
  assert.equal(adCapacitySeconds('northlight'), 80 * 60);
  assert.equal(adCapacitySeconds('brightaisle'), 120 * 30);
});

test('avails reports sold-out inventory and booking never oversells', () => {
  const e = new Engine();
  e.book(req());
  assert.equal(e.avails(req()).fitPlays, 0);
  assert.throws(() => e.book(req()), /nothing to book/);
  assertWithinCapacity(e);
});

test('exclusivity blocks the same category only', () => {
  const e = new Engine();
  e.book(req({ exclusive: true, goal: { type: 'plays', perDaypart: 10 } }));
  assert.ok(e.avails(req()).cells.every((c) => c.limit === 'exclusivity'));
  assert.ok(e.avails(req({ category: 'drinks', goal: { type: 'plays', perDaypart: 10 } })).cells.every((c) => c.limit === null));
});

test('an offline screen releases its plays and they are made good in the same store', () => {
  const e = new Engine();
  e.book(req({ goal: { type: 'plays', perDaypart: 50 } }));
  e.setOffline('N01-checkout', true);
  e.playNext();
  const made = e.lines.filter((l) => l.makeGood > 0);
  assert.equal(made.reduce((n, l) => n + l.makeGood, 0), 50);
  assert.ok(made.every((l) => l.screenId.startsWith('N01-') && l.screenId !== 'N01-checkout'));
});

test('every booked play ends up confirmed or owed', () => {
  const e = Engine.seeded();
  e.setOffline('N01-entrance', true);
  e.setOffline('S01-aisle', true);
  while (e.nextDaypart) {
    e.playNext();
    assertWithinCapacity(e);
  }
  for (const p of e.pacing()) {
    assert.equal(p.scheduled, 0);
    assert.equal(p.confirmed + p.owed, p.booked, p.advertiser);
  }
});

test('plays missed in the last daypart are owed', () => {
  const e = new Engine();
  e.book(req({ dayparts: ['evening'], goal: { type: 'plays', perDaypart: 20 } }));
  e.setOffline('N01-checkout', true);
  while (e.nextDaypart) e.playNext();
  assert.equal(e.pacing()[0]?.owed, 20);
});
