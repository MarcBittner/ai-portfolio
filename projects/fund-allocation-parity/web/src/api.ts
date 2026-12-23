export type Figure = { amount: number; formula: string; unrounded: number; pennyAdjustment: number };
export type Line = { investorId: string; fee: Figure; investment: Figure; expenses: Figure; total: number };
export type Investor = { id: string; name: string; commitment: number; feeRate: number };
export type Call = {
  id: string; name: string; deal: string; excused: string[];
  run: { lines: Line[]; expected: number; allocated: number; shortfall: number };
};
export type State = {
  fund: string;
  investors: Investor[];
  calls: Call[];
  causes: { id: string; title: string; desktop: string; service: string }[];
  differences: { callId: string; investorId: string; desktop: number; service: number; byCause: Record<string, number> }[];
  decisions: { cause: string; adopt: boolean; reason: string }[];
  gate: { open: boolean; blockers: string[] };
  records: { id: number; callId: string; total: number; postedAt: string; hash: string }[];
};
export type Replay = { matches: boolean; hashIntact: boolean; changed: { investorId: string; posted: number; today: number }[] };

export async function api<T>(path: string, body?: unknown): Promise<T> {
  const response = await fetch(path, body === undefined ? undefined : {
    method: "POST", headers: { "content-type": "application/json" }, body: JSON.stringify(body),
  });
  const data = await response.json().catch(() => null);
  if (!response.ok || data === null) throw new Error(data?.error ?? `The server did not answer (${response.status}). Try again.`);
  return data as T;
}
