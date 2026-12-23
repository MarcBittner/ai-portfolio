export type Cite = { ref: string; title: string; text: string; flagged: boolean };
export type Answer = {
  question: string; intent: string; artist: string | null; artist_id: number | null; period: string; text: string;
  outcome: string; source: string; checked: string; can_request: boolean; ms: number;
  figures: { label: string; value: string }[]; citations: Cite[]; steps: { step: string; detail: string; ms: number }[];
};
export type Desk = {
  period: string;
  roster: { id: number; name: string; term_ends: string; hold: string | null; gross: number; payable: number; unrecouped: number }[];
  approvals: { id: number; name: string; period: string; amount: number; status: string }[];
  audit: { at: string; actor: string; event: string }[];
  stats: { asked: number; refused: number; rejected: number; median_ms: number };
};
export type Check = { change: string; passed: number; total: number; cases: { question: string; passed: boolean; why: string }[] };

export async function call<T>(path: string, body?: unknown): Promise<T> {
  const r = await fetch(path, body === undefined ? undefined : {
    method: "POST", headers: { "content-type": "application/json" }, body: JSON.stringify(body),
  });
  const data = await r.json().catch(() => null);
  if (!r.ok || data === null) {
    throw new Error(typeof data?.detail === "string" ? data.detail : `The server did not answer (${r.status}).`);
  }
  return data as T;
}
