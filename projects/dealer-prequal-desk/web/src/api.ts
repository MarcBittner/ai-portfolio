export type Status = "prequalified" | "declined" | "documents" | "funded";
export type Offer = {
  program_id: number; program: string; captive: boolean; approved: boolean; apr: number; term: number;
  amount_cents: number; payment_cents: number; reasons: string[]; counter_down_cents: number | null;
};
export type Summary = {
  id: number; dealer: string; buyer: string; brand: string; unit_type: string; status: Status;
  price_cents: number; decision_ms: number;
};
export type Deal = Summary & {
  down_cents: number; score: number; offers: Offer[]; chosen: Offer | null; events: string[];
  stipulations: { id: number; name: string; received: boolean }[]; fundings: number;
  created?: boolean; funded_now?: boolean;
};
export type Board = { applications: Summary[]; counts: Partial<Record<Status, number>>; funded_cents: number };

export async function get<T>(url: string): Promise<T> {
  return read<T>(await fetch(url));
}

export async function post<T>(url: string, body: unknown = {}, key?: string): Promise<T> {
  const headers: Record<string, string> = { "Content-Type": "application/json" };
  if (key) headers["Idempotency-Key"] = key;
  return read<T>(await fetch(url, { method: "POST", headers, body: JSON.stringify(body) }));
}

async function read<T>(response: Response): Promise<T> {
  const data = await response.json().catch(() => ({}));
  if (!response.ok) throw new Error(data.error ?? `The server answered ${response.status}.`);
  return data as T;
}
