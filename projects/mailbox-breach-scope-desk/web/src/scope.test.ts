import { describe, expect, it } from 'vitest';
import { readCsv } from './csv';
import { cleanIp, people, readContracts, readLog, readMail, utc, type Event, type Mail } from './log';
import { SAMPLE_CONTRACTS, SAMPLE_DISCOVERED, SAMPLE_LOG, SAMPLE_MAIL, SAMPLE_SINCE } from './sample';
import { duties, groups, persons, scope, type Group, type Person } from './scope';

const must = <T,>(r: { ok: true; value: T } | { ok: false; errors: string[] }): T => { if (!r.ok) throw new Error(r.errors.join('\n')); return r.value; };
const log = must(readLog(SAMPLE_LOG));
const mail = must(readMail(SAMPLE_MAIL));
const contracts = must(readContracts(SAMPLE_CONTRACTS));
const since = utc(SAMPLE_SINCE);
const all = groups(log, since);
const bad = all.filter((g) => g.suggest === 'attacker');
const count = (ps: Person[], level: string, heldFor = '') => ps.filter((p) => p.level === level && p.heldFor === heldFor).length;

const T = utc('2026-12-10 12:00');
const at = (h: number) => T + h * 3_600_000;
const ev = (o: object): Event => ({ time: T, op: '', user: 'u', ip: '9', session: 's', device: '', client: '', kind: 'other', ...o }) as Event;
const m = (o: Partial<Mail>): Mail => ({ id: 'a', folder: 'inbox', received: at(-5), subject: 'x', heldFor: '', people: ['1'], data: ['name'], locked: false, passwordIn: '', ...o });
const run = (events: Event[], ms: Mail[], from = at(-100)) => {
  const lg = [ev({ time: at(-200), ip: 'home', session: 'h', kind: 'bind', ids: [], throttled: false }), ...events].sort((a, b) => a.time - b.time);
  return scope(lg, ms, groups(lg, from).filter((g) => g.suggest === 'attacker'), from);
};
const levels = (s: ReturnType<typeof scope>) => s.verdicts.map((v) => v.level);

describe('whose sessions', () => {
  const of = (ip: string, session = ''): Group => all.find((g) => g.ip === ip && g.key.includes(session))!;
  it('splits a stolen session from the laptop it was taken from', () => {
    expect(of('203.0.113.24', 'laptop').suggest).toBe('user');
    expect(of('192.0.2.155', 'laptop')).toMatchObject({ suggest: 'attacker' });
    expect(of('192.0.2.155').because).toContain('stolen session');
  });
  it('does not accuse the user of travelling', () => {
    expect(of('198.51.100.201')).toMatchObject({ suggest: 'user' });
    expect(of('198.51.100.201').because).toContain('device seen before');
  });
  it('marks the new device', () => expect(of('192.0.2.140').suggest).toBe('attacker'));
});

describe('what a record proves', () => {
  it('Bind proves the named messages only', () => {
    expect(levels(run([ev({ kind: 'bind', ids: ['a'], throttled: false })], [m({}), m({ id: 'b' })]))).toEqual(['proven', 'none']);
  });
  it('Sync proves the whole folder up to that moment, and leaves the older rest of the mailbox in doubt', () => {
    const s = run([ev({ kind: 'sync', folder: 'inbox', throttled: false })], [m({}), m({ id: 'b', received: at(1) }), m({ id: 'c', folder: 'inbox/admin' })]);
    expect(levels(s)).toEqual(['proven', 'none', 'unsure']);
    expect(s.doubts[0]).toContain('Microsoft');
  });
  it('throttling puts all mail of the next 24 hours in doubt, and proves none of it', () => {
    const s = run([ev({ kind: 'bind', ids: ['a'], throttled: true })], [m({}), m({ id: 'b', folder: 'x' }), m({ id: 'c', received: at(24) }), m({ id: 'd', received: at(25) })]);
    expect(levels(s)).toEqual(['proven', 'unsure', 'unsure', 'none']);
  });
  it('a forwarding rule proves matching mail between its start and its end', () => {
    const rule = ev({ kind: 'rule', name: '.', to: 'z', words: ['referral'], otherLimits: [] });
    const off = ev({ time: at(10), kind: 'ruleOff', name: '.', ip: 'home', session: 'h' });
    const ms = [m({ subject: 'Referral', received: at(-1) }), m({ id: 'b', subject: 'New REFERRALS', received: at(1) }), m({ id: 'c', received: at(2) }), m({ id: 'd', subject: 'referral', received: at(11) })];
    expect(levels(run([rule, off], ms))).toEqual(['none', 'proven', 'none', 'none']);
    expect(levels(run([rule], ms))).toEqual(['none', 'proven', 'none', 'proven']);
  });
  it('a rule with a filter the list cannot show leaves a doubt', () => {
    const s = run([ev({ kind: 'rule', name: '.', to: 'z', words: [], otherLimits: ['BodyContainsWords'] })], [m({ received: at(1) })]);
    expect(levels(s)).toEqual(['unsure']);
    expect(s.doubts[0]).toContain('BodyContainsWords');
  });
  it('a log that starts after the phishing mail leaves a doubt', () => {
    const lg = [ev({ kind: 'signin' })];
    expect(levels(scope(lg, [m({})], groups(lg, at(-2)), at(-2)))).toEqual(['unsure']);
  });
  it('mail that was opened but is not in the list is reported, not dropped', () => {
    expect(run([ev({ kind: 'bind', ids: ['gone'], throttled: false })], [m({})]).missing).toEqual(['gone']);
  });
  it('a locked file is safe only while its password was out of reach', () => {
    const open = (ids: string[], throttled = false) => ev({ kind: 'bind', ids, throttled });
    const file = m({ locked: true, passwordIn: 'p' });
    const pass = m({ id: 'p', people: [] });
    expect(run([open(['a'])], [file, pass]).verdicts[0]).toMatchObject({ level: 'none', saved: true });
    expect(levels(run([open(['a', 'p'])], [file, pass]))[0]).toBe('proven');
    expect(levels(run([open(['a'], true)], [file, pass]))[0]).toBe('unsure');
    expect(levels(run([open(['a'], true)], [m({ locked: true })]))[0]).toBe('none');
  });
});

describe('the sample case', () => {
  const s = scope(log, mail, bad, since);
  const ps = persons(s.verdicts);
  it('counts each person once', () => {
    // caseload 212 + locked list 140 + 14 new people in single messages (H1007 is in the caseload already)
    expect(count(ps, 'proven')).toBe(366);
    // 1..41, 36..59 and 60..65 are 65 people
    expect(count(ps, 'proven', 'Bayline Health Plan')).toBe(65);
    expect(count(ps, 'unsure')).toBe(224);
    expect(count(ps, 'unsure', 'Mesa Community Plan')).toBe(38);
  });
  it('missing the stolen session would have lost the 212 of the caseload folder', () => {
    const one = persons(scope(log, mail, bad.filter((g) => g.ip === '192.0.2.140'), since).verdicts);
    expect(count(one, 'proven')).toBe(155); // 140 + 14 + H1007, no longer covered by the caseload
  });
  it('counting the doubtful mail crosses 500 and brings in HHS, the media and a second plan', () => {
    const proven = duties(ps.filter((p) => p.level === 'proven'), contracts, SAMPLE_DISCOVERED);
    expect(proven.map((d) => [d.who, d.people, d.due])).toEqual([
      ['Bayline Health Plan', 65, '2026-12-15T09:20'],
      ['Your patients, state law', 366, '2027-01-13'],
      ['Your patients, HIPAA', 366, '2027-02-12'],
      ['HHS, yearly report', 366, '2027-03-01'],
    ]);
    const every = duties(ps, contracts, SAMPLE_DISCOVERED);
    expect(every.map((d) => [d.who, d.people, d.due])).toEqual([
      ['Bayline Health Plan', 65, '2026-12-15T09:20'],
      ['Mesa Community Plan', 38, '2026-12-19T09:20'],
      ['Your patients, state law', 590, '2027-01-13'],
      ['California Attorney General', 590, '2027-01-28'],
      ['Your patients, HIPAA', 590, '2027-02-12'],
      ['HHS, large breach report', 590, '2027-02-12'],
      ['Local media', 590, '2027-02-12'],
    ]);
  });
});

describe('the limits of the law', () => {
  const crowd = (n: number, data = ['name', 'medical'], heldFor = ''): Person[] => Array.from({ length: n }, (_, i) => ({ id: String(i), heldFor, level: 'proven', why: '', subject: '', data }));
  const who = (ps: Person[]) => duties(ps, [], '2026-12-14T09:20').map((d) => d.who);
  it('500 is enough for HHS and not for the media or the state', () => {
    expect(who(crowd(499))).toContain('HHS, yearly report');
    expect(who(crowd(500))).toContain('HHS, large breach report');
    expect(who(crowd(500))).not.toContain('Local media');
    expect(who(crowd(500))).not.toContain('California Attorney General');
    expect(who(crowd(501))).toEqual(expect.arrayContaining(['Local media', 'California Attorney General']));
  });
  it('state law needs a name together with listed data', () => {
    expect(who(crowd(5, ['name', 'dob']))).not.toContain('Your patients, state law');
    expect(who(crowd(5, ['medical']))).not.toContain('Your patients, state law');
  });
  it('a plan without contract hours falls back to 60 days and says so', () => {
    const [d] = duties(crowd(3, ['name'], 'Other Plan'), [], '2026-12-14T09:20');
    expect(d).toMatchObject({ due: '2027-02-12', hours: null });
    expect(d!.detail).toContain('No contract hours');
  });
  it("a plan's people do not count toward your own 500", () => {
    expect(who([...crowd(499), ...crowd(400, ['name'], 'Other Plan')])).toContain('HHS, yearly report');
  });
  it('nobody exposed means nobody to tell', () => expect(who([])).toEqual([]));
});

describe('reading the files', () => {
  const errs = (r: { ok: boolean; errors?: string[] }) => r.errors ?? [];
  it('reads quotes, line breaks in cells and Windows line ends', () => {
    const t = readCsv('a,b\r\n"x ""y"", z","1\n2"\r\n3,4');
    expect(t.ok && t.rows.map((r) => [r.line, r.cells.a, r.cells.b])).toEqual([[2, 'x "y", z', '1\n2'], [4, '3', '4']]);
    expect(readCsv('a,b\n"x,1')).toMatchObject({ ok: false });
  });
  it('says what is wrong with a log', () => {
    expect(errs(readLog(''))[0]).toContain('no rows');
    expect(errs(readLog('Date,User\n1,2'))[0]).toContain('AuditData');
    expect(errs(readLog('AuditData\n"{""CreationTime"":""2026"'))[0]).toContain('line 2: AuditData is not complete JSON');
    const two = SAMPLE_LOG.replace(/j\.alvarado/, 'x').split('\n').slice(0, 4).join('\n').replace(/""UserId"":""j\.alvarado/, '""UserId"":""someone.else');
    expect(errs(readLog(two))[0]).toContain('2 mailboxes');
  });
  it('counts a repeated record once', () => {
    const rows = SAMPLE_LOG.trim().split('\n');
    const r = readLog([...rows, rows[3]].join('\n'));
    expect(r.ok && [r.value.length, r.notes[0]]).toEqual([log.length, '1 repeated audit records were left out.']);
  });
  it('says what is wrong with a mail list', () => {
    expect(errs(readMail('message_id\nx'))[0]).toContain('missing columns folder');
    expect(errs(readMail(SAMPLE_MAIL.replace('2026-12-07 16:04', 'Monday')))[0]).toContain('line 3: received "Monday"');
    expect(errs(readMail(SAMPLE_MAIL.replace('H1001..H1180', 'H1180..H1001')))[0]).toContain('range');
  });
  it('reads addresses, people and contracts', () => {
    expect([cleanIp('1.2.3.4:55'), cleanIp('[2001:db8::1]:443'), cleanIp('2001:db8::1')]).toEqual(['1.2.3.4', '2001:db8::1', '2001:db8::1']);
    expect(people('m1; M0998..M1001; m1')).toEqual(['M1', 'M0998', 'M0999', 'M1000', 'M1001']);
    expect(contracts).toEqual([{ name: 'Bayline Health Plan', hours: 24 }, { name: 'Mesa Community Plan', hours: 120 }]);
    expect(errs(readContracts('Plan one day'))).toHaveLength(1);
  });
});

describe('what must not be cleared in silence', () => {
  it("throttling recorded in the user's own session hides the intruder too, since the limit is per mailbox", () => {
    const own = ev({ time: at(1), kind: 'bind', ids: [], throttled: true, ip: 'home', session: 'h' });
    expect(levels(run([ev({ kind: 'signin' }), own], [m({})]))).toEqual(['unsure']);
    expect(levels(run([ev({ time: at(30), kind: 'signin' }), own], [m({})]))).toEqual(['none']);
    const past = ev({ time: at(-150), kind: 'bind', ids: [], throttled: true, ip: 'home', session: 'h' });
    expect(levels(run([ev({ kind: 'bind', ids: ['z'], throttled: false }), past], [m({})]))).toEqual(['none']);
  });
  it('a log without any mail access records clears nobody', () => {
    const lg = [ev({ time: at(-200), ip: 'home', session: 'h' }), ev({ kind: 'signin' })];
    const s = scope(lg, [m({})], groups(lg, at(-100)).filter((g) => g.suggest === 'attacker'), at(-100));
    expect(levels(s)).toEqual(['unsure']);
    expect(s.doubts[0]).toContain('no MailItemsAccessed');
  });
  it('a log that ends more than a day before the discovery leaves a doubt', () => {
    const lg = [ev({ time: at(-200), ip: 'home', session: 'h' }), ev({ kind: 'bind', ids: ['z'], throttled: false })];
    const g = groups(lg, at(-100)).filter((x) => x.suggest === 'attacker');
    expect(levels(scope(lg, [m({})], g, at(-100), at(20)))).toEqual(['none']);
    expect(levels(scope(lg, [m({})], g, at(-100), at(25)))).toEqual(['unsure']);
  });
  it('each throttled day has its own 24 hours in the text', () => {
    const t = (h: number) => ev({ time: at(h), kind: 'bind', ids: [], throttled: true });
    expect(run([t(0), t(72)], [m({})]).doubts.join()).toMatch(/2026-12-10 12:00 UTC, 2026-12-13 12:00 UTC/);
  });
  it('counting doubtful mail adds its data to a person who is proven already', () => {
    const vs = [{ mail: m({ data: ['name', 'dob'] }), level: 'proven' as const, why: '', saved: false }, { mail: m({ id: 'b', data: ['name', 'ssn'] }), level: 'unsure' as const, why: '', saved: false }];
    expect(persons(vs)[0]).toMatchObject({ level: 'proven', data: ['name', 'dob', 'ssn'] });
    expect(persons([...vs].reverse())[0]).toMatchObject({ level: 'proven', data: ['name', 'ssn', 'dob'] });
  });
  const one = (o: object) => readLog('AuditData\n"' + JSON.stringify({ CreationTime: '2026-12-10T01:00:00', ...o }).replace(/"/g, '""') + '"');
  it('an opened message without an id is reported, not dropped', () => {
    const r = one({ Operation: 'MailItemsAccessed', Id: 'R1', OperationProperties: [{ Name: 'MailAccessType', Value: 'Bind' }], Folders: [{ FolderItems: [{ Id: 'x' }] }] });
    expect(r.ok && r.value[0]).toMatchObject({ kind: 'bind', ids: ['no message id, audit record r1'] });
  });
  it('a rule set in Outlook is a doubt when it may send mail on', () => {
    const rule = (a: string) => one({ Operation: 'UpdateInboxRules', OperationProperties: [{ Name: 'RuleName', Value: 'x' }, { Name: 'RuleActions', Value: a }] });
    const [fwd, move] = [rule('[{"ActionType":"Forward"}]'), rule('[{"ActionType":"MoveToFolder"}]')];
    expect(fwd.ok && fwd.value[0]).toMatchObject({ kind: 'rule', name: 'x' });
    expect(fwd.ok && run([{ ...fwd.value[0]!, time: T, ip: '9' }], [m({ received: at(1) })]).verdicts[0]!.level).toBe('unsure');
    expect(move.ok && move.value[0]!.kind).toBe('other');
  });
  it('refuses dates without a time or in the order of a spreadsheet, and data words it does not know', () => {
    const bad = (from: string, to: string) => { const r = readMail(SAMPLE_MAIL.replace(from, to)); return r.ok ? '' : r.errors[0]; };
    expect(bad('2026-12-07 16:04', '12/7/2026 16:04')).toContain('is not a date');
    expect(bad('2026-12-07 16:04', '2026-12-07')).toContain('is not a date');
    expect(bad('name; dob; diagnosis', 'name; social security')).toContain('"social security"');
    expect(bad('name; dob; diagnosis', '')).toContain('data is empty');
    expect(bad('H1001..H1180', Array.from({ length: 8 }, (_, i) => `A${i}000000..A${i}199999`).join(' '))).toContain('more than');
  });
  it('a login counts under state law without a name', () => {
    const p: Person = { id: '1', heldFor: '', level: 'proven', why: '', subject: '', data: ['login'] };
    expect(duties([p], [], '2026-12-14T09:20')[0]!.who).toBe('Your patients, state law');
  });
  it('reads a large log in seconds', () => {
    const big = Array.from({ length: 150_000 }, (_, i) => ev({ time: at(0) + i, kind: 'bind', ids: ['a'], throttled: true }));
    const t = Date.now();
    run(big, [m({})]);
    expect(Date.now() - t).toBeLessThan(5000);
  });
});
