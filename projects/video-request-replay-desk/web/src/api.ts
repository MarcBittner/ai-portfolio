export type Flags = Record<string, boolean>;
export type Scene = { title: string; script: string; avatar: string; voice: string | null; visual: string };
export type Call = { turn: number; tool: string; given: string; got: string; ok: boolean };
export type Check = { key: string; name: string; passed: boolean; detail: string };
export type Brief = { topic: string; seconds: number; language: string; vertical: boolean; must: string[]; never: string[] };
export type Plan = { asked: Brief; scenes: Scene[]; trace: Call[]; checks: Check[]; not_judged: string[] };
export type Compared = { key: string; name: string; live: number; candidate: number; fixed: number; broke: number; p: number; verdict: string };
export type Row = { id: string; messages: string[]; live: boolean; candidate: boolean };
export type Replay = { count: number; overall: Compared; checks: Compared[]; decision: string; why: string; rows: Row[] };

async function call<T>(path: string, body?: unknown): Promise<T> {
  let res: Response;
  try {
    res = await fetch(path, body ? { method: "POST", headers: { "content-type": "application/json" }, body: JSON.stringify(body) } : undefined);
  } catch {
    throw new Error("The server did not answer. Check your connection and press the button again.");
  }
  const data = await res.json().catch(() => null);
  if (!res.ok || !data) throw new Error(data?.error ?? `The server answered ${res.status}.`);
  return data as T;
}

export const api = {
  flags: () => call<Record<string, string>>("/api/flags"),
  plan: (messages: string[], flags: Flags) => call<Plan>("/api/plan", { messages, flags }),
  check: (asked: Brief, scenes: Scene[]) => call<{ checks: Check[] }>("/api/check", { asked, scenes }),
  replay: (candidate: Flags, count: number) => call<Replay>("/api/replay", { candidate, count }),
};
