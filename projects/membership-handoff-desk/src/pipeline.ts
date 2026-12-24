import { createHmac, timingSafeEqual } from 'node:crypto';
import {
  DEFAULT_RULES, DESTINATIONS, ROUTES, TODAY, addDays, daysUntil, seedMembers,
  type Destination, type Member, type Rules, type SourceEvent,
} from './domain.js';

export const MAX_ATTEMPTS = 4;
export type Fault = 'ok' | 'timeout' | 'silent_drop';

export interface Delivery {
  key: string;
  event: string;
  to: Destination;
  status: 'delivered' | 'retrying' | 'dead';
  attempts: number;
}
export interface LogLine { event: string; type: string; member: string; outcome: Outcome; detail: string }
export type Outcome = 'accepted' | 'duplicate' | 'rejected' | 'held' | 'question' | 'released';
export interface Held { event: SourceEvent; reason: 'no_member' | 'lapsedExam' | 'doubleRenewal' }

export interface Workspace {
  secret: string;
  rules: Rules;
  revision: number;
  members: Member[];
  seen: Set<string>;
  events: SourceEvent[];
  deliveries: Delivery[];
  received: Record<Destination, Set<string>>;
  held: Held[];
  log: LogLine[];
  faults: Record<Destination, Fault>;
  trafficSent: boolean;
}

export function newWorkspace(secret = 'demo-signing-secret'): Workspace {
  return {
    secret,
    rules: structuredClone(DEFAULT_RULES),
    revision: 1,
    members: seedMembers(),
    seen: new Set(),
    events: [],
    deliveries: [],
    received: { membership: new Set(), crm: new Set(), email: new Set(), data: new Set() },
    held: [],
    log: [],
    faults: { membership: 'ok', crm: 'ok', email: 'ok', data: 'ok' },
    trafficSent: false,
  };
}

export const sign = (secret: string, body: string) => createHmac('sha256', secret).update(body).digest('hex');

function verified(secret: string, body: string, signature: string): boolean {
  const want = Buffer.from(sign(secret, body));
  const got = Buffer.from(signature);
  return want.length === got.length && timingSafeEqual(want, got);
}

function parse(body: string): SourceEvent | string {
  let v: Record<string, unknown>;
  try {
    v = JSON.parse(body) as Record<string, unknown>;
  } catch {
    return 'body is not JSON';
  }
  if (typeof v !== 'object' || v === null) return 'body is not an object';
  for (const f of ['id', 'type', 'member', 'at']) {
    if (typeof v[f] !== 'string' || !v[f] || (v[f] as string).length > 60) return `field "${f}" is missing or too long`;
  }
  if (!Object.hasOwn(ROUTES, v.type as string)) return 'unknown event type';
  return { id: v.id, type: v.type, member: v.member, at: v.at } as SourceEvent;
}

const note = (ws: Workspace, e: { id: string; type: string; member: string }, outcome: Outcome, detail: string) => {
  ws.log.push({ event: e.id, type: e.type, member: e.member, outcome, detail });
  if (ws.log.length > 200) ws.log.shift();
  return { outcome, detail };
};

function holdReason(ws: Workspace, e: SourceEvent): Held['reason'] | null {
  if (e.type === 'lead.captured' || e.type === 'order.paid') return null;
  // An order that was accepted but not yet applied still counts: the member system may only be slow.
  const m = ws.members.find((x) => x.id === e.member);
  const ordered = ws.events.some((x) => x.type === 'order.paid' && x.member === e.member);
  if (!m?.expires && !ordered) return 'no_member';
  if (!m?.expires) return null;
  const left = daysUntil(m.expires);
  if (e.type === 'exam.passed' && ws.rules.lapsedExam === 'ask' && left < -ws.rules.graceDays) return 'lapsedExam';
  if (e.type === 'renewal.paid' && ws.rules.doubleRenewal === 'ask' && left > 180) return 'doubleRenewal';
  return null;
}

function member(ws: Workspace, id: string): Member {
  let m = ws.members.find((x) => x.id === id);
  if (!m) {
    m = { id, track: 'New from website', lead: true, expires: null, credential: false, refundDue: false };
    ws.members.push(m);
  }
  return m;
}

function applyToMemberSystem(ws: Workspace, e: SourceEvent): boolean {
  const m = member(ws, e.member);
  if (e.type === 'order.paid') {
    m.expires = addDays(TODAY, 365);
    return true;
  }
  // Out of order on retry: refuse until the order has been applied, so the retry queue keeps it.
  if (!m.expires) return false;
  const left = daysUntil(m.expires);
  if (e.type === 'exam.passed') {
    if (!(ws.rules.lapsedExam === 'require_renewal' && left < -ws.rules.graceDays)) m.credential = true;
  } else if (e.type === 'renewal.paid') {
    if (left > 180 && ws.rules.doubleRenewal === 'refund') m.refundDue = true;
    else m.expires = addDays(left < 0 ? TODAY : m.expires, 365);
  }
  return true;
}

function attempt(ws: Workspace, d: Delivery): void {
  const e = ws.events.find((x) => x.id === d.event)!;
  d.attempts += 1;
  const fault = ws.faults[d.to];
  let ok = fault !== 'timeout';
  if (ok && fault !== 'silent_drop' && !ws.received[d.to].has(d.key)) {
    if (d.to === 'membership') ok = applyToMemberSystem(ws, e);
    if (ok) ws.received[d.to].add(d.key);
  }
  d.status = ok ? 'delivered' : d.attempts >= MAX_ATTEMPTS ? 'dead' : 'retrying';
}

function route(ws: Workspace, e: SourceEvent): void {
  ws.events.push(e);
  if (e.type === 'lead.captured') member(ws, e.member).lead = true;
  for (const to of ROUTES[e.type]) {
    const d: Delivery = { key: `${to}:${e.id}`, event: e.id, to, status: 'retrying', attempts: 0 };
    ws.deliveries.push(d);
    attempt(ws, d);
  }
}

export function release(ws: Workspace): number {
  let released = 0;
  for (const h of [...ws.held]) {
    if (holdReason(ws, h.event)) continue;
    ws.held.splice(ws.held.indexOf(h), 1);
    note(ws, h.event, 'released', 'held event can now be applied');
    route(ws, h.event);
    released += 1;
  }
  return released;
}

const HOLD_TEXT: Record<Held['reason'], string> = {
  no_member: 'arrived before the order that creates the member; held',
  lapsedExam: 'a lapsed member passed an exam and no rule covers it; asked Marketing',
  doubleRenewal: 'a second renewal for a term already paid and no rule covers it; asked Marketing',
};

export function ingest(ws: Workspace, body: string, signature: string): { outcome: Outcome; detail: string } {
  const unknown = { id: '-', type: '-', member: '-' };
  if (!verified(ws.secret, body, signature)) return note(ws, unknown, 'rejected', 'signature does not match');
  const e = parse(body);
  if (typeof e === 'string') return note(ws, unknown, 'rejected', e);
  if (ws.seen.has(e.id)) return note(ws, e, 'duplicate', 'event id already received; nothing sent again');
  if (ws.events.length + ws.held.length >= 100) return note(ws, e, 'rejected', 'workspace is full; reset it');
  ws.seen.add(e.id);
  const reason = holdReason(ws, e);
  if (reason) {
    ws.held.push({ event: e, reason });
    return note(ws, e, reason === 'no_member' ? 'held' : 'question', HOLD_TEXT[reason]);
  }
  const result = note(ws, e, 'accepted', `sent to ${ROUTES[e.type].length} systems`);
  route(ws, e);
  release(ws);
  return result;
}

export function retry(ws: Workspace): number {
  const due = ws.deliveries.filter((d) => d.status === 'retrying');
  for (const d of due) attempt(ws, d);
  release(ws);
  return due.length;
}

export function replayDead(ws: Workspace): number {
  const dead = ws.deliveries.filter((d) => d.status === 'dead');
  for (const d of dead) {
    d.attempts = 0;
    attempt(ws, d);
  }
  release(ws);
  return dead.length;
}

export interface Gap { to: Destination; event: string; type: string; member: string; sender: string }

export function reconcile(ws: Workspace) {
  const rows = DESTINATIONS.map((to) => {
    const expected = ws.events.filter((e) => ROUTES[e.type].includes(to));
    const arrived = expected.filter((e) => ws.received[to].has(`${to}:${e.id}`));
    return { to, expected: expected.length, arrived: arrived.length };
  });
  const gaps: Gap[] = ws.deliveries
    .filter((d) => !ws.received[d.to].has(d.key))
    .map((d) => {
      const e = ws.events.find((x) => x.id === d.event)!;
      const sender = d.status === 'delivered' ? 'says delivered' : d.status === 'dead' ? 'gave up' : 'will retry';
      return { to: d.to, event: d.event, type: e.type, member: e.member, sender };
    });
  return { rows, gaps };
}

export function repair(ws: Workspace): number {
  const gaps = reconcile(ws).gaps;
  for (const g of gaps) {
    const d = ws.deliveries.find((x) => x.key === `${g.to}:${g.event}`)!;
    d.attempts = 0;
    attempt(ws, d);
  }
  release(ws);
  return gaps.length;
}
