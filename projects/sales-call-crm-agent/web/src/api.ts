export type Change = {
  id: number; field: string; label: string; value: string; shown: string; title: string; quote: string; line: number | null;
  before: string; verdict: "alone" | "ask" | "refused"; why: string[]; others: { value: string; shown: string }[];
  state: "proposed" | "approved" | "rejected" | "unknown" | "saved" | "conflict" | "undone" | "same"; who: string; note: string;
};
export type ScoreField = {
  field: string; label: string; alone: boolean; why: string; right: number; wrong: number; held: number; held_wrong: number;
  missed: number; worst: number; added?: number;
};
export type Case = { call: string; label: string; value: string; quote: string; right: boolean; held: boolean; why: string; truth: string };
export type Score = { fields: ScoreField[]; calls: number; at: string; name: string; cases: Case[] };
export type State = {
  calls: { id: string; title: string; date: string }[];
  call: { id: string; title: string; date: string; deal_id: string; lines: { side: string; speaker: string; text: string }[] };
  account: string; deals: { id: string; account: string }[];
  reader: { kind: "rules" | "model"; name: string; note: string };
  changes: Change[]; record: { field: string; label: string; value: string; shown: string; by: string }[];
  tasks: { id: number; title: string; due: string; by: string }[];
  rules: { min_right: number; min_cases: number }; model: boolean; sent: string;
  scores: { rules: Score; model: Score | null };
  log: { at: string; call: string; who: string; what: string; detail: string }[];
};

function workspace(): string {
  const fresh = () => Array.from(crypto.getRandomValues(new Uint8Array(12)), (b) => b.toString(16).padStart(2, "0")).join("");
  try {
    let id = localStorage.getItem("workspace");
    if (!id) localStorage.setItem("workspace", (id = fresh()));
    return id;
  } catch {
    return fresh();
  }
}
const ws = workspace();

export async function ask(path: string, body?: unknown): Promise<State> {
  let r: Response;
  try {
    r = await fetch(path, {
      method: body === undefined ? "GET" : "POST",
      headers: { "x-workspace": ws, "content-type": "application/json" },
      body: body === undefined ? undefined : JSON.stringify(body),
    });
  } catch {
    throw new Error("The app cannot be reached. Check your connection and try again.");
  }
  const d = await r.json().catch(() => null);
  if (!r.ok || !d) throw new Error(d?.message ?? "Something went wrong here. Load the page again.");
  return d;
}
