import { describe, expect, it } from 'vitest';
import { POST as cancel } from '../app/api/cancel/route';
import { POST as sync } from '../app/api/sync/route';
import { DEFAULT_STAY } from '../shared/catalog';
import { cancelOneNight, formatNight, nights, openSites, placeAlert, seedState } from '../shared/domain';

const alert = (id: string, slug = 'cedar-hollow') => ({ id, slug, ...DEFAULT_STAY });

describe('dates', () => {
  it('counts nights without the check-out day', () => {
    expect(nights('2027-07-09', '2027-07-11')).toEqual(['2027-07-09', '2027-07-10']);
  });
  it('rejects bad or long ranges', () => {
    expect(nights('2027-07-11', '2027-07-09')).toEqual([]);
    expect(nights('2027-02-30', '2027-03-02')).toEqual([]);
    expect(nights('2027-07-01', '2027-07-20')).toEqual([]);
  });
  it('shows the same night in every device time zone', () => {
    const before = process.env.TZ;
    for (const zone of ['America/Los_Angeles', 'Asia/Tokyo']) {
      process.env.TZ = zone;
      expect(formatNight('2027-07-09')).toBe('Fri, Jul 9');
    }
    process.env.TZ = before;
  });
});

describe('alerts', () => {
  it('sends a message only when the whole stay is open', () => {
    const state = seedState();
    expect(placeAlert(state, alert('alert-one'))).toBe('added');
    cancelOneNight(state);
    expect(state.notices).toHaveLength(0);
    cancelOneNight(state);
    expect(state.notices).toHaveLength(1);
    expect(state.alerts[0]).toMatchObject({ status: 'offered', site: 'A1' });
    expect(openSites(state, 'cedar-hollow', nights(DEFAULT_STAY.checkIn, DEFAULT_STAY.checkOut))).toEqual([]);
  });

  it('serves campers in the order they asked, one site each', () => {
    const state = seedState();
    placeAlert(state, alert('alert-first'));
    placeAlert(state, { ...alert('alert-second'), checkOut: '2027-07-10' });
    cancelOneNight(state);
    expect(state.alerts.map((a) => a.status)).toEqual(['waiting', 'offered']);
    cancelOneNight(state);
    cancelOneNight(state);
    expect(state.alerts[0].status).toBe('offered');
    expect(state.alerts[0].site).not.toBe(state.alerts[1].site);
  });

  it('makes one alert from a request sent twice', () => {
    const state = seedState();
    expect(placeAlert(state, alert('alert-one'))).toBe('added');
    expect(placeAlert(state, alert('alert-one'))).toBe('duplicate');
    expect(state.alerts).toHaveLength(1);
  });

  it('refuses an alert for dates that are open', () => {
    expect(placeAlert(seedState(), alert('alert-one', 'sage-flat'))).toBe('open');
  });
});

describe('api', () => {
  const post = (visitor: string, body?: unknown) =>
    new Request('http://test/api', { method: 'POST', headers: { 'x-visitor': visitor }, body: body ? JSON.stringify(body) : undefined });

  it('keeps visitors apart', async () => {
    const mine = await (await sync(post('visitor-one', { requests: [alert('alert-one')] }))).json();
    expect(mine.alerts).toHaveLength(1);
    expect((await cancel(post('visitor-two'))).status).toBe(409);
  });

  it('rejects a body that is not a list of requests', async () => {
    expect((await sync(post('visitor-one', { requests: 'x' }))).status).toBe(422);
  });
});
