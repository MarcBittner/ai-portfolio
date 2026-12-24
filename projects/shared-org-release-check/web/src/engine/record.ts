import { teamOf } from './standards';
import type { Analysis, Release } from './types';

const DECISION = { go: 'Deploy', stop: 'Do not deploy', review: 'Needs a person before deploying' };

export function decisionRecord(release: Release, a: Analysis): string {
  const team = (id: string) => teamOf(release, id);
  const list = (ids: string[]) => ids.map(team).join(', ') || 'none';
  const lines = [
    '# Release decision',
    '',
    `**${DECISION[a.decision]}** the release of: ${list(a.selected)}.`,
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
