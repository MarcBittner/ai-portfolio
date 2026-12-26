export type Basis = "base" | "salt";
export type Rules = { unit: string; strength: string; qty: string; basis: Record<string, Basis> };
export type Files = { past: string; sheets: string; ingredients: string; today: string; after?: string };
export type Match = {
  by: string; model: boolean; refused: string[]; private: string[];
  orders: Record<string, string>; sheets: Record<string, string>;
  orders_head: string[]; sheets_head: string[]; orders_missing: string[]; sheets_missing: string[];
};
export type Rule = {
  id: string; title: string; state: "settled" | "open" | "answered" | "not seen"; best: string; selected: string;
  standing: string[]; against: number; options: { value: string; label: string; fits: number }[];
};
export type Order = { rx: string; drug: string; said: string; would: string; made: string; ratio: number | null; status: string; why: string };
export type Question = { id: string; text: string; why: string; options: { label: string; set: Record<string, string>; aside?: string }[] };
export type Config = { reading: string[]; standing: string[][]; known: Record<string, [number, number] | null>; [k: string]: unknown };
export type Proof = {
  verdict: "stop" | "part" | "go"; lost: boolean; wrong: number; same: number; compared: number; not_compared: number; unexplained: number;
  extra_percent: number; worst: Order | null; rules: Rule[]; orders: Order[]; questions: Question[]; config: Config;
  suggested: Rules; handover: string;
};
export type Job = { order: string; ingredient: string; powder: string; label_strength: string; label_mg: number; powder_mg_per_tablet: number; tablets: number };
export type Line = { rx: string; drug: string; why: string; rule?: string };
export type Run = {
  stop: string | null; known_read: number; known_changed: { rx: string; drug: string; made: string; reads: string }[];
  proposal: { reading: string[]; standing: string[][]; fits: number; fits_now: number; of: number } | null;
  print: { rx: string; drug: string; job: Job }[]; held: Line[]; skipped: Line[];
};

export async function call(path: string, body?: unknown): Promise<Response> {
  let r: Response;
  try {
    r = await fetch(path, body === undefined ? undefined : { method: "POST", headers: { "content-type": "application/json" }, body: JSON.stringify(body) });
  } catch {
    throw new Error("The server did not answer. Check the connection and try again.");
  }
  if (r.ok) return r;
  let said = "";
  try { said = (await r.json()).error; } catch { /* not JSON */ }
  throw new Error(said || `The server could not do this (${r.status}). Try again in a moment.`);
}
export const get = async <T,>(path: string, body?: unknown): Promise<T> => (await call(path, body)).json();
