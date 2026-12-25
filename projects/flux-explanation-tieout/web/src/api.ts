export type Line = {
  id: string; date: string; account: string; counterparty: string; source: string; ref: string; memo: string; cents: number;
};
export type Quote = { line: string; words: string } | null;
export type Draft = { drivers: { kind: string; lines: string[]; amount: string; text: string; quote: Quote }[] };
export type Check = { id: string; name: string; ok: boolean; problems: string[] };
export type Checked = { kind: string; lines: string[]; amount: number | null; text: string; quote: Quote; change: number; party: string | null };
export type Status = "quiet" | "todo" | "refused" | "error" | "question" | "ready" | "signed" | "reopened";
export type Entry = { why: string; lines: Line[]; debit: string; credit: string; cents: number };
export type Account = {
  account: string; prior: number; current: number; change: number; why_needed: "change" | "netting" | null; status: Status;
  result: { change: number; explained: number; unexplained: number; drivers: Checked[]; checks: Check[]; ok: boolean } | null;
  questions: { party: string; question: string; answer: string }[]; entry: Entry | null; seal: string | null;
};
export type Board = { prior: string; current: string; accounts: Account[]; lines: Line[]; line_count: number };
export type Attempt = { by: string; attempt: number; ok: boolean; problems: string[] };
export type Written = { draft: Draft; by: string; model: boolean; trail: Attempt[] };
export type Broken = { name: string; caught: boolean; by: string[] };
export type Sample = { drafts: Record<string, Draft>; open: string; late_bill: Line; kinds: Record<string, string>; model: boolean };

export async function call<T>(path: string, body?: unknown): Promise<T> {
  let res: Response;
  try {
    // The model gets 45 seconds; past 90 nothing useful comes back.
    const signal = AbortSignal.timeout(90_000);
    res = await fetch(`/api/${path}`, body === undefined ? { signal } : {
      signal, method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify(body),
    });
  } catch {
    throw new Error("The server did not answer. Check your connection and press the button again.");
  }
  const data = await res.json().catch(() => null);
  if (!res.ok) throw new Error(data?.detail ?? `The server answered with error ${res.status}. Press the button again.`);
  return data as T;
}
