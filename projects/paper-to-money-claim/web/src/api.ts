export type Fact = {
  field: string;
  label: string;
  type: "money" | "date" | "yesno";
  value: string | null;
  display: string;
  state: "read" | "open" | "confirmed" | "changed" | "derived";
  why: string;
  page: number | null;
  box: [number, number, number, number] | null;
  paper: string | null;
};

export type View = {
  id: string;
  title: string;
  source: string;
  claim: { status: string; headline: string; reason: string };
  queue: string[];
  letter_blocker: string;
  facts: Fact[];
  pages: { n: number; paper: string; how: string }[];
  rules: { id: string; title: string; text: string; source: string; url: string; opened: string }[];
  log: { label: string; old: string; new: string; action: string; by: string; at: string }[];
};

export type Folder = { id: string; title: string };

export type Evaluation = {
  made_on: string;
  cases: number;
  documents: number;
  scanned: number;
  smudged: number;
  tilted: number;
  fields: { field: string; label: string; right: number; wrong: number; person: number }[];
  totals: { right: number; wrong: number; person: number };
  claims: { right: number; wrong: number; person: number };
  tokens_in_per_case: number;
  tokens_out_per_case: number;
  cost_per_case_usd: number;
  model_seconds_per_case: number;
  reading_seconds_per_case: number;
  price: { input: number; output: number; opened: string; url: string };
};

function visitor(): string {
  const key = "claim-visitor";
  let id = localStorage.getItem(key);
  if (!id) {
    id = Array.from(crypto.getRandomValues(new Uint8Array(16)), (b) => b.toString(16).padStart(2, "0")).join("");
    localStorage.setItem(key, id);
  }
  return id;
}

export async function call<T>(path: string, body?: unknown, method = body === undefined ? "GET" : "POST"): Promise<T> {
  let reply: Response;
  try {
    reply = await fetch(path, {
      method,
      headers: { "X-Visitor": visitor(), "Content-Type": "application/json" },
      body: body === undefined ? undefined : JSON.stringify(body),
    });
  } catch {
    throw new Error("The page could not reach its server. Try again.");
  }
  const data = await reply.json().catch(() => null);
  if (!reply.ok) {
    throw new Error(typeof data?.detail === "string" ? data.detail : "That did not work. Try again.");
  }
  return data as T;
}
