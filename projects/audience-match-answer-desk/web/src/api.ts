export type Source = { source: string; source_id: string; first_name: string | null; last_name: string | null;
  email: string | null; phone: string | null; email_opt_in: boolean | null; hits: number; rules: string[] };
export type Customer = { id: string; name: string; email: string | null; tier: string | null; email_ok: boolean;
  sources: string[]; hits: number; records: Source[] };
export type Review = { pair: string; why: string; a: Source; b: Source; decision: boolean | null };
export type Customers = { totals: Record<string, number>; customers: Customer[]; review: Review[] };
export type LoadReport = {
  checks: { name: string; status: string; rows: number }[];
  reconciliation: { load_at: string; received: number; loaded: number; rejected: number; replayed: number }[];
  rejected: { hit_id: string; visitor_id: string | null; hit_at: string; page: string; reason: string }[] };
export type Answer = { found: boolean; answer: string | null; note: string;
  passages: { title: string; heading: string; text: string; score: number }[] };
export type Score = { chunkings: Record<string, string>; methods: Record<string, string>;
  rows: { chunking: string; method: string; first: number; top3: number; mrr: number; words: number; questions: number }[] };

export async function call<T>(path: string, body?: unknown): Promise<T> {
  const r = await fetch(path, body === undefined ? undefined :
    { method: "POST", headers: { "content-type": "application/json" }, body: JSON.stringify(body) });
  if (!r.ok) throw new Error(`The server answered ${r.status}`);
  return (await r.json()) as T;
}
