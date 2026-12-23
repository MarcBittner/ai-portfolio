'use server';

import { cookies } from 'next/headers';
import { redirect } from 'next/navigation';
import { PLANS, PlanId } from '@/lib/members';
import { RouteId, authenticate, changePlan, reset, retire, setAlsoWriteOld, setTraffic, state } from '@/lib/migration';
import { issue, NEW_COOKIE, OLD_COOKIE, read, Side } from '@/lib/session';

const field = (f: FormData, k: string) => String(f.get(k) ?? '');
const sideOf = (f: FormData): Side => (field(f, 'side') === 'new' ? 'new' : 'old');
const back = (path: string, msg: string): never => redirect(`${path}${path.includes('?') ? '&' : '?'}msg=${encodeURIComponent(msg)}`);
const routeId = (f: FormData) => {
  const id = field(f, 'route') as RouteId;
  if (!state().routes.some((r) => r.id === id)) throw new Error('unknown page');
  return id;
};

export async function moveTraffic(f: FormData) {
  back('/', setTraffic(state(), routeId(f), Number(field(f, 'pct'))));
}
export async function removeOld(f: FormData) {
  back('/', retire(state(), routeId(f)));
}
export async function writeOldCookie(f: FormData) {
  back('/', setAlsoWriteOld(state(), field(f, 'on') === '1'));
}
export async function sendVisitors() {
  redirect('/?sent=1#visitors');
}
export async function resetDemo() {
  reset();
  const jar = await cookies();
  jar.delete(OLD_COOKIE);
  jar.delete(NEW_COOKIE);
  back('/', 'Demo reset.');
}

export async function signIn(f: FormData) {
  const side = sideOf(f);
  const s = state();
  const member = authenticate(s, field(f, 'email'), field(f, 'password'));
  if (!member) back(`/signin?side=${side}`, 'Wrong email or password.');
  const jar = await cookies();
  jar.delete(OLD_COOKIE);
  jar.delete(NEW_COOKIE);
  for (const [name, value] of Object.entries(issue(side, member!.email, s.alsoWriteOld))) jar.set(name, value, { httpOnly: true, sameSite: 'lax', path: '/' });
  back(`/signin?side=${side}`, `Signed in on the ${side} page.`);
}

async function signedIn(side: Side) {
  const jar = await cookies();
  const email = read(side, { [OLD_COOKIE]: jar.get(OLD_COOKIE)?.value, [NEW_COOKIE]: jar.get(NEW_COOKIE)?.value });
  const member = email ? state().members[email] : undefined;
  if (!member) redirect(`/account?side=${side}`);
  return member;
}

export async function switchPlan(f: FormData) {
  const side = sideOf(f);
  const to = field(f, 'plan') as PlanId;
  if (!(to in PLANS)) throw new Error('unknown plan');
  back(`/account?side=${side}`, changePlan(await signedIn(side), to));
}

export async function setCancelled(f: FormData) {
  const side = sideOf(f);
  const m = await signedIn(side);
  m.cancelled = field(f, 'cancel') === '1';
  back(`/account?side=${side}`, m.cancelled ? `Cancelled. Access continues for ${m.daysLeft} days.` : 'Subscription resumed.');
}
