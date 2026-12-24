export type FileKey = "sql" | "groups" | "lineage" | "columns" | "requests";
export type Files = Record<FileKey, string>;
export type Inputs = { files: Files; as_of: string };

export type State =
  | "open" | "clear_ok" | "builder" | "masked" | "want_clear" | "error" | "none" | "reads" | "norequest" | "blocked";
export type Cell = { state: State; text: string; table: string; column: string; paper: string; why: string[] };
export type OpenRead = { who: string; table: string; column: string; categories: string[]; reason: string };
export type Label = {
  table: string; column: string; categories: string[]; source: "lineage" | "tag" | "candidate"; origin: string; steward: string;
};
export type Product = {
  name: string;
  tables: string[];
  verdict: "hold" | "fix" | "ready";
  text: string;
  open: OpenRead[];
  blocked: { who: string; table: string; column: string; missing: string[]; requests: string[] }[];
  labels: Label[];
  columns: { table: string; column: string; categories: string[]; waiting: boolean }[];
  rows: { who: string; group: boolean; cells: Cell[] }[];
  notes: string[];
};
export type Review = { as_of: string; products: Product[]; outside: OpenRead[]; notes: string[] };

export type Step = { sql: string; why: string; open: number; opened: string[]; cut: string[] };
export type Option = { key: string; title: string; ok: boolean; reason: string; sql: string[] };
export type Plan = {
  id: string;
  product: string;
  targets: { table: string; column: string; categories: string[]; chosen: string | null; options: Option[] }[];
  steps: Step[];
  left: string[];
  open_now: number;
  elsewhere: number;
  next_end: { date: string; request: string } | null;
};

export class Refused extends Error {
  constructor(message: string, readonly file?: string, readonly line?: number, readonly stale = false, readonly offline = false) {
    super(message);
  }
}

const PATIENCE = 45_000;

async function call(path: string, body?: unknown): Promise<Response> {
  let r: Response;
  try {
    r = await fetch(path, body === undefined ? { signal: AbortSignal.timeout(PATIENCE) }
      : { signal: AbortSignal.timeout(PATIENCE), method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify(body) });
  } catch {
    throw new Refused("The server did not answer. Your files are still here. Try again in a few seconds.", undefined, undefined, false, true);
  }
  if (r.ok) return r;
  const e = await r.json().catch(() => null);
  throw new Refused(e?.error ?? `The server answered ${r.status}. Try again.`, e?.file, e?.line, e?.stale === true);
}

export const getSample = async (): Promise<Inputs> => (await call("/api/sample")).json();
export const getReview = async (i: Inputs): Promise<Review> => (await call("/api/review", i)).json();
export const getPlan = async (i: Inputs, product: string): Promise<Plan> => (await call("/api/plan", { ...i, product })).json();
export const runSteps = async (i: Inputs, plan: Plan, steps: number): Promise<{ files: Files; review: Review }> =>
  (await call("/api/apply", { ...i, product: plan.product, plan_id: plan.id, steps })).json();
export const getRecord = async (i: Inputs, product: string): Promise<string> =>
  (await call("/api/record", { ...i, product })).text();
