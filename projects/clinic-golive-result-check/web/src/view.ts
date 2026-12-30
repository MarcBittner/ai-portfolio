export type Row = { control_id: string; test: string; shown: string; patient: string; clinician: string; queue: string; reason: string; owner: string; problem: string; message: string };
export type Report = { site: string; ready: boolean; total: number; correct: number; counts: Record<string, number>; rows: Row[]; sql: string; note: string };
export type Fix = { id: string; label: string; why: string };
export type Single = Pick<Row, "test" | "shown" | "patient" | "clinician" | "queue" | "reason" | "owner">;

export const PROBLEM: Record<string, string> = {
  missed: "Urgent result not flagged",
  held: "Stuck, nobody sees it",
  twice: "Shown twice",
  stale: "Old value still shown",
  wrong: "Wrong queue",
};

export const visible = (rows: Row[], all: boolean) => (all ? rows : rows.filter((r) => r.problem));
