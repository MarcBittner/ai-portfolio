import type { Problem, Result } from "./types";

export class Refused extends Error {
  constructor(public problem: Problem) {
    super(problem.error);
  }
}

export async function sample(name: "baseline" | "slow"): Promise<string> {
  const res = await fetch(`/api/sample/${name}.json`);
  if (!res.ok) throw new Error(`the sample could not be loaded (${res.status})`);
  return res.text();
}

export async function analyze(baseline: Blob, slow: Blob, allowPartial = false): Promise<Result> {
  const form = new FormData();
  form.append("allowPartial", String(allowPartial));
  form.append("baseline", baseline, "baseline.json");
  form.append("slow", slow, "slow.json");
  const res = await fetch("/api/analyze", { method: "POST", body: form });
  const body = await res.json().catch(() => null);
  if (!body) throw new Error(`the server did not answer properly (${res.status})`);
  if (!res.ok) throw new Refused(body as Problem);
  return body as Result;
}
