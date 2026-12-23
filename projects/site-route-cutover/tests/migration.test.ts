import { beforeEach, describe, expect, it } from 'vitest';
import { DEMO_EMAIL, DEMO_PASSWORD, chargeToday } from '../lib/members';
import { State, authenticate, bucket, changePlan, failing, initialState, retire, setAlsoWriteOld, setTraffic, sideFor, simulate } from '../lib/migration';
import { NEW_COOKIE, OLD_COOKIE, issue, read } from '../lib/session';

let s: State;
beforeEach(() => {
  s = initialState();
});

describe('sessions across old and new pages', () => {
  it('new pages accept an old sign-in', () => {
    expect(read('new', issue('old', DEMO_EMAIL, false))).toBe(DEMO_EMAIL);
  });
  it('old pages see a new sign-in only when the old cookie is written too', () => {
    expect(read('old', issue('new', DEMO_EMAIL, false))).toBeNull();
    expect(read('old', issue('new', DEMO_EMAIL, true))).toBe(DEMO_EMAIL);
  });
  it('rejects changed and expired cookies', () => {
    const jar = issue('new', DEMO_EMAIL, false, 0);
    expect(read('new', jar, 1)).toBe(DEMO_EMAIL);
    expect(read('new', jar)).toBeNull();
    expect(read('new', { [NEW_COOKIE]: jar[NEW_COOKIE] + 'x' }, 1)).toBeNull();
    expect(read('old', { [OLD_COOKIE]: `${DEMO_EMAIL}|forged` })).toBeNull();
  });
});

describe('traffic', () => {
  it('blocks sign-in until old pages accept the session, then moves it', () => {
    expect(setTraffic(s, 'signin', 50)).toContain('stays at 0%');
    setAlsoWriteOld(s, true);
    expect(failing(s, 'signin')).toEqual([]);
    expect(setTraffic(s, 'signin', 50)).toContain('moved to 50%');
    expect(setAlsoWriteOld(s, false)).toContain('Keep writing');
    expect(setTraffic(s, 'signin', 0)).toContain('rolled back');
  });
  it('keeps a visitor on the same side as traffic grows', () => {
    const r = { ...s.routes[0] };
    const newAt = (pct: number) => Array.from({ length: 300 }, (_, i) => `v${i}`).filter((v) => sideFor({ ...r, traffic: pct }, v) === 'new');
    expect(newAt(50)).toEqual(expect.arrayContaining(newAt(10)));
    expect(bucket('v1')).toBe(bucket('v1'));
  });
  it('removes an old page only at 100 percent, and then cannot roll back', () => {
    expect(retire(s, 'plans')).toContain('send 100%');
    setTraffic(s, 'plans', 100);
    expect(retire(s, 'plans')).toContain('old page removed');
    expect(setTraffic(s, 'plans', 0)).toContain('cannot be moved back');
  });
  it('counts visitors who would be signed out', () => {
    s.routes[1].traffic = 50;
    expect(simulate(s).lost).toBeGreaterThan(0);
    s.alsoWriteOld = true;
    const t = simulate(s);
    expect(t.lost).toBe(0);
    expect(t.signedIn).toBe(500);
  });
});

describe('subscription', () => {
  it('credits unused days when changing plan', () => {
    const m = authenticate(s, ` ${DEMO_EMAIL.toUpperCase()}`, DEMO_PASSWORD)!;
    expect(chargeToday(m, 'annual')).toBe(19999 - Math.round((1999 * 18) / 30));
    expect(changePlan(m, 'annual')).toContain('$188.00');
    expect(m.daysLeft).toBe(365);
    expect(authenticate(s, DEMO_EMAIL, 'wrong')).toBeNull();
  });
});
