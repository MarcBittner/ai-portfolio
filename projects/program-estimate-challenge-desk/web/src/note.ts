import {
  addDays, liveDecision, notice, noticeKey, noticeStamp, openItems, testWork, totals, untested, yourView, type Decisions, type Notice, type Program,
} from './rules';

export function usd(n: number): string {
  const a = Math.abs(n);
  const s = a >= 999_500 ? `$${(a / 1e6).toFixed(2)}M` : a >= 1000 ? `$${Math.round(a / 1000)}k` : `$${Math.round(a)}`;
  return n < 0 && s !== '$0' ? `-${s}` : s;
}

export const days = (n: number) => `${n} ${n === 1 ? 'day' : 'days'}`;

/** A unit cost needs its cents or hundreds: $2,576, not $3k. */
export const each = (n: number) => (Math.abs(n) >= 20_000 ? usd(n) : `$${Math.round(n).toLocaleString('en-US')}`);

export function day(iso: string): string {
  return new Date(iso + 'T00:00:00Z').toLocaleDateString('en-GB', { day: 'numeric', month: 'short', year: 'numeric', timeZone: 'UTC' });
}

export function noticeText(p: Program, n: Notice, date: string): string {
  const what = n.clause === 'FAR 52.232-22' ? 'costs incurred' : 'payments and costs accrued';
  const limit = n.clause === 'FAR 52.232-22' ? 'funds allotted' : 'ceiling price';
  const level = Math.round(n.share * 100);
  return [
    `To: Contracting Officer`,
    `Subject: Notice under ${n.clause}, ${p.name}`,
    ``,
    `As of ${day(date)}, ${what} are ${usd(n.used)} against ${usd(n.limit)} ${limit} (${Math.round((n.used / n.limit) * 100)}%).`,
    n.used > n.share * n.limit
      ? `They have passed ${level}% of the ${limit}.`
      : `At the present rate they will pass ${level}% on ${day(addDays(date, n.dueIn + n.days))}.`,
    n.runsOutIn > 0
      ? `At the present rate the ${limit} will be used up on ${day(addDays(date, n.runsOutIn))}.`
      : `The ${limit} is already used up.`,
    `Please tell us by return whether the ${limit} will be raised, so that work can continue.`,
  ].join('\n');
}

export type Note = { ready: false; open: number } | { ready: true; text: string };

/** No note while an item is open: the total would still hold a manager's figure that nobody has answered for. */
export function buildNote(programs: Program[], ds: Decisions, date: string): Note {
  const open = openItems(programs, ds, date).length;
  if (open) return { ready: false, open };
  const t = totals(programs, ds);
  const gap = t.yours - t.plan;
  const lines = [
    `Division forecast, quarter closing ${day(date)}`,
    ``,
    `Profit this quarter: ${usd(t.yours)}, ${usd(Math.abs(gap))} ${gap < 0 ? 'below' : 'above'} the plan of ${usd(t.plan)}.`,
    `The program managers' figures added up to ${usd(t.manager)}.`,
  ];
  for (const p of programs) {
    const y = yourView(p, ds);
    lines.push('', `${p.name} (${p.manager}, ${p.type}): ${usd(y.quarter)} this quarter, ${usd(y.profitTotal)} at completion.`);
    if (y.lossBookedNow) lines.push(`  A loss is expected, so all of it is in this quarter.`);
    for (const w of p.work) {
      if (untested(p).includes(w.name)) lines.push(`  ${w.name}: too early to test, the manager's ${usd(w.toGo)} to go is taken as it is.`);
      const d = liveDecision(p, w, ds);
      if (!d) continue;
      const v = testWork(w);
      if (d.kind === 'record') lines.push(`  ${w.name}: cost to go set to ${usd(v.recordToGo)}, from the ${each(v.rate?.unitCost ?? 0)} each on record. The manager had ${usd(w.toGo)}.`);
      if (d.kind === 'manager') lines.push(`  ${w.name}: the manager's ${usd(w.toGo)} to go stands. Reason: ${d.reason}`);
      if (d.kind === 'own') lines.push(`  ${w.name}: my figure, ${each(d.unitCost)} each for ${v.left} left. Reason: ${d.reason}`);
      if (d.kind === 'stop') lines.push(`  ${w.name}: stopped until the change is signed. ${usd(w.spent)} is spent without a signature; ${usd(w.changeValue)} is not counted.`);
      if (d.kind === 'keep') lines.push(`  ${w.name}: work goes on unsigned, ${usd(w.toGo)} more at our own risk; ${usd(w.changeValue)} is not counted. Reason: ${d.reason}`);
      if (d.kind === 'signed') lines.push(`  ${w.name}: signed as ${d.mod}, ${usd(w.changeValue)} counted.`);
    }
    const n = notice(p);
    if (n && ds[noticeKey(p)]?.on === noticeStamp(p, date)) {
      lines.push(`  ${n.name} under ${n.clause} sent${n.dueIn < 0 ? `, ${days(-n.dueIn)} late` : ''}. Money runs out ${n.runsOutIn > 0 ? day(addDays(date, n.runsOutIn)) : 'now'}.`);
    }
  }
  return { ready: true, text: lines.join('\n') };
}
