export type Area = "security" | "egress" | "registry" | "secrets" | "discovery";
export type Kind = "exempt" | "ignore" | "direct" | "move" | "secret" | "nowait";
export type Person = { name: string; knows: Area[]; free: number; nights: number; project: string; days: number };
export type Project = { name: string; week_cost: number; copies: boolean };
export type Input = {
  files: string; seconds: string; people: Person[]; projects: Project[]; fixes: Record<Kind, { days: number; allowed: boolean }>;
  max_nights: number; target_minutes: number; boot_host: string; chosen: string[]; hard: string[];
};
export type Step = { phase: string; from: number; up: number | null; to: number | null; on: string[]; rule: string; why: string; line: number };
export type Picture = Record<string, { ready: number | null; steps: Step[] }>;
export type Fix = { id: string; kind: Kind; title: string; gives_up: string; also: string; area: Area; days: number; who: string; allowed?: boolean };
export type Crew = { ok: boolean; who: Record<string, string>; held: string[]; paused: string[]; cost: number; why_not: string };
export type Plan = { fixes: Fix[]; days: number; minutes: number | null; in_time: boolean; staff: Crew; slowest: string; loops: number };
export type Link = { who: string; on: string[]; rule: string; why: string; line: number; text: string };
export type Loop = { members: string[]; behind: string[]; links: Link[]; options: Fix[] };
export type Answer = {
  workloads: { id: string; kind: string; line: number; seconds: number; guessed: boolean }[]; now: Picture; after: Picture;
  back_now: number; back_after: number; minutes_now: number | null; loops_now: number; loops: Loop[]; chosen: string[];
  mine: Plan; advice: Plan | null; loosened: Plan | null; cut: boolean; blocked: { members: string[]; who: string; why: string; line: number }[];
  asks: { id: string; who: string; on: string; line: number }[]; hard: string[]; outside: string[]; notes: string[];
  diff: string; files: string; checked: boolean;
};

export async function get<T>(path: string, body?: unknown): Promise<T> {
  let r: Response;
  try {
    r = await fetch(path, body === undefined ? undefined : { method: "POST", headers: { "content-type": "application/json" }, body: JSON.stringify(body), signal: AbortSignal.timeout(60_000) });
  } catch {
    throw new Error("The server did not answer. Check the connection and try again.");
  }
  const answer = await r.json().catch(() => null);
  if (r.ok && answer) return answer as T;
  throw new Error(answer?.error ?? `The server could not do this (${r.status}). Try again in a moment.`);
}
