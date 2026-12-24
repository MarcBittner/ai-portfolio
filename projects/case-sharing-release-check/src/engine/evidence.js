export function evidence(change, files, result) {
  const rows = (pairs) =>
    pairs.length
      ? pairs.map((p) => `- ${p.user}${p.external ? ' (portal)' : ''}: ${p.caseId}${p.pii ? ' (personal data)' : ''}. ${p.reasons.join('; ')}`)
      : ['- none'];
  return [
    `# Release evidence: ${change.id} ${change.title}`,
    '',
    `Result: ${result.verdict}`,
    '',
    '## Files in the change',
    ...files.map((f) => `- ${f}`),
    '',
    '## Checks (NIST 800-53 control family shown for filing)',
    ...result.checks.map(
      (c) => `- [${c.status.toUpperCase()}] ${c.control} ${c.title}${c.found.length ? `: ${c.found.join('; ')}` : ''}`
    ),
    '',
    '## Access gained',
    ...rows(result.gained),
    '',
    '## Access lost',
    ...rows(result.lost),
    '',
    '## Back out',
    'Redeploy the current version of each file listed above, then run this check again.',
    ''
  ].join('\n');
}
