import { CASES } from './clients.ts';
import { CHECKS, GUARDS, POLICIES, SETTING_KEYS, STATES, TOOLS } from './parts.ts';
import type { Settings } from './types.ts';

export function reuse(first: Settings, second: Settings) {
  const same = (a: unknown, b: unknown) => JSON.stringify(a) === JSON.stringify(b);
  const changed = SETTING_KEYS.filter((k) => !same(first[k], second[k]));
  const newCases = CASES.spa.filter((c, i) => c.text !== CASES.gym[i]!.text || c.member !== CASES.gym[i]!.member).length;
  const parts = [
    { part: 'tools', reused: TOOLS.length, new: 0 },
    { part: 'guardrails', reused: GUARDS.length, new: 0 },
    { part: 'ingestion checks', reused: CHECKS.length, new: 0 },
    { part: 'workflow states', reused: STATES.length, new: 0 },
    { part: 'policy passage templates', reused: POLICIES.length, new: 0 },
    { part: 'settings', reused: SETTING_KEYS.length - changed.length, new: changed.length },
    { part: 'eval conversations', reused: CASES.spa.length - newCases, new: newCases },
  ];
  return { parts, changed, reused: parts.reduce((a, p) => a + p.reused, 0), added: parts.reduce((a, p) => a + p.new, 0) };
}
