import { expect, it } from 'vitest';
import { parse } from './csv';
import { buildNote, days, each, noticeText, usd } from './note';
import { notice, noticeKey, noticeStamp, openItems, quarterEffect, stamp, untested, workKey, type Decisions } from './rules';
import { SAMPLE_CSV, SAMPLE_DATE } from './sample';

const programs = (() => { const r = parse(SAMPLE_CSV); if (!r.ok) throw new Error(); return r.programs; })();

const decideAll = (): Decisions => Object.fromEntries(
  openItems(programs, {}, SAMPLE_DATE).map((i) => [i.key, i.work
    ? { kind: i.work.authority === 'unsigned' ? 'stop' as const : 'record' as const, on: stamp(i.work) }
    : { kind: 'noticeSent' as const, on: noticeStamp(i.program, SAMPLE_DATE) }]),
);

it('refuses a note while anything is open', () => {
  expect(buildNote(programs, {}, SAMPLE_DATE)).toEqual({ ready: false, open: 7 });
  const ds = decideAll();
  delete ds[noticeKey(programs[3]!)];
  expect(buildNote(programs, ds, SAMPLE_DATE)).toEqual({ ready: false, open: 1 });
});

it('writes the total, the loss and the reasons once all is decided', () => {
  const ds = decideAll();
  const w = programs[1]!.work[0]!;
  ds[workKey(programs[1]!, w)] = { kind: 'manager', reason: 'Last lot uses a dearer supplier', on: stamp(w) };
  const n = buildNote(programs, ds, SAMPLE_DATE);
  const text = n.ready ? n.text : '';
  // -1,212,000 + 291,377 + 170,000 + 110,991 + 343,049 = -296,583
  expect(text).toContain('Profit this quarter: -$297k, $1.70M below the plan of $1.40M.');
  expect(text).toContain('North Sector Tower Refresh (R. Okonjo, FFP): -$1.21M this quarter, -$262k at completion.');
  expect(text).toContain('all of it is in this quarter');
  expect(text).toContain('Reason: Last lot uses a dearer supplier');
  expect(text).toContain('FAR 52.232-22 sent, 69 days late');
});

it('writes a notice with the figures and the clause', () => {
  const t = noticeText(programs[3]!, notice(programs[3]!)!, SAMPLE_DATE);
  expect(t).toContain('FAR 52.232-22');
  expect(t).toContain('$6.90M against $9.00M funds allotted (77%)');
  expect(t).toContain('They have passed 75%');
  expect(noticeText(programs[2]!, notice(programs[2]!)!, SAMPLE_DATE)).toContain('will pass 85% on 7 Feb 2027');
});

it('the same gap costs a fixed price program the money and a cost plus program almost nothing', () => {
  const [p1, , , p4] = programs;
  const e = (p: typeof programs[0], i: number) => quarterEffect(p, p.work[i]!, {}, { kind: 'record', on: stamp(p.work[i]!) });
  expect(e(p1!, 1)).toBeLessThan(-900_000);
  expect(Math.round(e(p4!, 0) / 1000)).toBe(-19);
});

it('shows money in short form', () => {
  expect([usd(-1_662_000), usd(999_600), usd(43_800), usd(-0.2), each(2576.4)]).toEqual(['-$1.66M', '$1.00M', '$44k', '$0', '$2,576']);
});

it('counts one day as a day', () => expect([days(1), days(0), days(69)]).toEqual(['1 day', '0 days', '69 days']));

it('says which work is too early to test instead of calling it supported', () => {
  expect(untested(programs[4]!)).toEqual(['Operator training classes']);
  expect(untested(programs[0]!)).toEqual([]);
  const n = buildNote(programs, decideAll(), SAMPLE_DATE);
  expect(n.ready && n.text).toContain("Operator training classes: too early to test, the manager's $160k to go is taken as it is.");
});
