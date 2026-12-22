import { SPECS, type Case, type Spec } from './changes.ts';
import { BASE, batch, compare, run, type Config } from './pipeline.ts';

export const MAX_REJECT_RATE = 0.01;
export const SHADOWS_NEEDED = 3;

export type Stage = 'checks' | 'review' | 'canary' | 'live' | 'blocked';
export interface Engineer { name: string; role: string; clinical: boolean; shadows: number }
export interface CaseResult { name: string; pass: boolean; got: string; want: string }
export interface Report { replayed: number; changed: number; sample: ReturnType<typeof compare>['changed']; rejected: number }
export interface Canary { received: number; rejected: number; rejectRate: number; flagBefore: number; flagAfter: number; rolledBack: boolean; rejectedRows: string[] }
export interface Item {
  id: string; rev: number; stage: Stage; approvals: string[]; checks: CaseResult[] | null; report: Report | null; canary: Canary | null;
}
export interface State {
  items: Item[]; engineers: Engineer[]; live: string[]; log: string[];
  caught: { checks: number; canary: number };
}

export const fresh = (): State => ({
  items: SPECS.map(s => ({ id: s.id, rev: 0, stage: 'checks', approvals: [], checks: null, report: null, canary: null })),
  engineers: [
    { name: 'Ana', role: 'Lead', clinical: true, shadows: SHADOWS_NEEDED },
    { name: 'Ben', role: 'Data pipelines', clinical: false, shadows: 2 },
    { name: 'Chi', role: 'Backend', clinical: true, shadows: SHADOWS_NEEDED },
    { name: 'Dev', role: 'Web app', clinical: false, shadows: 0 },
  ],
  live: [],
  log: [],
  caught: { checks: 0, canary: 0 },
});

export class GateError extends Error {}

const spec = (id: string): Spec => SPECS.find(s => s.id === id)!;

export function production(state: State): Config {
  return state.live.reduce((cfg, id) => {
    const item = state.items.find(i => i.id === id)!;
    return spec(id).revisions[item.rev]!.apply(cfg);
  }, BASE);
}

export function casesFor(s: Spec, rev: number): Case[] {
  return [...s.cases, ...s.revisions.slice(0, rev + 1).flatMap(r => r.extraCases ?? [])];
}

const candidate = (state: State, item: Item) => spec(item.id).revisions[item.rev]!.apply(production(state));

export function approvalsNeeded(item: Item): { count: number; clinical: boolean } {
  const changesResults = (item.report?.changed ?? 0) > 0;
  return { count: changesResults ? 2 : 1, clinical: changesResults };
}

const HISTORY = () => batch(7, 400, [
  { sample: 'H-1', marker: 'ApoB', value: 131, unit: 'mg/dL', upload: 1 },
  { sample: 'H-1', marker: 'ApoB', value: 97, unit: 'mg/dL', upload: 2 },
]);

export function act(state: State, id: string, action: string, who: string): void {
  const item = state.items.find(i => i.id === id);
  const eng = state.engineers.find(e => e.name === who);
  if (!item || !eng) throw new GateError('Unknown change or engineer.');
  const s = spec(id);
  const need = (stage: Stage) => {
    if (item.stage !== stage) throw new GateError(`${id} is at "${item.stage}", not "${stage}".`);
  };
  const note = (text: string) => state.log.unshift(`${id}: ${text}`);

  if (action === 'checks') {
    need('checks');
    const cfg = candidate(state, item);
    item.checks = casesFor(s, item.rev).map(c => {
      const got = run(cfg, c.input).results.map(r => `${r.sample} ${r.value} ${r.flag}`).join(', ') || 'rejected';
      const want = c.expect.join(', ');
      return { name: c.name, pass: got === want, got, want };
    });
    const diff = compare(production(state), cfg, HISTORY());
    item.report = { replayed: HISTORY().length, changed: diff.changed.length, sample: diff.changed.slice(0, 5), rejected: diff.rejectedAfter };
    const ok = item.checks.every(c => c.pass);
    item.stage = ok ? 'review' : 'blocked';
    if (!ok) state.caught.checks++;
    note(ok ? 'checks passed' : 'checks failed');
  } else if (action === 'revise') {
    if (item.stage !== 'blocked') throw new GateError('Only a blocked change can be revised.');
    if (!s.revisions[item.rev + 1]) throw new GateError('No further revision.');
    Object.assign(item, { rev: item.rev + 1, stage: 'checks', approvals: [], checks: null, report: null, canary: null });
    note('new revision, earlier approvals cleared');
  } else if (action === 'approve') {
    need('review');
    const rule = approvalsNeeded(item);
    if (who === s.owner) throw new GateError(`${who} ${s.author === 'agent' ? 'prompted the agent for' : 'wrote'} this change, so someone else has to review it.`);
    if (item.approvals.includes(who)) throw new GateError(`${who} already approved.`);
    item.approvals.push(who);
    if (rule.clinical && !eng.clinical) {
      eng.shadows = Math.min(SHADOWS_NEEDED, eng.shadows + 1);
      note(`${who} reviewed as a learner (${eng.shadows} of ${SHADOWS_NEEDED})`);
    } else note(`${who} approved`);
    const signers = item.approvals.map(n => state.engineers.find(e => e.name === n)!);
    if (signers.length >= rule.count && (!rule.clinical || signers.some(e => e.clinical))) item.stage = 'canary';
  } else if (action === 'canary') {
    need('canary');
    const day = batch(31, 120, s.canaryExtras);
    const d = compare(production(state), candidate(state, item), day);
    // Rollback on unreadable rows the change was meant to read.
    const unread = d.rejected.filter(r => s.canaryExtras.some(x => x.sample === r.sample));
    const rolledBack = unread.length > 0 && d.rejectRate > MAX_REJECT_RATE;
    item.canary = {
      received: day.length, rejected: d.rejectedAfter, rejectRate: d.rejectRate, rolledBack,
      flagBefore: d.flagRateBefore, flagAfter: d.flagRateAfter,
      rejectedRows: d.rejected.map(r => `${r.sample} ${r.marker} ${r.value} "${r.unit}"`),
    };
    if (rolledBack) {
      item.stage = 'blocked';
      state.caught.canary++;
      note(`canary rolled back (${d.rejectedAfter} of ${day.length} rows unreadable)`);
    } else {
      item.stage = 'live';
      state.live.push(id);
      for (const other of state.items) {
        if (other.id !== id && other.stage !== 'live') Object.assign(other, { stage: 'checks', approvals: [], checks: null, report: null, canary: null });
      }
      note('canary healthy, released. Open changes must re-run checks against the new production');
    }
  } else throw new GateError('Unknown action.');
}

export function grant(state: State, name: string, who: string): void {
  if (who !== 'Ana') throw new GateError('Only the lead (Ana) grants clinical sign-off.');
  const eng = state.engineers.find(e => e.name === name);
  if (!eng || eng.clinical) throw new GateError('Nothing to grant.');
  if (eng.shadows < SHADOWS_NEEDED) throw new GateError(`${name} has ${eng.shadows} of ${SHADOWS_NEEDED} shadowed reviews.`);
  eng.clinical = true;
  state.log.unshift(`Team: ${name} now signs off result-changing changes`);
}

export function view(state: State) {
  return {
    items: state.items.map(i => {
      const s = spec(i.id);
      return {
        ...i, title: s.title, spec: s.spec, author: s.author, owner: s.owner, note: s.revisions[i.rev]!.note, diff: s.revisions[i.rev]!.diff,
        cases: casesFor(s, i.rev).map(c => c.name), need: approvalsNeeded(i), canRevise: i.stage === 'blocked' && !!s.revisions[i.rev + 1],
      };
    }),
    engineers: state.engineers.map(e => ({
      ...e,
      owns: state.items.filter(i => spec(i.id).owner === e.name && i.stage !== 'live').map(i => i.id),
      waiting: state.items.filter(i => i.stage === 'review' && spec(i.id).owner !== e.name && !i.approvals.includes(e.name)).map(i => i.id),
    })),
    caught: state.caught, shipped: state.live.length, log: state.log.slice(0, 12), shadowsNeeded: SHADOWS_NEEDED,
  };
}
export type View = ReturnType<typeof view>;
