import type { Problem, Result } from "./types";

export class Refused extends Error {
  constructor(public problem: Problem) {
    super(problem.error);
  }
}

const MAX_LOG = 16 << 20; // the server's limit; checked here because a refused upload can look like a lost connection

async function ask(url: string, init?: RequestInit): Promise<Response> {
  try {
    return await fetch(url, { ...init, signal: AbortSignal.timeout(90_000) });
  } catch {
    throw offline();
  }
}

const offline = () => new Refused({ error: "The server did not answer. Your input is still here.", code: "offline" });

export async function sample(name: "baseline" | "slow"): Promise<string> {
  const res = await ask(`/api/sample/${name}.json`);
  const text = await res.text().catch(() => "");
  if (!res.ok || !text) throw offline();
  return text;
}

export async function analyze(baseline: Blob, slow: Blob, allowPartial = false): Promise<Result> {
  if (baseline.size > MAX_LOG || slow.size > MAX_LOG) {
    throw new Refused({ error: "Each log may be at most 16 MB in this demo.", code: "too-big" });
  }
  const form = new FormData();
  form.append("allowPartial", String(allowPartial));
  form.append("baseline", baseline, "baseline.json");
  form.append("slow", slow, "slow.json");
  const res = await ask("/api/analyze", { method: "POST", body: form });
  const body = await res.json().catch(() => null);
  if (!body) throw offline();
  if (!res.ok) throw new Refused(body as Problem);
  return body as Result;
}
