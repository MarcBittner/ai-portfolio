export type Team = { name: string; systems: string; onCall: string | null };

export const TEAMS: Team[] = [
  { name: "Front end", systems: "Next.js front end", onCall: "Priya N." },
  { name: "CMS and back end", systems: "WordPress VIP CMS", onCall: "Marcus O." },
  { name: "Data and AI", systems: "Python content API", onCall: "Lin W." },
  { name: "Revenue platforms", systems: "Ad stack", onCall: null },
];

export const ENGINEERS = ["Sam R.", "Dana K.", "Ivo P."];

export type Deploy = { team: string; leadHours: number; failed: boolean; restoreMinutes?: number };

const PAST_WEEKS = 4;

function history(team: string, count: number, lead: number, failures: number[]): Deploy[] {
  return Array.from({ length: count }, (_, i) => ({
    team,
    leadHours: lead + ((i * 7) % 11) - 5,
    failed: i < failures.length,
    restoreMinutes: failures[i],
  }));
}

export const HISTORY: Deploy[] = [
  ...history("Front end", 38, 20, [35, 50, 42]),
  ...history("CMS and back end", 22, 31, [65, 80]),
  ...history("Data and AI", 17, 27, [40]),
  ...history("Revenue platforms", 9, 90, [150, 210, 185]),
];

export function median(values: number[]): number {
  if (!values.length) return 0;
  const s = [...values].sort((a, b) => a - b);
  const mid = Math.floor(s.length / 2);
  return s.length % 2 ? s[mid] : (s[mid - 1] + s[mid]) / 2;
}

export type Score = { team: string; perWeek: number; leadHours: number; failureRate: number; restoreMinutes: number };

export function scorecard(extra: Deploy[] = []): Score[] {
  const all = [...HISTORY, ...extra];
  return TEAMS.map(({ name }) => {
    const rows = all.filter((d) => d.team === name);
    const failed = rows.filter((d) => d.failed);
    return {
      team: name,
      perWeek: rows.length / PAST_WEEKS,
      leadHours: median(rows.map((d) => d.leadHours)),
      failureRate: failed.length / rows.length,
      restoreMinutes: median(failed.flatMap((d) => (d.restoreMinutes === undefined ? [] : [d.restoreMinutes]))),
    };
  });
}
