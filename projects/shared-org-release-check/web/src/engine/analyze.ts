import { assemble, componentsOf } from './org';
import { simulate } from './simulate';
import { review, teamOf } from './standards';
import type { Analysis, Finding, Outcome, Release, Result, Save } from './types';

export const MAX_CHANGE_SETS = 10;

export const runSave = (release: Release, save: Save, sets: string[]): Outcome => simulate(assemble(release, sets), save);

interface Combination {
  sets: string[];
  outcomes: Outcome[];
  findings: Finding[];
}

function combinations(release: Release): Combination[] {
  const ids = release.changeSets.map((c) => c.id);
  return Array.from({ length: 2 ** ids.length }, (_, mask) => {
    const sets = ids.filter((_, i) => mask & (1 << i));
    return { sets, ...check(release, sets) };
  });
}

/** The chosen change sets only, without searching the other combinations. */
export function check(release: Release, selected: string[]) {
  const org = assemble(release, selected);
  return {
    outcomes: release.saves.filter((s) => s.owner === 'production' || selected.includes(s.owner)).map((s) => simulate(org, s)),
    findings: review(release, selected, org, release.changeSets.map((c) => componentsOf(c.files, c.id))),
  };
}

const releasable = (c: Combination) =>
  c.outcomes.every((o) => o.verdict === 'pass') && !c.findings.some((f) => f.severity === 'block');

const within = (small: string[], big: string[]) => small.every((id) => big.includes(id));

export function analyze(release: Release, selected: string[]): Analysis {
  if (release.changeSets.length > MAX_CHANGE_SETS) throw new Error(`At most ${MAX_CHANGE_SETS} change sets in one window.`);
  const all = combinations(release);
  const chosen = release.changeSets.map((c) => c.id).filter((id) => selected.includes(id));
  const current = all.find((c) => c.sets.join() === chosen.join())!;
  const smallestFirst = [...all].sort((a, b) => a.sets.length - b.sets.length);

  const results: Result[] = current.outcomes.map((outcome) => {
    if (outcome.verdict === 'pass') return { ...outcome, cause: [] };
    const cause = smallestFirst.find(
      (c) => within(c.sets, chosen) && c.outcomes.some((o) => o.saveId === outcome.saveId && o.verdict !== 'pass'),
    )!;
    return { ...outcome, cause: cause.sets };
  });

  const must = (c: Combination) => c.sets.filter((id) => release.changeSets.find((s) => s.id === id)!.mustShip).length;
  // Ties go to the change sets nearer the top of the queue.
  const rank = (c: Combination) => c.sets.reduce((sum, id) => sum + 2 ** -release.changeSets.findIndex((s) => s.id === id), 0);
  const best = all
    .filter((c) => releasable(c) && within(c.sets, chosen))
    .sort((a, b) => must(b) - must(a) || b.sets.length - a.sets.length || rank(b) - rank(a))[0];
  const recommended = best?.sets ?? [];

  const leftOut = chosen.filter((id) => !recommended.includes(id)).map((id) => {
    if (!best) return { id, reason: `Production alone already ${all[0].outcomes.some((o) => o.verdict === 'fail') ? 'fails' : 'leaves unproved'} a save that must keep working. Fix that first.` };
    const tried = all.find((c) => within(c.sets, [...recommended, id]) && c.sets.length === recommended.length + 1)!;
    const save = tried.outcomes.find((o) => o.verdict !== 'pass');
    const finding = tried.findings.find((f) => f.severity === 'block');
    const name = save && release.saves.find((s) => s.id === save.saveId)!.name;
    const alongside = recommended.length ? ` alongside ${recommended.map((r) => teamOf(release, r)).join(', ')}` : '';
    const reason = save
      ? `Adding it${alongside} ${save.verdict === 'unknown' ? 'leaves a result this tool cannot prove for' : 'breaks'} "${name}".`
      : finding ? finding.message : 'It cannot be added.';
    return { id, reason };
  });

  const findings = current.findings;
  const run = new Set(results.flatMap((r) => r.trace.map((s) => `${s.set}:${s.component}`)));
  const uncovered = assemble(release, chosen)
    .filter((c) => c.set !== 'production' && !c.unreadable && !c.off && (c.kind === 'trigger' || (c.kind === 'flow' && c.flow?.active) || (c.kind === 'rule' && c.rule!.active)))
    .filter((c) => !run.has(`${c.set}:${c.name}`))
    .map((c) => ({ set: c.set, name: c.name }));
  const stop = results.some((r) => r.verdict === 'fail') || findings.some((f) => f.severity === 'block');
  const unsure = results.some((r) => r.verdict === 'unknown') || uncovered.length > 0;
  return { selected: chosen, results, findings, decision: stop ? 'stop' : unsure ? 'review' : 'go', uncovered, recommended, leftOut };
}
