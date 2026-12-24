export interface Tables { starts_on: string; people: string; colleges: string; work: string }

export type DateAnswer = "keep" | "agreed" | "ask" | "stop";
export interface Choices {
  dates: Record<string, DateAnswer>;
  people: Record<string, string>;
  funding: Record<string, "yes" | "no">;
  budget: number;
  extra_hours: number;
}
export const NO_CHOICES: Choices = { dates: {}, people: {}, funding: {}, budget: 0, extra_hours: 0 };

export type Status = "on time" | "agreed" | "moved" | "late" | "nobody" | "stopped";
export interface Work {
  id: string; college: string; work: string; needs: string; hours: number; due: string;
  set_by: "incident" | "law" | "contract" | "us"; risk: "low" | "medium" | "high"; owner: string;
  status: Status; person: string; by: string | null; finish: string | null; handover: number; needs_access: boolean;
  can_move: string; movable: boolean; in_notice: boolean; able: string[];
}
export interface Call {
  id: string; kind: "move" | "miss" | "money"; college: string; contact: string; by: string;
  title: string; text: string; message: string;
}
export interface Person {
  name: string; role: string; outside: boolean; weeks: number[]; room: number[];
  alone: { short: number; by: string | null; work: string[] } | null;
}
export interface Plan {
  headline: string; alone: string; alone_missed: string[]; alone_handover: number;
  shortage: { short: number; text: string; work: string[] } | null;
  calls: Call[]; people: Person[]; work: Work[]; carried: { college: string; hours: number; cost: number }[];
  spend: number; extra: number; proven: boolean; warnings: string[]; colleges: string[]; skills: string[];
  week_starts: string[]; last_day: string; note: string; file: string;
}
export type Kind = "team" | "outside" | "extra";
export interface Option {
  kind: Kind; missed: number; moved: number; handover: number; extra: number; spend: number;
  choices: Pick<Choices, "budget" | "extra_hours">;
}
export interface Wanted { college: string; work: string; needs: string; hours: number; by: string }
export interface Answer {
  id: string; verdict: "yes" | "later" | "no" | "nobody"; title: string; contract: string; person: string;
  date: string | null; pushes: { id: string; text: string }[];
}

export class Refused extends Error {
  constructor(readonly problems: string[]) { super(problems.join(" ")); }
}

async function call<T>(path: string, body?: unknown): Promise<T> {
  let r: Response;
  try {
    r = await fetch(path, body === undefined ? {} : {
      method: "POST", headers: { "content-type": "application/json" }, body: JSON.stringify(body),
    });
  } catch {
    throw new Refused(["The server did not answer. Your numbers are still here. Try again."]);
  }
  const data = await r.json().catch(() => null);
  if (!r.ok || data === null) {
    throw new Refused(data?.problems ?? [`The server answered with an error (${r.status}). Try again.`]);
  }
  return data as T;
}

export const getSample = () => call<Tables>("/api/sample");
export const getPlan = (tables: Tables, choices: Choices) => call<Plan>("/api/plan", { tables, choices });
export const getOption = (tables: Tables, choices: Choices, kind: Kind) =>
  call<Option>("/api/option", { tables, choices, kind });
export const getAnswer = (tables: Tables, choices: Choices, request: Wanted) =>
  call<Answer>("/api/ask", { tables, choices, request });
