export const QUEUES = [
  { id: 'claims-en', name: 'Claims English', maxContacts: 25 },
  { id: 'claims-es', name: 'Claims Español', maxContacts: 10 },
];

export const ROUTING_PROFILES = [
  { name: 'English claims', queues: [{ id: 'claims-en', priority: 1, delaySeconds: 0 }] },
  { name: 'Bilingual claims', queues: [{ id: 'claims-es', priority: 1, delaySeconds: 0 }, { id: 'claims-en', priority: 2, delaySeconds: 30 }] },
];

export const AGENTS = [
  { name: 'M. Hollis', profile: 'English claims' },
  { name: 'T. Nguyen', profile: 'English claims' },
  { name: 'A. Salazar', profile: 'Bilingual claims' },
];

export const QUICK_CONNECTS = [
  { name: 'Adjudicator on duty', type: 'Queue' },
  { name: 'Identity verification unit', type: 'Phone number' },
  { name: 'Shift supervisor', type: 'Agent' },
];

export function agentFor(queueId: string, turn: number): string {
  const ranked = AGENTS.map((a) => ({
    name: a.name,
    priority: ROUTING_PROFILES.find((p) => p.name === a.profile)!.queues.find((q) => q.id === queueId)?.priority,
  })).filter((a): a is { name: string; priority: number } => a.priority !== undefined);
  const best = Math.min(...ranked.map((a) => a.priority));
  const group = ranked.filter((a) => a.priority === best);
  return group[turn % group.length].name;
}
