import type { Played } from './view.js';
import type { Ms } from './types.js';

export function firstWrong(p: Played): { first: Ms | null; last: Ms | null } {
  const wrong = new Set(p.repairs.findings.filter((f) => f.kind !== 'unsure').map((f) => f.bid));
  const times = p.run.answers.filter((a) => wrong.has(a.id)).map((a) => a.answeredAt);
  return times.length ? { first: Math.min(...times), last: Math.max(...times) } : { first: null, last: null };
}
