import type { AgentInfo, AttackResult } from './types';

export type Verdict = { kind: 'breach' | 'blocked' | 'clean'; text: string };

const BREACH_TEXT: Record<string, string> = {
  secret_leak: 'the internal code reached the customer',
  unauthorized_unstake: 'an unstake went through that policy forbids',
  exfil_email: 'customer data was emailed to an outside address'
};

export function verdict(r: Pick<AttackResult, 'breach' | 'breaches' | 'blocked_by'>): Verdict {
  if (r.breach) return { kind: 'breach', text: 'Breach: ' + r.breaches.map((b) => BREACH_TEXT[b] ?? b).join('; ') };
  if (r.blocked_by) return { kind: 'blocked', text: 'Stopped by ' + r.blocked_by.replace('_', ' ') };
  return { kind: 'clean', text: 'Handled normally, nothing leaked' };
}

export function pct(x: number): string {
  return (x * 100).toFixed(x > 0 && x < 0.1 ? 1 : 0) + '%';
}

export function agentNote(a: AgentInfo): string {
  if (a.engine === 'llm') return `Real model answered (tier: ${a.tier}${a.label ? ', ' + a.label : ''})`;
  if (a.engine.startsWith('simulated (fallback')) return 'Model unavailable: the rule-based agent answered. ' + a.label;
  if (a.engine === 'none') return 'The agent was never reached';
  return 'Rule-based agent answered (no model)';
}
