export type Ending = "right" | "person" | "wrong";
export type Version = { unclear: "again" | "skip" | "look"; restart: "over" | "log"; facts: "once" | "each"; approval: "case" | "letter" };
export type Visit = { date: string; amount: number };
export type Provider = { name: string; channel: "portal" | "fax"; days: number; visits: Visit[] };
export type Case = {
  client: string; accident: string; providers: Provider[];
  corrected_accident: string; corrected_bill: number; extra_provider: Provider;
};
export type Change = { type: string; provider?: unknown };
export type Scenario = { kind?: string | null; moment: string; changes?: Change[]; title?: string };
export type Cell = { kind: string | null; moment: string; in_use: Ending; test: Ending; change: "" | "fixes" | "breaks" };
export type Count = { runs: number; right: number; person: number; wrong: number; calls: number; minutes: number };
export type Bench = {
  moments: { id: string; name: string; how: string }[]; kinds: string[]; cells: Cell[]; notes: (Cell & { title: string })[];
  in_use: Count; test: Count; pairs: { runs: number; wrong: number } | null; release: boolean;
};
export type Line = { day: number; who: string; text: string; seen: boolean; bad: boolean };
export type Run = {
  ending: Ending; problems: string[]; lines: Line[]; days: number; calls: number; person_minutes: number;
  letter: { total: number } | null; right_total: number;
};
export type Read = {
  by: "model" | "rules"; label: string; why: string; refused: { what: string; why: string }[];
  changes: { change: Change; text: string; quote: string; extra: string }[];
};
export type Start = { case: Case; note: string; in_use: Version };

export async function call<T>(path: string, body?: unknown): Promise<T> {
  let r: Response;
  try {
    r = await fetch(`api/${path}`, body === undefined ? { signal: AbortSignal.timeout(30_000) }
      : { signal: AbortSignal.timeout(30_000), method: "POST", headers: { "content-type": "application/json" }, body: JSON.stringify(body) });
  } catch {
    throw new Error("The server did not answer. Check the connection and press again.");
  }
  const data = await r.json().catch(() => null);
  if (!r.ok || data === null) throw new Error(data?.error ?? `The server answered with an error (${r.status}).`);
  return data as T;
}
