/** can: works at normal speed. learning: may take it, at LEARNER_FACTOR the time. */
export type Level = "can" | "learning";
export type Person = {
  name: string; role: string; skills: Record<string, Level>;
  support: number; supportSkill: string; awayFrom: number; awayDays: number; goal: string;
};
export type Task = { id: string; project: string; title: string; skill: string; days: number; needs: string[]; optional: boolean; teach?: { teacher: string; learner: string } };
export type Project = { id: string; name: string; promised: number | null; to: string };
export type Done = { title: string; estimate: number; actual: number };
/** Days are working days from today, counted from 0. Projects are in order of priority. */
export type Team = { today: string; people: Person[]; projects: Project[]; tasks: Task[]; history: Done[]; meetings: number };

export type Slot = { task: string; person: string; helper: string | null; ready: number; start: number; end: number; after: string | null; waitedFor: string | null };
export type Outcome = { chance: number | null; likely: number; late: number; offer: number; blockers: { person: string; runs: number }[] };
export type Forecast = { byProject: Record<string, Outcome>; middle: Slot[]; stuck: string[] };
export type Move = { id: string; label: string; why: string; team: Team };
export type Option = Move & { forecast: Forecast; safe: number; worst: number };
