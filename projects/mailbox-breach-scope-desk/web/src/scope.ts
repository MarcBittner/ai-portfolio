import { norm } from './csv';
import type { Contract, Event, Mail } from './log';

const HOUR = 3_600_000;
export const DAY = 24 * HOUR;

/** Everything done from one address under one session. A stolen session shows as the same session at a second address. */
export interface Group {
  key: string;
  ip: string;
  session: string;
  client: string;
  first: number;
  last: number;
  events: Event[];
  suggest: 'attacker' | 'user';
  because: string;
}

export function groups(log: Event[], since: number): Group[] {
  const before = log.filter((e) => e.time < since);
  const knownIps = new Set(before.map((e) => e.ip));
  const knownDevices = new Set(before.map((e) => e.device).filter(Boolean));
  const by = new Map<string, Event[]>();
  for (const e of log) {
    const k = `${e.session || 'none'} @ ${e.ip}`;
    const g = by.get(k);
    if (g) g.push(e);
    else by.set(k, [e]);
  }
  return [...by].map(([key, events]): Group => {
    const { ip, session } = events[0]!;
    const signin = events.find((e) => e.kind === 'signin');
    const elsewhere = session && log.some((e) => e.session === session && e.ip !== ip);
    let suggest: Group['suggest'] = 'attacker';
    let because: string;
    if (!before.length) because = 'The log holds nothing from before the phishing mail, so there is nothing to compare with. Decide this one yourself.';
    else if (knownIps.has(ip)) [suggest, because] = ['user', 'This address was in use before the phishing mail.'];
    else if (events.some((e) => e.device && knownDevices.has(e.device))) [suggest, because] = ['user', 'New address, but signed in from a device seen before the phishing mail.'];
    else if (elsewhere && !signin) because = 'Uses a session opened at another address, and never signed in here. This is how a stolen session looks.';
    else because = signin?.device ? 'New address and a device not seen before.' : 'New address and no known device.';
    return { key, ip, session, client: events.find((e) => e.client)?.client ?? '', first: events[0]!.time, last: events[events.length - 1]!.time, events, suggest, because };
  });
}

export type Level = 'none' | 'unsure' | 'proven';
const RANK = { none: 0, unsure: 1, proven: 2 };

export interface Verdict { mail: Mail; level: Level; why: string; saved: boolean }

export interface Scope {
  verdicts: Verdict[];
  /** Mail the intruder opened that the list does not hold, for example because it was deleted. */
  missing: string[];
  /** Why the log cannot settle everything, in plain words. */
  doubts: string[];
}

export const stampTime = (t: number) => new Date(t).toISOString().slice(0, 16).replace('T', ' ') + ' UTC';

export function scope(log: Event[], mail: Mail[], bad: Group[], since: number, discovered = -Infinity): Scope {
  const badKeys = new Set(bad.map((g) => g.key));
  const theirs = log.filter((e) => badKeys.has(`${e.session || 'none'} @ ${e.ip}`));
  const reach = new Map<string, { level: Level; why: string }>();
  const raise = (m: Mail, level: Level, why: string) => {
    if (RANK[level] > RANK[reach.get(m.id)?.level ?? 'none']) reach.set(m.id, { level, why });
  };
  const byId = new Map(mail.map((m) => [m.id, m]));
  const missing = new Set<string>();
  const doubts: string[] = [];

  for (const e of theirs) {
    if (e.kind === 'bind') {
      for (const id of e.ids) {
        const m = byId.get(id);
        if (m) raise(m, 'proven', `Opened ${stampTime(e.time)} from ${e.ip}`);
        else missing.add(id);
      }
    }
    if (e.kind === 'sync') {
      for (const m of mail) if (m.folder === e.folder && m.received <= e.time) raise(m, 'proven', `Folder copied ${stampTime(e.time)} from ${e.ip}`);
    }
    if (e.kind === 'rule') {
      const off = log.find((x) => x.time > e.time && x.kind === 'ruleOff' && norm(x.name) === norm(e.name))?.time ?? Infinity;
      for (const m of mail) {
        if (m.received < e.time || m.received >= off || /^sent/.test(m.folder)) continue;
        if (e.words.length && !e.words.some((w) => m.subject.toLowerCase().includes(w))) continue;
        if (e.otherLimits.length) raise(m, 'unsure', `Rule "${e.name}" may have sent it to ${e.to}`);
        else raise(m, 'proven', `Sent on by rule "${e.name}" to ${e.to}`);
      }
      if (e.otherLimits.length) doubts.push(`Rule "${e.name}" also filters by ${e.otherLimits.join(', ')}, which the mail list cannot show. Mail it may have sent on is counted as not ruled out.`);
    }
  }
  const syncs = theirs.filter((e) => e.kind === 'sync');
  if (syncs.length) {
    const last = syncs[syncs.length - 1]!.time;
    doubts.push(`A folder was copied to a mail program, last at ${stampTime(last)}. Microsoft advises to assume that the whole mailbox was copied, not only the folder on record.`);
    for (const m of mail) if (m.received <= last) raise(m, 'unsure', 'Another folder was copied; the whole mailbox may have been');
  }
  // The limit is per mailbox, so a throttled record of the user hides what the intruder does next as well.
  const entry = theirs[0]?.time ?? Infinity;
  const throttled = log.filter((e) => (e.kind === 'bind' || e.kind === 'sync') && e.throttled && e.time + DAY >= entry);
  if (throttled.length) {
    const until = throttled[throttled.length - 1]!.time + DAY;
    const starts: number[] = [];
    for (const e of throttled) if (!starts.length || e.time >= starts[starts.length - 1]! + DAY) starts.push(e.time);
    doubts.push(`Logging was throttled at ${starts.map(stampTime).join(', ')}. For 24 hours after a throttled record, mail could be opened without a record.`);
    for (const m of mail) if (m.received <= until) raise(m, 'unsure', 'Logging was throttled; it could be opened without a record');
  }
  if (theirs.length && !log.some((e) => e.kind === 'bind' || e.kind === 'sync')) {
    doubts.push('The log holds no MailItemsAccessed records, so it cannot show which mail was opened.');
    for (const m of mail) raise(m, 'unsure', 'The log has no records of opened mail');
  }
  const end = log[log.length - 1]?.time ?? Infinity;
  if (theirs.length && end + DAY < discovered) {
    doubts.push(`The log ends ${stampTime(end)}, more than a day before the discovery. Nothing shows what happened in between.`);
    for (const m of mail) raise(m, 'unsure', 'The log ends before the discovery');
  }
  const start = log[0]?.time ?? Infinity;
  if (start > since && bad.length) {
    doubts.push(`The log starts ${stampTime(start)}, after the phishing mail at ${stampTime(since)}. Nothing shows what happened in between.`);
    for (const m of mail) if (m.received <= start) raise(m, 'unsure', 'The log starts after the phishing mail');
  }

  const level = (id: string) => reach.get(id)?.level ?? 'none';
  const verdicts = mail.map((m): Verdict => {
    const r = reach.get(m.id) ?? { level: 'none' as Level, why: 'No access on record' };
    if (!m.locked || r.level === 'none') return { mail: m, ...r, saved: false };
    // A locked file is only as safe as the message that carries its password.
    const key = m.passwordIn ? level(m.passwordIn) : 'none';
    if (key === 'none') return { mail: m, level: 'none', why: `${r.why}, but the file is locked and ${m.passwordIn ? 'the message with its password was not reached' : 'the list names no message with its password'}`, saved: true };
    const both: Level = RANK[key] < RANK[r.level] ? key : r.level;
    return { mail: m, level: both, why: `${r.why}. Locked, but the message with its password was ${key === 'proven' ? 'reached too' : 'not ruled out'}`, saved: false };
  });
  return { verdicts, missing: [...missing], doubts };
}

export interface Person { id: string; heldFor: string; level: Level; why: string; subject: string; data: string[] }

/** One line per person and holder, with the strongest evidence and all kinds of data, however many messages name them. */
export function persons(vs: Verdict[]): Person[] {
  const by = new Map<string, Person>();
  for (const v of vs) {
    if (v.level === 'none') continue;
    for (const id of v.mail.people) {
      const k = `${norm(v.mail.heldFor)}|${id}`;
      const p = by.get(k);
      if (!p) by.set(k, { id, heldFor: v.mail.heldFor, level: v.level, why: v.why, subject: v.mail.subject, data: [...v.mail.data] });
      else {
        if (RANK[v.level] > RANK[p.level]) Object.assign(p, { level: v.level, why: v.why, subject: v.mail.subject });
        p.data = [...new Set([...p.data, ...v.mail.data])];
      }
    }
  }
  return [...by.values()];
}

export interface Duty { who: string; people: number; due: string; hours: number | null; rule: string; detail: string }

/** Dates are local calendar dates, since each law counts calendar days from the day of discovery. */
export const addDays = (date: string, n: number) => new Date(Date.parse(date.slice(0, 10) + 'T00:00:00Z') + n * DAY).toISOString().slice(0, 10);

export const addHours = (local: string, h: number) => new Date(Date.parse(local.slice(0, 16) + ':00Z') + h * HOUR).toISOString().slice(0, 16);

const STATE_DATA = ['ssn', 'medical', 'diagnosis', 'medication', 'insurance', 'license', 'bank', 'biometric', 'genetic'];

export function duties(counted: Person[], contracts: Contract[], discovered: string): Duty[] {
  const out: Duty[] = [];
  const own = counted.filter((p) => !p.heldFor);
  const plans = new Map<string, Person[]>();
  for (const p of counted) if (p.heldFor) plans.set(p.heldFor, [...(plans.get(p.heldFor) ?? []), p]);
  for (const [name, ps] of plans) {
    const c = contracts.find((x) => norm(x.name) === norm(name));
    out.push({
      who: name, people: ps.length, due: c ? addHours(discovered, c.hours) : addDays(discovered, 60), hours: c?.hours ?? null,
      rule: c ? `Your contract: ${c.hours} hours` : '45 CFR 164.410: 60 days at the latest',
      detail: c ? 'You hold these records for the plan, so the plan is told first and decides who writes to its members.' : 'No contract hours are listed for this plan. Read the business associate agreement now; it is usually shorter.',
    });
  }
  if (own.length) {
    const state = own.filter((p) => p.data.includes('login') || (p.data.includes('name') && p.data.some((d) => STATE_DATA.includes(d))));
    if (state.length) {
      out.push({ who: 'Your patients, state law', people: state.length, due: addDays(discovered, 30), hours: null, rule: 'Cal. Civ. Code 1798.82: 30 calendar days', detail: 'Counts people whose name was exposed with medical, insurance, SSN or similar data, or whose login was.' });
      if (state.length > 500) out.push({ who: 'California Attorney General', people: state.length, due: addDays(discovered, 45), hours: null, rule: 'Cal. Civ. Code 1798.82(f): more than 500 residents', detail: 'A sample letter, 15 calendar days after the letters go out. The date shown assumes they go out on the last day.' });
    }
    out.push({ who: 'Your patients, HIPAA', people: own.length, due: addDays(discovered, 60), hours: null, rule: '45 CFR 164.404: without delay, 60 days at the latest', detail: 'By first-class mail, or e-mail if the person agreed to that.' });
    if (own.length >= 500) out.push({ who: 'HHS, large breach report', people: own.length, due: addDays(discovered, 60), hours: null, rule: '45 CFR 164.408(b): 500 or more', detail: 'Filed on the HHS portal with the letters, and listed in public.' });
    else out.push({ who: 'HHS, yearly report', people: own.length, due: addDays(`${discovered.slice(0, 4)}-12-31`, 60), hours: null, rule: '45 CFR 164.408(c): fewer than 500', detail: 'Within 60 days after the end of the year of discovery.' });
    if (own.length > 500) out.push({ who: 'Local media', people: own.length, due: addDays(discovered, 60), hours: null, rule: '45 CFR 164.406: more than 500 residents of a state', detail: 'A press release to outlets that serve the area.' });
  }
  return out.sort((a, b) => a.due.localeCompare(b.due));
}

