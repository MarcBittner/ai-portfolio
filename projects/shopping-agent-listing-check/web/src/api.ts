export type Limits = {
  height: number; weight: number | null; colour: string | null; most: number; by: string | null;
  waterproof: boolean; no_down: boolean; returns: boolean; today: string; rate: number; duty: number;
};
export type Quote = { line: number; text: string };
export type Condition = { key: string; label: string; result: "pass" | "fail" | "open"; says: string; quotes: Quote[] };
export type Check = {
  decision: "buy" | "ask" | "reject"; conditions: Condition[];
  total: { yuan: number; usd: number; complete: boolean; parts: { name: string; yuan: number }[] } | null;
  questions: { key: string; label: string; zh: string; en: string }[]; talks_to_agents: Quote[];
};
export type Claim = { condition: string; label: string; quote: string; verdict: "backed" | "contradicted" | "not proven" | "not there" | "not asked" };
export type Step = { offer: string; source: "model" | "rules"; detail: string; claims: Claim[]; check: Check };
export type Run = { steps: Step[]; rest: { offer: string; check: Check }[]; end: "buy" | "ask" | "none"; offer: string | null; ask: string[] };
export type Offer = { id: string; name: string; english: string; text: string; answer: string };
export type Sample = { today: string; request: string; listings: Offer[]; model: boolean };
export type Checkout = { decision: "pay" | "stop"; changes: string[]; check: Check };
export type Understood = { height: number | null; weight: number | null; colour: string | null; most: number | null; by: string | null; waterproof: boolean; no_down: boolean; returns: boolean };

export async function call<T>(path: string, body?: unknown): Promise<T> {
  let r: Response;
  try {
    r = await fetch(`/api/${path}`, { signal: AbortSignal.timeout(75_000), ...(body !== undefined
      && { method: "POST", headers: { "content-type": "application/json" }, body: JSON.stringify(body) }) });
  } catch { throw new Error("The server does not answer. Try again in a few seconds."); }
  if (!r.ok) throw new Error((await r.json().catch(() => null))?.detail ?? `The server answered with error ${r.status}. Try again.`);
  try { return await r.json() as T; } catch { throw new Error("The server sent an answer this page cannot read. Try again."); }
}
