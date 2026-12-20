import { Breaker, Bulkhead, TimeoutError, sleep, withTimeout } from "./resilience.ts";
import { TASKS } from "./types.ts";
import type { MoveInOutcome, PartnerPort, Task, TaskOutcome } from "./types.ts";

export const CALL_TIMEOUT_MS = 120;
export const MAX_ATTEMPTS = 3;
export const BACKOFF_MS = 10;
export const BULKHEAD_LIMIT = 40;
export const BREAKER_THRESHOLD = 15;
export const BREAKER_COOLDOWN_MS = 250;

export interface Deps {
  partners: PartnerPort;
  breakers: Map<Task, Breaker> | null;
  bulkheads: Map<Task, Bulkhead>;
  idempotency: boolean;
}

export function makeResilience(useBreaker: boolean) {
  const bulkheads = new Map<Task, Bulkhead>();
  const breakers = useBreaker ? new Map<Task, Breaker>() : null;
  for (const t of TASKS) {
    bulkheads.set(t, new Bulkhead(BULKHEAD_LIMIT));
    breakers?.set(t, new Breaker(BREAKER_THRESHOLD, BREAKER_COOLDOWN_MS));
  }
  return { bulkheads, breakers };
}

export async function runTask(deps: Deps, moveInId: string, task: Task): Promise<TaskOutcome> {
  const breaker = deps.breakers?.get(task);
  const bulkhead = deps.bulkheads.get(task)!;
  const stableKey = `${moveInId}:${task}`;
  let attempts = 0;
  let reason = "retries exhausted";
  while (attempts < MAX_ATTEMPTS) {
    attempts++;
    const key = deps.idempotency ? stableKey : `${stableKey}#${attempts}`;
    try {
      const skipped = await bulkhead.run(async () => {
        if (breaker && !breaker.allow()) return true;
        await withTimeout(deps.partners.call(task, moveInId, key), CALL_TIMEOUT_MS);
        return false;
      });
      if (skipped) return { task, status: "deferred", attempts: attempts - 1, reason: "circuit open, queued for later" };
      breaker?.onSuccess();
      return { task, status: "done", attempts };
    } catch (e) {
      breaker?.onFailure();
      reason = e instanceof TimeoutError ? "partner timed out" : "partner error";
      if (attempts < MAX_ATTEMPTS) await sleep(BACKOFF_MS * 2 ** (attempts - 1));
    }
  }
  return { task, status: "deferred", attempts, reason: `${reason}, queued for later` };
}

export async function runMoveIn(deps: Deps, moveInId: string): Promise<MoveInOutcome> {
  const start = performance.now();
  const tasks = await Promise.all(TASKS.map((t) => runTask(deps, moveInId, t)));
  return { id: moveInId, ms: performance.now() - start, tasks };
}
