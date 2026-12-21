export type Night = { date: string; latencyMin: number; awakeMin: number; sleepMin: number; timeInBedMin: number; mood: number; efficiency: number };
export type Summary = { nights: number; avgEfficiency: number; avgLatency: number; avgSleepMin: number; lowStreak: number; stage: string; advice: string; windowChange: number };
export type Patient = { id: string; name: string; program: string; windowMin: number; reviewRequested: boolean; clinicianNotes: string[]; nights: Night[]; summary: Summary };
export type QueueItem = { reason: string; severity: number; patient: Patient };

export async function gql<T>(query: string, variables: Record<string, unknown> = {}): Promise<T> {
  const r = await fetch("/graphql", { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify({ query, variables }) });
  const j = await r.json();
  if (j.errors?.length) throw new Error(j.errors[0].message);
  return j.data as T;
}

const NIGHT = "date latencyMin awakeMin sleepMin timeInBedMin mood efficiency";
const SUMMARY = "nights avgEfficiency avgLatency avgSleepMin lowStreak stage advice windowChange";
export const PATIENT = `id name program windowMin reviewRequested clinicianNotes nights { ${NIGHT} } summary { ${SUMMARY} }`;
