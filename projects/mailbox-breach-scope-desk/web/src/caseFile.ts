import { quote } from './csv';
import { readContracts, readLog, readMail, utc, type Contract, type Event, type Mail } from './log';
import { SAMPLE_CONTRACTS, SAMPLE_DISCOVERED, SAMPLE_LOG, SAMPLE_MAIL, SAMPLE_SINCE } from './sample';
import { duties, groups, persons, scope, stampTime, type Duty, type Group, type Person, type Scope } from './scope';

export interface Case { log: Event[]; mail: Mail[]; contracts: Contract[]; since: string; discovered: string; notes: string[]; sample: boolean }

/** `on` holds the facts the answer was given for; when they change, the answer no longer counts. */
export type Doubt = { kind: 'count'; on: string } | { kind: 'low'; who: string; done: string; on: string };
export interface Answers { marks: Record<string, 'attacker' | 'user'>; doubt: Doubt | null; missing: { note: string; on: string } | null }
export const NO_ANSWERS: Answers = { marks: {}, doubt: null, missing: null };
export const MIN_TEXT = 15;

export interface Input { log: string; mail: string; contracts: string; since: string; discovered: string }
export const SAMPLE: Input = { log: SAMPLE_LOG, mail: SAMPLE_MAIL, contracts: SAMPLE_CONTRACTS, since: SAMPLE_SINCE, discovered: SAMPLE_DISCOVERED };

export function openCase(i: Input, sample = false): { ok: true; value: Case } | { ok: false; errors: string[] } {
  const log = readLog(i.log);
  const mail = readMail(i.mail);
  const contracts = readContracts(i.contracts);
  const errors = [log, mail, contracts].flatMap((r) => (r.ok ? [] : r.errors));
  const when = /^\d{4}-\d\d-\d\dT\d\d:\d\d/;
  if (!when.test(i.since)) errors.unshift('Fill in when the phishing mail came.');
  if (!when.test(i.discovered)) errors.unshift('Fill in when the break-in was discovered.');
  if (errors.length || !log.ok || !mail.ok || !contracts.ok) return { ok: false, errors };
  return { ok: true, value: { log: log.value, mail: mail.value, contracts: contracts.value, since: i.since, discovered: i.discovered, notes: log.notes, sample } };
}

export interface Findings {
  groups: (Group & { mark: 'attacker' | 'user' })[];
  scope: Scope;
  proven: Person[];
  unsure: Person[];
  doubtOn: string;
  missingOn: string;
  doubt: Doubt | null;
  missing: { note: string; on: string } | null;
  counted: Person[];
  duties: Duty[];
  dutiesProven: Duty[];
  dutiesAll: Duty[];
  open: string[];
}

export function find(c: Case, a: Answers): Findings {
  const since = utc(c.since);
  const gs = groups(c.log, since).map((g) => ({ ...g, mark: a.marks[g.key] ?? g.suggest }));
  const bad = gs.filter((g) => g.mark === 'attacker');
  const s = scope(c.log, c.mail, bad, since);
  const all = persons(s.verdicts);
  const proven = all.filter((p) => p.level === 'proven');
  const unsure = all.filter((p) => p.level === 'unsure');
  const doubtOn = [bad.map((g) => g.key).sort().join(','), proven.length, unsure.length].join('|');
  const missingOn = [...s.missing].sort().join(',');
  const doubt = a.doubt?.on === doubtOn ? a.doubt : null;
  const missing = a.missing?.on === missingOn ? a.missing : null;
  const counted = doubt?.kind === 'count' ? all : proven;
  const open: string[] = [];
  if (!bad.length) open.push('No session is marked as the intruder.');
  if (unsure.length && !doubt) open.push(`${unsure.length} people are neither proven nor ruled out.`);
  if (s.missing.length && !missing) open.push(`${s.missing.length} opened messages are not in the mail list.`);
  return {
    groups: gs, scope: s, proven, unsure, doubtOn, missingOn, doubt, missing, counted, open,
    duties: duties(counted, c.contracts, c.discovered), dutiesProven: duties(proven, c.contracts, c.discovered), dutiesAll: duties(all, c.contracts, c.discovered),
  };
}

export function when(d: string): string {
  const t = new Date(d.length > 10 ? `${d}:00Z` : `${d}T00:00:00Z`);
  const day = t.toLocaleDateString('en-GB', { weekday: 'short', day: 'numeric', month: 'short', year: 'numeric', timeZone: 'UTC' }).replace(',', '');
  return d.length > 10 ? `${day}, ${d.slice(11, 16)}` : day;
}

export const dataKinds = (ps: Person[]) => [...new Set(ps.flatMap((p) => p.data))].sort();

export function record(c: Case, f: Findings): string | null {
  if (f.open.length) return null;
  const bad = f.groups.filter((g) => g.mark === 'attacker');
  const out = [
    'BREACH DECISION RECORD',
    `Mailbox: ${c.log.find((e) => e.user)?.user ?? 'not named in the log'}`,
    `Phishing mail: ${stampTime(utc(c.since))}. Discovered: ${when(c.discovered)} local time.`,
    '',
    'INTRUDER SESSIONS',
    ...bad.map((g) => `- ${g.ip}, session ${g.session || 'none'}, ${stampTime(g.first)} to ${stampTime(g.last)}. ${g.mark === g.suggest ? g.because : 'Marked by the reviewer against the suggestion.'}`),
    ...f.groups.filter((g) => g.mark === 'user' && g.suggest === 'attacker').map((g) => `- Not counted: ${g.ip}. The reviewer marked it as the user, against the suggestion.`),
    '',
    'PEOPLE',
    `- Proven from the log: ${f.proven.length}. Data: ${dataKinds(f.proven).join(', ') || 'none'}.`,
  ];
  if (f.unsure.length) {
    out.push(`- Not ruled out: ${f.unsure.length}. ${f.scope.doubts.join(' ')}`);
    if (f.doubt?.kind === 'count') out.push('  Decision: counted. No low probability of compromise was shown, so a breach is presumed (45 CFR 164.402).');
    if (f.doubt?.kind === 'low') {
      out.push(
        '  Decision: not counted, low probability of compromise (45 CFR 164.402(2)):',
        `  1. Data involved: ${dataKinds(f.unsure).join(', ')}.`,
        `  2. Who had access: ${f.doubt.who}`,
        '  3. Whether it was acquired or viewed: no record of it, but the log is incomplete.',
        `  4. What reduced the risk: ${f.doubt.done}`,
      );
    }
  }
  const saved = f.scope.verdicts.filter((v) => v.saved && v.mail.people.length);
  for (const v of saved) out.push(`- Not counted: "${v.mail.subject}", ${v.mail.people.length} people. ${v.why}.`);
  if (f.missing) out.push(`- Opened mail missing from the list (${f.scope.missing.length}): ${f.missing.note}`);
  out.push('', 'WHO IS TOLD, AND BY WHEN');
  out.push(...(f.duties.length ? f.duties.map((d) => `- ${when(d.due)}: ${d.who}, ${d.people} people. ${d.rule}.`) : ['- Nobody. No personal data was reached.']));
  return out.join('\n');
}

export function peopleCsv(ps: Person[]): string {
  const rows = [...ps].sort((a, b) => a.heldFor.localeCompare(b.heldFor) || a.id.localeCompare(b.id));
  return ['person,held_for,evidence,data,message,why', ...rows.map((p) => [p.id, p.heldFor || 'own patient', p.level === 'proven' ? 'proven' : 'not ruled out', p.data.join('; '), p.subject, p.why].map(quote).join(','))].join('\n') + '\n';
}
