export type ContractType = 'FFP' | 'T&M' | 'CPFF';

export interface Work {
  id: string;
  name: string;
  authority: 'signed' | 'unsigned';
  units: number;
  accepted: number;
  inProgress: number;
  spent: number;
  toGo: number;
  unitsLast: number;
  spentLast: number;
  changeValue: number;
  stopCost: number;
}

export interface Program {
  id: string;
  name: string;
  manager: string;
  type: ContractType;
  signedValue: number;
  fee: number;
  allotted: number;
  billed: number;
  profitBooked: number;
  quarterPlan: number;
  burnMonth: number;
  work: Work[];
}

/** `on` holds the figures the decision was made on; when they change, the decision no longer counts. */
export type Decision =
  | { kind: 'manager'; reason: string; on: string }
  | { kind: 'record'; on: string }
  | { kind: 'own'; unitCost: number; reason: string; on: string }
  | { kind: 'keep'; reason: string; on: string }
  | { kind: 'stop'; on: string }
  | { kind: 'signed'; mod: string; on: string }
  | { kind: 'noticeSent'; on: string };
export type Decisions = Record<string, Decision>;

export const MIN_UNITS = 3;
export const GAP_SHARE = 0.1;
export const GAP_DOLLARS = 50_000;
export const MIN_REASON = 10;

const sum = (xs: number[]) => xs.reduce((a, b) => a + b, 0);

/** Work in progress earns half a unit until it is accepted (the 50/50 rule). */
export const earned = (w: Work) => w.accepted + w.inProgress / 2;
export const unitsLeft = (w: Work) => w.units - earned(w);

export interface Rate {
  unitCost: number;
  basis: 'quarter' | 'job';
  count: number;
}

/** What one unit has cost: this quarter when enough units were earned in it, else over the whole job. */
export function recordRate(w: Work): Rate | null {
  const recent = earned(w) - w.unitsLast;
  const lastCloseKnown = w.unitsLast > 0 || w.spentLast > 0;
  if (lastCloseKnown && recent >= MIN_UNITS && w.spent > w.spentLast) {
    return { unitCost: (w.spent - w.spentLast) / recent, basis: 'quarter', count: recent };
  }
  if (earned(w) >= MIN_UNITS && w.spent > 0) return { unitCost: w.spent / earned(w), basis: 'job', count: earned(w) };
  return null;
}

export type Verdict = 'done' | 'untested' | 'supported' | 'low' | 'high' | 'unsigned';

export interface Test {
  verdict: Verdict;
  rate: Rate | null;
  left: number;
  managerUnitCost: number | null;
  recordToGo: number;
  gap: number;
}

export function testWork(w: Work): Test {
  const left = unitsLeft(w);
  const rate = recordRate(w);
  const managerUnitCost = left > 0 ? w.toGo / left : null;
  const base = { rate, left, managerUnitCost };
  if (w.authority === 'unsigned') return { ...base, verdict: 'unsigned', recordToGo: w.toGo, gap: 0 };
  if (left <= 0 && w.toGo === 0) return { ...base, verdict: 'done', recordToGo: 0, gap: 0 };
  if (!rate) return { ...base, verdict: 'untested', recordToGo: w.toGo, gap: 0 };
  const recordToGo = left * rate.unitCost;
  const gap = recordToGo - w.toGo;
  const matters = Math.abs(gap) >= GAP_DOLLARS && Math.abs(gap) >= GAP_SHARE * Math.max(recordToGo, 1);
  return { ...base, verdict: !matters ? 'supported' : gap > 0 ? 'low' : 'high', recordToGo, gap };
}

/** Work whose cost to go is taken as the manager gave it, because too few units are done to test it. */
export const untested = (p: Program) => p.work.filter((w) => testWork(w).verdict === 'untested' && w.toGo > 0).map((w) => w.name);

export interface Forecast {
  spent: number;
  estimate: number;
  revenueTotal: number;
  profitTotal: number;
  /** Profit earned to date, or the whole loss as soon as one is expected. */
  profitToDate: number;
  quarter: number;
  lossBookedNow: boolean;
}

/** One set of money rules for every view; only the cost to go and the countable change value differ. */
export function forecast(p: Program, toGo: (w: Work) => number, countedChange: (w: Work) => number): Forecast {
  const spent = sum(p.work.map((w) => w.spent));
  const estimate = spent + sum(p.work.map(toGo));
  const signed = p.signedValue + sum(p.work.map((w) => (w.authority === 'unsigned' ? countedChange(w) : 0)));
  const done = estimate > 0 ? spent / estimate : 0;
  let revenueTotal: number;
  let revenueToDate: number;
  if (p.type === 'FFP') {
    revenueTotal = signed;
    revenueToDate = done * signed;
  } else if (p.type === 'CPFF') {
    revenueTotal = Math.min(estimate + p.fee, signed);
    revenueToDate = Math.min(spent + p.fee * done, p.allotted || signed, signed);
  } else {
    const markup = spent > 0 ? p.billed / spent : 1;
    revenueTotal = Math.min(estimate * markup, signed);
    revenueToDate = Math.min(p.billed, signed);
  }
  const profitTotal = revenueTotal - estimate;
  const lossBookedNow = profitTotal < 0;
  const profitToDate = lossBookedNow ? profitTotal : revenueToDate - spent;
  return { spent, estimate, revenueTotal, profitTotal, profitToDate, quarter: profitToDate - p.profitBooked, lossBookedNow };
}

export const managerView = (p: Program) => forecast(p, (w) => w.toGo, (w) => w.changeValue);

const flagged = (t: Test) => t.verdict === 'low' || t.verdict === 'high';

export const recordView = (p: Program) =>
  forecast(p, (w) => { const t = testWork(w); return flagged(t) ? t.recordToGo : w.toGo; }, () => 0);

export const stamp = (w: Work) =>
  [w.units, w.accepted, w.inProgress, w.spent, w.toGo, w.unitsLast, w.spentLast, w.changeValue, w.stopCost].join('|');

export const noticeStamp = (p: Program, date: string) =>
  [date, p.type, p.signedValue, p.allotted, p.billed, p.burnMonth, sum(p.work.map((w) => w.spent))].join('|');

export const workKey = (p: Program, w: Work) => `${p.id}/${w.id}`;
export const noticeKey = (p: Program) => `${p.id}//notice`;

export function liveDecision(p: Program, w: Work, ds: Decisions): Decision | null {
  const d = ds[workKey(p, w)];
  return d && d.on === stamp(w) ? d : null;
}

export function yourView(p: Program, ds: Decisions): Forecast {
  return forecast(
    p,
    (w) => {
      const d = liveDecision(p, w, ds);
      if (d?.kind === 'record') return testWork(w).recordToGo;
      if (d?.kind === 'own') return unitsLeft(w) * d.unitCost;
      if (d?.kind === 'stop') return w.stopCost;
      return w.toGo;
    },
    (w) => {
      const d = liveDecision(p, w, ds);
      return !d || d.kind === 'signed' ? w.changeValue : 0;
    },
  );
}

/** The change in this quarter's profit if this one decision were made now, against the manager's figure for the same work. */
export function quarterEffect(p: Program, w: Work, ds: Decisions, d: Decision): number {
  const without = { ...ds };
  delete without[workKey(p, w)];
  return yourView(p, { ...without, [workKey(p, w)]: d }).quarter - yourView(p, without).quarter;
}

/** What each remaining unit may cost at most before the program loses money, all else as in `f`. */
export function breakEvenUnitCost(f: Forecast, toGoNow: number, left: number): number | null {
  return left > 0 ? (f.revenueTotal - (f.estimate - toGoNow)) / left : null;
}

/**
 * Keep working unsigned, or stop and restart once signed?
 * Keep: p*V - T. Stop: p*(V - T) - S. Keeping wins only when p > 1 - S/T.
 */
export function neededConfidence(w: Work): number {
  return w.toGo <= 0 ? 0 : Math.min(1, Math.max(0, 1 - w.stopCost / w.toGo));
}

export interface Notice {
  name: string;
  clause: string;
  share: number;
  days: number;
  limit: number;
  used: number;
  /** Negative when the notice is late. */
  dueIn: number;
  runsOutIn: number;
  state: 'late' | 'soon' | 'later';
}

export const SOON_DAYS = 30;

/** FAR 52.232-22 (75% of the money allotted, 60 days ahead) and 52.232-7 (85% of the ceiling, 30 days ahead). */
export function notice(p: Program): Notice | null {
  if (p.type === 'FFP' || p.burnMonth <= 0) return null;
  const spent = sum(p.work.map((w) => w.spent));
  const perDay = (p.burnMonth * 12) / 365;
  let clause: string, share: number, days: number, limit: number, used: number, usedPerDay: number, payable: number;
  if (p.type === 'CPFF') {
    [clause, share, days, limit] = ['FAR 52.232-22', 0.75, 60, p.allotted || p.signedValue];
    [used, usedPerDay] = [spent, perDay];
    payable = 1 + p.fee / Math.max(managerView(p).estimate, 1);
  } else {
    [clause, share, days, limit] = ['FAR 52.232-7', 0.85, 30, p.signedValue];
    const markup = spent > 0 ? p.billed / spent : 1;
    [used, usedPerDay] = [p.billed, perDay * markup];
    payable = 1;
  }
  const dueIn = Math.floor((share * limit - used) / usedPerDay) - days;
  const runsOutIn = Math.floor((limit - used * payable) / (usedPerDay * payable));
  const name = p.type === 'CPFF' ? 'Funding notice' : 'Ceiling notice';
  return { name, clause, share, days, limit, used, dueIn, runsOutIn, state: dueIn < 0 ? 'late' : dueIn <= SOON_DAYS ? 'soon' : 'later' };
}

export interface OpenItem {
  program: Program;
  key: string;
  work: Work | null;
  reopened: boolean;
}

export function openItems(programs: Program[], ds: Decisions, date: string): OpenItem[] {
  return programs.flatMap((p) => {
    const items: OpenItem[] = p.work
      .filter((w) => ['low', 'high', 'unsigned'].includes(testWork(w).verdict) && !liveDecision(p, w, ds))
      .map((w) => ({ program: p, key: workKey(p, w), work: w, reopened: !!ds[workKey(p, w)] }));
    const n = notice(p);
    const nk = noticeKey(p);
    if (n && n.state !== 'later' && ds[nk]?.on !== noticeStamp(p, date)) {
      items.push({ program: p, key: nk, work: null, reopened: !!ds[nk] });
    }
    return items;
  });
}

const FIRST_DAY = Date.parse('0001-01-01T00:00:00Z');
const LAST_DAY = Date.parse('9999-12-31T00:00:00Z');
export const addDays = (iso: string, n: number) =>
  new Date(Math.max(FIRST_DAY, Math.min(LAST_DAY, Date.parse(iso + 'T00:00:00Z') + n * 86_400_000))).toISOString().slice(0, 10);

export interface Totals { manager: number; record: number; yours: number; plan: number }

export function totals(programs: Program[], ds: Decisions): Totals {
  return {
    manager: sum(programs.map((p) => managerView(p).quarter)),
    record: sum(programs.map((p) => recordView(p).quarter)),
    yours: sum(programs.map((p) => yourView(p, ds).quarter)),
    plan: sum(programs.map((p) => p.quarterPlan)),
  };
}
