import { DEMO_EMAIL, DEMO_PASSWORD, Member, PLANS, PlanId, chargeToday, dollars, normalizeEmail, seedMembers } from './members';
import { issue, read, Side } from './session';

export const STEPS = [0, 10, 50, 100] as const;
export type RouteId = 'plans' | 'signin' | 'account';
export type Route = { id: RouteId; path: string; name: string; traffic: number; retired: boolean };
export type State = { routes: Route[]; alsoWriteOld: boolean; members: Record<string, Member>; log: string[] };

export const initialState = (): State => ({
  routes: [
    { id: 'plans', path: '/plans', name: 'Plans and prices', traffic: 10, retired: false },
    { id: 'signin', path: '/signin', name: 'Sign in', traffic: 0, retired: false },
    { id: 'account', path: '/account', name: 'My subscription', traffic: 0, retired: false },
  ],
  alsoWriteOld: false,
  members: seedMembers(),
  log: [],
});

const g = globalThis as unknown as { cutover?: State };
export const state = () => (g.cutover ??= initialState());
export const reset = () => (g.cutover = initialState());

export const route = (s: State, id: RouteId) => s.routes.find((r) => r.id === id)!;

export function bucket(visitor: string): number {
  let h = 2166136261;
  for (const c of visitor) h = Math.imul(h ^ c.charCodeAt(0), 16777619);
  return (h >>> 0) % 100;
}

export const sideFor = (r: Route, visitor: string): Side => (r.retired || bucket(visitor) < r.traffic ? 'new' : 'old');

export function authenticate(s: State, email: string, password: string): Member | null {
  const m = s.members[normalizeEmail(email)];
  return m && m.password === password ? m : null;
}

export const pageMeta: Record<Side, Record<RouteId, { title: string; canonical: string }>> = {
  old: {
    plans: { title: 'Membership plans', canonical: '/plans' },
    signin: { title: 'Sign in', canonical: '/signin' },
    account: { title: 'My subscription', canonical: '/account' },
  },
  new: {
    plans: { title: 'Membership plans', canonical: '/plans' },
    signin: { title: 'Sign in', canonical: '/signin' },
    account: { title: 'My subscription', canonical: '/account' },
  },
};

export type Check = { name: string; ok: boolean; detail: string };

export function checks(s: State, id: RouteId): Check[] {
  const same = pageMeta.old[id].title === pageMeta.new[id].title && pageMeta.old[id].canonical === pageMeta.new[id].canonical;
  const out: Check[] = [{ name: 'Search title and address', ok: same, detail: same ? 'Both pages send search engines the same title and address.' : 'The new page changes the title or address.' }];
  if (id === 'signin') {
    const carried = route(s, 'account').retired || read('old', issue('new', DEMO_EMAIL, s.alsoWriteOld)) === DEMO_EMAIL;
    out.push({
      name: 'Stays signed in on old pages',
      ok: carried,
      detail: carried ? 'A sign-in on the new page is accepted by the old account page.' : 'A member who signs in on the new page is signed out on the old account page.',
    });
  }
  if (id === 'account') {
    const carried = read('new', issue('old', DEMO_EMAIL, false)) === DEMO_EMAIL;
    out.push({ name: 'Accepts existing sign-ins', ok: carried, detail: carried ? 'Members signed in on the old site stay signed in.' : 'Existing members would be signed out.' });
  }
  return out;
}

export const failing = (s: State, id: RouteId) => checks(s, id).filter((c) => !c.ok);

export function setTraffic(s: State, id: RouteId, pct: number): string {
  const r = route(s, id);
  if (r.retired) return `${r.name}: the old page is gone, so traffic cannot be moved back.`;
  if (!(STEPS as readonly number[]).includes(pct)) return 'Unknown traffic step.';
  const bad = failing(s, id);
  if (pct > r.traffic && bad.length) return `${r.name} stays at ${r.traffic}%. Failing check: ${bad[0].name}. ${bad[0].detail}`;
  const back = pct < r.traffic;
  r.traffic = pct;
  return `${r.name}: ${back ? 'rolled back' : 'moved'} to ${pct}% on the new page.`;
}

export function retire(s: State, id: RouteId): string {
  const r = route(s, id);
  if (r.retired) return `${r.name}: already retired.`;
  if (r.traffic !== 100) return `${r.name}: send 100% to the new page before removing the old one.`;
  if (failing(s, id).length) return `${r.name}: fix the failing check first.`;
  r.retired = true;
  return `${r.name}: old page removed.`;
}

export function setAlsoWriteOld(s: State, on: boolean): string {
  const signin = route(s, 'signin');
  if (!on && signin.traffic > 0 && !route(s, 'account').retired) return 'Keep writing the old cookie while old account pages are live and new sign-in has traffic.';
  s.alsoWriteOld = on;
  return on ? 'New sign-in now writes the old cookie too.' : 'New sign-in writes only the new cookie.';
}

export type Tally = { visitors: number; newSignin: number; signedIn: number; lost: number; newPlans: number; newAccount: number };

export function simulate(s: State, visitors = 500): Tally {
  const t: Tally = { visitors, newSignin: 0, signedIn: 0, lost: 0, newPlans: 0, newAccount: 0 };
  for (let i = 0; i < visitors; i++) {
    const v = `visitor-${i}`;
    if (sideFor(route(s, 'plans'), v) === 'new') t.newPlans++;
    const signin = sideFor(route(s, 'signin'), v);
    if (signin === 'new') t.newSignin++;
    const email = i % 3 === 0 ? DEMO_EMAIL.toUpperCase() : DEMO_EMAIL;
    const member = authenticate(s, email, DEMO_PASSWORD);
    if (!member) continue;
    t.signedIn++;
    const account = sideFor(route(s, 'account'), v);
    if (account === 'new') t.newAccount++;
    if (read(account, issue(signin, member.email, s.alsoWriteOld)) !== member.email) t.lost++;
  }
  return t;
}

export function changePlan(m: Member, to: PlanId): string {
  const charge = chargeToday(m, to);
  if (to === m.plan) return 'You are already on that plan.';
  m.plan = to;
  m.cancelled = false;
  m.daysLeft = PLANS[to].months === 12 ? 365 : 30;
  return `Switched to ${PLANS[to].name}. Charged today: ${dollars(charge)}.`;
}
