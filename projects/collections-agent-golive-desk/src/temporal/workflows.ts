import { condition, defineQuery, defineSignal, defineUpdate, proxyActivities, setHandler, sleep } from "@temporalio/workflow";
import type { CaseState } from "../agent/turn";
import type * as activities from "./activities";

const { openActivity, turnActivity, followUpActivity } = proxyActivities<typeof activities>({ startToCloseTimeout: "2 minutes", retry: { maximumAttempts: 3 } });

export const saysUpdate = defineUpdate<CaseState, [string]>("memberSays");
export const closeSignal = defineSignal("close");
export const stateQuery = defineQuery<CaseState | null>("state");

export interface CaseInput { tenant: string; change: string; memberId: string; hour: number; useModel: boolean; visitor: string; followUpSeconds: number }

export async function collectionsCase(input: CaseInput): Promise<string> {
  let state: CaseState | null = null;
  let closed = false;
  let busy: Promise<unknown> = Promise.resolve();
  setHandler(stateQuery, () => state);
  setHandler(closeSignal, () => { closed = true; });
  setHandler(saysUpdate, async (text) => {
    await condition(() => state !== null);
    const next = busy.then(async () => { state = await turnActivity(input, state!, text); });
    busy = next.catch(() => undefined);
    await next;
    return state!;
  });

  state = await openActivity(input);
  const phase = () => state!.phase as string;
  if (phase() === "blocked") return state.outcome;
  await condition(() => closed || phase() === "ended" || phase() === "planned", "10 minutes");
  if (phase() === "planned") {
    // A real plan waits days; the demo compresses that to seconds. The timer survives worker restarts either way.
    await sleep(input.followUpSeconds * 1000);
    state = await followUpActivity(input, state!);
  }
  return state!.outcome || "no answer";
}
