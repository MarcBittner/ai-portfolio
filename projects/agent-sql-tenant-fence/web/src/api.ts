import type { AskResult, RunResult } from "../../src/app/run.ts";
import type { DrillResult } from "../../src/app/drill.ts";
import type { Example } from "../../src/app/examples.ts";
import type { PlantedBug } from "../../src/core/guard.ts";
import type { Catalog, Policy, PolicyIssue } from "../../src/core/policy.ts";

export type { AskResult, Catalog, DrillResult, Example, PlantedBug, Policy, PolicyIssue, RunResult };
export type Start = {
  callers: { id: string; name: string }[];
  policy: Policy;
  catalog: Catalog;
  examples: Example[];
  budget: { rows: number; planCost: number; modelCalls: number };
  model: boolean;
};

async function call<T>(path: string, body?: unknown): Promise<T> {
  const r = await fetch(path, body === undefined ? {} : { method: "POST", headers: { "content-type": "application/json" }, body: JSON.stringify(body) }).catch(() => {
    throw new Error("The server did not answer. Try again in a few seconds.");
  });
  const data = (await r.json().catch(() => ({}))) as T & { error?: string };
  if (!r.ok) throw new Error(data.error ?? `The server answered ${r.status}.`);
  return data;
}

/** Browsers can block storage. The page then works, it only forgets. */
export const store = {
  get(key: string): string | null {
    try {
      return localStorage.getItem(key);
    } catch {
      return null;
    }
  },
  set(key: string, value: string | null): void {
    try {
      if (value === null) localStorage.removeItem(key);
      else localStorage.setItem(key, value);
    } catch {
      /* forgotten on reload */
    }
  },
};

const visitor = () => {
  const kept = store.get("visitor") ?? Math.random().toString(36).slice(2);
  store.set("visitor", kept);
  return kept;
};

export const api = {
  start: () => call<Start>("/api/start"),
  run: (sql: string, caller: string, policy: Policy) => call<RunResult>("/api/run", { sql, caller, policy }),
  ask: (question: string, caller: string, policy: Policy) => call<AskResult>("/api/ask", { question, caller, policy, visitor: visitor() }),
  check: (policy: Policy) => call<{ issues: PolicyIssue[] }>("/api/policy/check", { policy }),
  drill: (caller: string, policy: Policy, bug: PlantedBug, seed: number) => call<DrillResult>("/api/drill", { caller, policy, bug, seed, count: 120 }),
  reset: () => call<{ ok: true }>("/api/reset", {}),
};
