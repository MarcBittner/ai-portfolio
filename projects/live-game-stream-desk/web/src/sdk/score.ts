export interface Play {
  at: number;
  team: string;
}

/** The score as of the moment being watched, not the moment the goal was tapped. */
export function scoreAt(plays: Play[], gameSec: number): Record<string, number> {
  const score: Record<string, number> = { Hawks: 0, Otters: 0 };
  for (const p of plays) if (p.at <= gameSec) score[p.team] += 1;
  return score;
}
