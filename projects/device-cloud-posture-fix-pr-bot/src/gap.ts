import { RULES, SEVERITY_WEIGHT } from './rules';
import { Finding } from './types';

export interface GapRow {
  rule: string;
  title: string;
  cis: string;
  hipaa: string;
  open: number;
  phi: number;
  exceptions: number;
  status: 'gap' | 'closed';
}

export interface GapReport {
  rows: GapRow[];
  priorities: Finding[];
  markdown: string;
}

// PHI first, then severity; items that need a human decision sort after items the bot can fix.
const rank = (f: Finding) => (f.phi ? 1000 : 0) + SEVERITY_WEIGHT[f.severity] * 10 + (f.exception ? 0 : 1);

export function gapReport(findings: Finding[]): GapReport {
  const rows: GapRow[] = Object.entries(RULES).map(([rule, d]) => {
    const hit = findings.filter((f) => f.rule === rule);
    return { rule, title: d.title, cis: d.cis, hipaa: d.hipaa, open: hit.length, phi: hit.filter((f) => f.phi).length, exceptions: hit.filter((f) => f.exception).length, status: hit.length ? 'gap' : 'closed' };
  });
  const priorities = [...findings].sort((a, b) => rank(b) - rank(a));
  const markdown = [
    '# AWS gap analysis: CIS and HIPAA',
    '',
    `${findings.length} open findings across ${rows.filter((r) => r.status === 'gap').length} of ${rows.length} checks; ${findings.filter((f) => f.phi).length} on resources tagged as patient data.`,
    'Covers only these checks in the Terraform shown. It is not a compliance attestation.',
    '',
    '| Check | CIS AWS 1.4 | HIPAA 45 CFR | Open | On patient data | Status |',
    '|---|---|---|---|---|---|',
    ...rows.map((r) => `| ${r.rule} ${r.title} | ${r.cis || 'no match'} | ${r.hipaa} | ${r.open} | ${r.phi} | ${r.status} |`),
    '',
    '## Immediate priorities',
    '',
    ...(priorities.length
      ? priorities.map((f, i) => `${i + 1}. ${f.phi ? '[patient data] ' : ''}${f.severity}: ${f.title} (${f.address}, ${f.file}:${f.line}). ${f.exception ? `Needs an owner decision: ${f.exception}.` : 'Fix PR available.'}`)
      : ['None open.']),
    '',
  ].join('\n');
  return { rows, priorities, markdown };
}
