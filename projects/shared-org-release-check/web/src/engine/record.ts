import { teamOf } from './standards';
import type { Analysis, Edit, Release } from './types';

const DECISION = { go: 'Ready for a validation deploy', stop: 'Do not deploy', review: 'Needs a person before deploying' };

export function decisionRecord(release: Release, a: Analysis, all: Edit[]): string {
  const edits = all.filter((e) => e.set === 'production' || a.selected.includes(e.set));
  const team = (id: string) => teamOf(release, id);
  const list = (ids: string[]) => ids.map(team).join(', ') || 'none';
  const lines = [
    '# Release decision',
    '',
    `**${DECISION[a.decision]}**: ${list(a.selected)}.`,
    `Recommended for this window: ${list(a.recommended)}.`,
    '',
    '## Saves checked',
    ...a.results.map((r) => {
      const name = release.saves.find((s) => s.id === r.saveId)!.name;
      const detail = [
        ...r.errors.map((e) => `refused by ${r.blockers.join(', ')}: ${e}`),
        ...r.mismatches.map((m) => `${m.field} ends as ${m.actual ?? 'empty'}, expected ${m.expected}`),
        ...r.reasons,
      ];
      const why = r.verdict === 'pass' ? '' : ` (${detail.join('; ') || 'saved, but it must be refused'}; needs: ${list(r.cause)})`;
      return `- ${r.verdict.toUpperCase()} ${name}${why}`;
    }),
    '',
    ...(a.uncovered.length ? [...a.uncovered.map((u) => `- NOT RUN No save runs ${u.name} (${team(u.set)}).`), ''] : []),
    '## Changes this decision depends on',
    ...(edits.length
      ? edits.flatMap((e) => [
          `- ${team(e.set)}: ${e.title}. ${e.consequence}`.trimEnd(),
          ...e.paths.map((p) => `  - file: ${p}`),
          ...(e.preview ? ['', '  ```', ...e.preview.split('\n').map((l) => `  ${l}`), '  ```', ''] : []),
        ])
      : ['- None. The change sets are as their teams sent them.']),
    '',
    '## Standards',
    ...(a.findings.length ? a.findings.map((f) => `- ${f.severity.toUpperCase()} ${team(f.set)}: ${f.message}`) : ['- No findings.']),
    '',
    '## Held back',
    ...(a.leftOut.length ? a.leftOut.map((l) => `- ${team(l.id)}: ${l.reason}`) : ['- Nothing.']),
    '',
    '## What was not checked',
    'This is a model of the order of execution for the saves listed. It does not replace a validation deploy, Apex tests or a sandbox run.',
    '',
  ];
  return lines.join('\n');
}
