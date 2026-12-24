export type Who = "A" | "B";
export type Mode = "alone" | "together" | "twice" | "resent";
export interface LogLine { who: Who; kind: "step" | "waits" | "resumes" | "answer" | "dies"; text: string; detail: string }
export interface Example {
  log: LogLine[];
  broken: { rule: string; rows: Record<string, unknown>[] }[];
}
export interface ModeResult { orders: number; broken: number; waits: number; errors: number; errorCodes: string[]; complete: boolean; example?: Example }
export interface CheckResult { verdict: "broken" | "errors" | "incomplete" | "holds"; modes: Record<Mode, ModeResult>; steps: number; ms: number }
export interface Version { id: string; name: string; idea: string; code: string; migration?: string }
export interface Case { id: string; name: string; story: string; setup: string; rules: string; a: unknown; b: unknown; versions: Version[] }
export interface Fix { by: "model" | "rules"; name: string; why: string; code: string; migration?: string; check: CheckResult; tried: { name: string; outcome: string }[] }
export interface Job { code: string; setup: string; rules: string; a: unknown; b: unknown; modes?: Mode[] }

async function call<T>(path: string, body?: unknown): Promise<T> {
  let res: Response;
  try {
    res = await fetch(path, body ? { method: "POST", headers: { "content-type": "application/json" }, body: JSON.stringify(body) } : undefined);
  } catch {
    throw new Error("The server does not answer. Your text is still here. Try again in a moment.");
  }
  const data = await res.json().catch(() => null);
  if (res.status === 413) throw new Error("The text is too long. The handler, the tables and the rules may have 20,000 characters each.");
  if (!res.ok) throw new Error((typeof data?.message === "string" && res.status < 500 && data.message) || "The server could not finish this. Your text is still here. Try again.");
  return data as T;
}

export const loadCases = () => call<{ cases: Case[]; model: boolean }>("/api/cases");
export const runCheck = (job: Job) => call<CheckResult>("/api/check", job);
export const runFix = (job: Job) => call<Fix>("/api/fix", job);
