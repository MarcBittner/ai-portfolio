export type TeamCode = "PLAT" | "WEB" | "MOB" | "AI";
export type Priority = 0 | 1 | 2 | 3 | 4;
export type Label = "Bug" | "Performance" | "Feature" | "Improvement" | "Security" | "Docs";
export type Status = "todo" | "in_progress" | "done";

export interface Team { code: TeamCode; name: string; lead: string }
export interface Member { id: string; name: string; kind: "human" | "agent"; teams: TeamCode[] }
export interface Issue {
  id: string; title: string; text: string; team: TeamCode; priority: Priority; labels: Label[];
  assignee: string | null; status: Status; comments: { by: string; body: string }[];
}

export type Source = "rules" | "model" | "default";
export interface Field<T> { value: T | null; source: Source; note?: string }
export interface Intake {
  redactedText: string; redactions: string[]; instructionLike: boolean;
  title: Field<string>; team: Field<TeamCode>; priority: Field<Priority>; labels: Label[]; assignee: string | null;
  duplicates: { id: string; title: string; score: number }[];
  modelCalls: number; tierLabel: string; note: string;
}
