export type Outcome = "right" | "wrong_patient" | "wrong_visit" | "refused" | "held" | "unchecked";
export type Counts = Record<Outcome, number>;
export type Key = "visit_field" | "clinician_field" | "no_pick" | "window" | "zone";
export type Settings = { visit_field: string; clinician_field: string; no_pick: string; window: number; zone: string };
export type Files = { feed: string; recordings: string; visits: string };
export type Visit = { number: string; account: string; mrn: string; start: string; name: string };
export type Note = {
  id: string; clinician: string; clinician_name: string; started: string; picked: string; signed: boolean; why: string;
  sent: string; ack: string; message: string; landed: Visit | null; belongs: Visit | null; outcome: Outcome;
  fits: number; found: { key: string; mrn: string; number: string; slot: string; gap: number; name: string }[];
  params: Record<string, string | number>;
};
export type Change = {
  setting: Key; title: string; value: string | number; label: string; action?: string; counts: Counts; because: string; fixed: number; broken: number;
  wrong_before: number; wrong_after: number; held_before: number; held_after: number; right_before: number; right_after: number;
};
export type Msg = { id: string; event: string; what: string; text: string; status: "waiting" | "confirmed" | "unknown" | "refused"; ack: string };
export type ByHand = { id: string; sits: string; belongs: string; privacy: boolean };
export type Replay = {
  run: { notes: Note[]; counts: Counts; total: number; accepted: number; visits: number; messages: number; unused: number; problems: string[] };
  verdict: { go: boolean; reasons: string[] };
  first: { counts: Counts; accepted: number; total: number; outcomes: Record<string, Outcome> };
  repair: { messages: Msg[]; by_hand: ByHand[] };
  advice: Change[]; tried: Change[];
  evidence: {
    appointments: number; differ: number; only_slot: string[];
    fields: { field: string; filled: number; different: number; visits: number; accounts: number; most: number; shared: string }[];
  };
};
export type Sent = {
  messages: Msg[]; by_hand: ByHand[]; stopped: boolean; delivered: string[]; confirmed: string[];
  counts: { confirmed: number; unknown: number; waiting: number; refused: number };
  charts: { right: number; wrong: number; double: number; missing: number };
};
export type Sample = {
  files: Files; day_one: Settings; query: string; labels: Record<Key, string>;
  choices: Record<Key, { value: string | number; label: string }[]>;
};

export async function call<T>(path: string, body?: unknown): Promise<T> {
  let r: Response;
  try {
    r = await fetch(path, { signal: AbortSignal.timeout(30000), ...(body === undefined ? {} : {
      method: "POST", headers: { "content-type": "application/json" }, body: JSON.stringify(body),
    }) });
  } catch {
    throw new Error("The server did not answer. Your settings are still here. Try again in a moment.");
  }
  const data = await r.json().catch(() => null);
  if (!r.ok || data === null) throw new Error(typeof data?.detail === "string" ? data.detail : "The server could not answer. Try again in a moment.");
  return data as T;
}
