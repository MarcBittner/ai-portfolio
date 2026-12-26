export type Files = { builds: string; edits: string; late: string; old_key: string };
export type Side = "edit" | "row" | "column";
export type Thing = { id: string; label: string } | null;
export type Lands = "right" | "wrong" | "lost" | "gone" | "unplaced";
export type Fate = "move" | "undecided" | "caught_up" | "source" | "dropped" | "replaced" | "gone" | "unplaced";
export type Edit = {
  edit_id: string; edited_at: string; edited_by: string; key: string; property: string; value: string; late: boolean;
  made_on: Thing; today: Lands; today_on: Thing; merge: Lands; merge_on: Thing; fate: Fate; why: string;
};
export type Judged = { columns: string[]; ok: boolean; kept: number; score: number; why: string };
export type Property = {
  name: string; in_source: boolean; suggested: Side | ""; why: string; choice: Side | ""; edits: number; same: number; caught_up: number;
  newer: number; row_drops: number; row_drops_wrongly: number;
  examples: { line: Thing; edit: string; was: string; now: string; kind: "newer" | "untouched" }[];
};
export type Plan = {
  verdict: "stop" | "fine" | "decide" | "ready" | "nokey"; old_key: string; columns: string[]; builds: { time: string; rows: number }[];
  search: { best: Judged | null; old: Judged; tried: number }; tried_key: Judged | null; edits: Edit[]; properties: Property[];
  totals: { edits: number; fates: Record<Fate, number>; today: Record<Lands, number>; merge: Record<Lands, number> };
  undecided: string[]; reused: number; changed_at: string; last_edit: string; late: number; files?: Record<string, string>;
};

export async function get<T>(path: string, body?: unknown): Promise<T> {
  let r: Response;
  try {
    r = await fetch(path, body === undefined ? undefined : { method: "POST", headers: { "content-type": "application/json" }, body: JSON.stringify(body), signal: AbortSignal.timeout(60_000) });
  } catch {
    throw new Error("The server did not answer. Check the connection and try again.");
  }
  const answer = await r.json().catch(() => null);
  if (r.ok && answer) return answer as T;
  throw new Error(answer?.error ?? `The server could not do this (${r.status}). Try again in a moment.`);
}
