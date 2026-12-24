export const PARTS = ["rights", "versions", "passage", "words", "floor"] as const;
export type Part = (typeof PARTS)[number];
export type Tables = Record<string, string>;
export type Choice = { mode: "same" | "team"; value?: string | null };
export type Plan = Record<Part, Choice> & { changes: Record<string, Partial<Record<Part, string>>> };

export type Hit = {
  doc: string | null; title: string; passage: string; match: number; allowed: boolean; status: string; floor: number;
  tried: string | null; right: boolean;
};
export type Question = {
  n: number; question: string; reader: string; expect: string | null; contains: string; must: boolean;
  state: "fixed" | "broken" | "right" | "wrong"; own: Hit; plan: Hit; cause: Part[];
};
export type Verdict = "stop" | "worse" | "first" | "few" | "clear" | "unclear" | "same";
export type Tip = { part: Part; from: string; to: string; fixed: number; must: number; question: string };
export type Team = {
  team: string; total: number; ownRight: number; planRight: number; fixed: number; broken: number; mustFailing: number;
  mustFixed: number; mustBroken: number; verdict: Verdict; chance: number; settings: Record<Part, string>;
  ownSettings: Record<Part, string>; questions: Question[]; tip: Tip | null;
  move: { hours: number; free: number; weeks: number | null; gap: number; pause: string | null; covers: boolean };
};
export type Advice = {
  part: Part; mode: "same" | "team"; value: string | null; why: string; faults: number;
  options: { value: string; fixed: number; broken: number; brokenTeams: string[] }[];
  log: { week: number; team: string; fault: string; hours: number }[];
};
export type Result = {
  teams: Team[]; advice: Advice[]; shared: Part[];
  replay: {
    today_hours: number; owner_hours: number; team_hours: number; requests: number; longest_wait: number;
    unfinished: number; overloaded: boolean; repeats: number;
  };
  headline: { code: "stop" | "bottleneck" | "go" | "nothing"; own: number; plan: number; total: number; stop: string[]; worse: string[]; few: string[] };
};
export type Note = { lines: { label: string; text: string }[]; text: string | null; source: string };
export type Inputs = { tables: Tables | null; plan: Plan; owner: number; request: number };

export class ApiError extends Error {
  constructor(message: string, readonly table?: string, readonly line?: number) { super(message); }
}

async function call<T>(path: string, body?: unknown): Promise<T> {
  let r: Response;
  try {
    r = await fetch(path, body === undefined ? { signal: AbortSignal.timeout(30000) } : {
      method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify(body),
      signal: AbortSignal.timeout(30000),
    });
  } catch {
    throw new ApiError("The server did not answer. Your choices are kept in this browser.");
  }
  const data = await r.json().catch(() => null);
  if (!r.ok || !data) throw new ApiError(data?.message ?? "The server could not answer this.", data?.table, data?.line);
  return data as T;
}

const payload = (i: Inputs) => ({ tables: i.tables, plan: i.plan, owner_hours: i.owner, request_hours: i.request });
export const getSample = () => call<Tables>("/api/sample");
export const evaluate = (i: Inputs) => call<Result>("/api/evaluate", payload(i));
export const writeNote = (i: Inputs, team: string) => call<Note>("/api/note", { ...payload(i), team });
