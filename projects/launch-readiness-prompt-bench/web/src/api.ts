export type Step = { name: string; in: string; out: string; detail: string; ms?: number };
export type RunResult = {
  variant: string; label: string | null; valid: boolean; pii_leak: boolean; pii_sent: boolean; prompt_tokens: number; ms: number;
  live: boolean; source: string; steps: Step[]; gold?: string; correct?: boolean; case_id?: string; cached?: boolean;
};
export type Case = { id: string; title: string; note: string; gold: string };
export type Setup = { labels: string[]; variants: Record<string, string>; cases: Case[]; gateway: boolean };
export type Turn = [string, string];
export type ChatResult = {
  reply: string; source: string; live: boolean; ms: number; turns: number;
  window: { kept: Turn[]; dropped: Turn[]; memory: string; tokens: number; budget: number };
};

async function call<T>(path: string, method = "GET", body?: unknown): Promise<T> {
  const r = await fetch(path, { method, headers: { "content-type": "application/json" }, body: body ? JSON.stringify(body) : undefined });
  if (!r.ok) throw new Error(`${path}: HTTP ${r.status}`);
  return r.json() as Promise<T>;
}

export const getSetup = () => call<Setup>("/api/setup");
export const runCase = (variant: string, case_id: string, guards: boolean) => call<RunResult>("/api/run", "POST", { variant, case_id, guards });
export const tryNote = (note: string, variant: string, guards: boolean) => call<RunResult>("/api/try", "POST", { note, variant, guards });
export const chat = (session: string, message: string, budget: number) => call<ChatResult>("/api/chat", "POST", { session, message, budget });
export const resetChat = (session: string) => call<{ ok: boolean }>(`/api/chat/${session}`, "DELETE");
