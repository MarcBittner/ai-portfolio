import { formatCents } from './compare.js';
import type { Row } from './compare.js';
import type { Exploration } from './explore.js';
import type { CaseResult, Frame, RunResult } from './types.js';

const clock = (iso: string) => iso.slice(0, 19).replace('T', ' ');

/** From the step before the first break to the step that made it wrong, without the routine saves. Needs a replayed run. */
export function shortest(r: RunResult): Frame[] {
  const { frames, problems, end } = r;
  const about = problems[0]?.about;
  const words = problems[0] && (!about || problems[0].verdict === 'false "done"');
  const trace = (v: RunResult['end']) =>
    JSON.stringify([
      ...[v.ours, v.theirs].map((rows) => rows.filter((x) => about?.includes(x.reference))),
      words ? v.told.text : '',
      problems[0] ? 0 : v.questions.length,
    ]);
  const final = trace(end);
  let last = frames.length - 1;
  if (problems[0] || end.questions.length) while (last > 0 && (!frames[last - 1]!.view || trace(frames[last - 1]!.view!) === final)) last--;
  const broken = frames.flatMap((f, i) => (f.broke ? [i] : []));
  if (broken.length) last = Math.max(last, broken.at(-1)! + 1);
  const from = broken.length ? Math.max(0, broken[0]! - 1) : 0;
  return frames.filter((f, i) => i >= from && i <= last && (!f.routine || i === last || frames[i + 1]?.broke));
}

const list = (rows: Row[]) => (rows.length ? rows.map((r) => `    ${r.reference}  ${formatCents(r.cents)}  ${r.status}`).join('\n') : '    (nothing)');

export function describeCase(r: RunResult): string {
  const steps = shortest(r).map((f, i) => `  ${String(i + 1).padStart(2)}. ${clock(f.at)}  ${f.broke ? '** ' : ''}${f.text}`);
  return [
    `CASE     ${r.id}`,
    `RESULT   ${r.verdict}`,
    ...r.problems.map((p) => `         ${p.verdict}: ${p.says}`),
    ...r.end.questions.map((q) => `         for ${q.who}: ${q.title}`),
    'STEPS    (** marks the break)',
    ...steps,
    'AT THE END',
    `  the student reads: ${r.end.told.text}`,
    '  our records:',
    list(r.end.ours),
    '  their list:',
    list(r.end.theirs),
  ].join('\n');
}

export const line = (c: CaseResult) => `  ${c.verdict.padEnd(13)} ${c.id}${c.problems[0] ? `\n                ${c.problems[0].says}` : ''}`;

export function describeExploration(e: Exploration): string {
  const asks = e.cases.filter((c) => c.verdict === 'asks a person').length;
  return [
    `${e.flow}: ${e.wrong} of ${e.cases.length} breaks go wrong, ${asks} end with a question for a person.`,
    ...(e.pairs ? [`Pairs: ${e.pairs.wrong} of ${e.pairs.cases} go wrong, ${e.pairs.asks} end with a question for a person.`] : []),
    `${e.runs} runs in ${(e.ms / 1000).toFixed(1)} s, ${e.runsPerSecond} runs per second.`,
    ...e.noBreak.filter((c) => c.problems.length).map((c) => `WITHOUT ANY BREAK this flow already fails:\n${line(c)}`),
    ...(e.smallest.length ? ['Smallest cases that go wrong:', ...e.smallest.map(line)] : []),
  ].join('\n');
}
