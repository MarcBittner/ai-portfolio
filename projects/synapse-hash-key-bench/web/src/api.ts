export interface Spread { rows: number[]; hot: number | null; skew: number; value?: string; value_rows?: number }
export interface Step { kind: string; text: string; gb: number }
export interface QueryCost { index: number; read: number; moved: number; cost: number; week: number; steps: Step[] }
export interface Rung { cost: number; copying: number; changed: string[]; designs: Record<string, string>; queries: QueryCost[]; tables: Record<string, Spread>; script: string }
export interface Bench { tables: Record<string, Spread>; options: Record<string, Record<string, number>>; problems: Record<string, string>; rungs: Rung[] }
export interface TableInfo { name: string; columns: { name: string; type: string }[]; rows: number; gb: number; options: string[] }
export interface QueryIn { name: string; runs: number; sql: string }
export interface Setup { designs: Record<string, string>; loads: Record<string, number>; queries: QueryIn[]; guests: number; move_factor: number }
export interface Sample extends Setup { shares: number[]; scale: number; tables: TableInfo[] }
export interface Counted extends Spread { value: string; value_rows: number; keys: number; empty: number; largest_key_skew: number; other_rows: number }

async function call<T>(path: string, body?: unknown): Promise<T> {
  let res: Response;
  try {
    res = await fetch(path, body ? { method: "POST", headers: { "content-type": "application/json" }, body: JSON.stringify(body) } : undefined);
  } catch {
    throw new Error("The server does not answer. Your changes are still here. Try again in a moment.");
  }
  const data = await res.json().catch(() => null);
  if (!res.ok) throw new Error((res.status < 500 && typeof data?.message === "string" && data.message) || "The server could not finish this. Your changes are still here. Try again.");
  return data as T;
}

export const loadSample = () => call<Sample>("/api/sample");
export const runBench = (s: Setup) => call<Bench>("/api/bench", s);
export const countKeys = (text: string, total: number | null) => call<Counted>("/api/counts", { text, total });
