import { history, lines, teams, type Change, type LineId } from "./data.js";

export interface Metrics {
  cycleDays: number;
  predictability: number;
  changeFailureRate: number;
  escapedRate: number;
}

const data = history();

export function median(values: number[]): number {
  if (values.length === 0) return 0;
  const s = [...values].sort((a, b) => a - b);
  const mid = Math.floor(s.length / 2);
  return s.length % 2 ? s[mid]! : (s[mid - 1]! + s[mid]!) / 2;
}

const ratio = (part: number, whole: number) => (whole ? part / whole : 0);

export function metricsFor(teamIds: string[], quarter: number): Metrics {
  const mine = <T extends { team: string; quarter: number }>(rows: T[]) =>
    rows.filter((r) => r.quarter === quarter && teamIds.includes(r.team));
  const changes = mine(data.changes);
  const sprints = mine(data.sprints);
  const defects = mine(data.defects);
  return {
    cycleDays: Math.round(median(changes.map((c) => c.cycleDays)) * 10) / 10,
    predictability: ratio(sum(sprints.map((s) => s.delivered)), sum(sprints.map((s) => s.committed))),
    changeFailureRate: ratio(changes.filter((c) => c.failed).length, changes.length),
    escapedRate: ratio(defects.filter((d) => d.escaped).length, defects.length),
  };
}

function sum(values: number[]): number {
  return values.reduce((a, b) => a + b, 0);
}

export function lineTeams(line: LineId): string[] {
  return teams.filter((t) => t.line === line).map((t) => t.id);
}

export function lineScorecards() {
  return lines.map((l) => ({
    ...l,
    now: metricsFor(lineTeams(l.id), 4),
    yearAgo: metricsFor(lineTeams(l.id), 1),
    trend: [1, 2, 3, 4].map((q) => metricsFor(lineTeams(l.id), q)),
  }));
}

export function aiAdoption() {
  const failure = (rows: Change[]) => ratio(rows.filter((c) => c.failed).length, rows.length);
  return teams.map((t) => {
    const recent = data.changes.filter((c) => c.team === t.id && c.quarter >= 3);
    const ai = recent.filter((c) => c.aiAssisted);
    const other = recent.filter((c) => !c.aiAssisted);
    const aiFailure = failure(ai);
    const otherFailure = failure(other);
    const flag = aiFailure - otherFailure > 0.05;
    return {
      team: t.name,
      line: lines.find((l) => l.id === t.line)!.name,
      aiShare: ratio(ai.length, recent.length),
      aiCycleDays: Math.round(median(ai.map((c) => c.cycleDays)) * 10) / 10,
      otherCycleDays: Math.round(median(other.map((c) => c.cycleDays)) * 10) / 10,
      aiFailure,
      otherFailure,
      coaching: flag
        ? "AI-assisted changes fail more often. Require a test with each one and a second reviewer."
        : "Quality holds. Share this team's review habits.",
      flag,
    };
  });
}
