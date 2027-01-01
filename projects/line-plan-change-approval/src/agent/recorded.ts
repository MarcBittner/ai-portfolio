import { createHash } from "node:crypto";
import type { Item } from "../domain/data";
import { turns, type Answer, type Run } from "./run";

export type Recordings = Record<string, Answer>;

// An answer belongs to one exact prompt: these instructions, this request and what the tools returned.
export const promptKey = (system: string, user: string) =>
  createHash("sha256").update(JSON.stringify([system, user])).digest("hex").slice(0, 24);

export function replay(recordings: Recordings, plan: Item[], request: string, sentence: boolean): Run | null {
  const loop = turns(plan, request, sentence);
  let step = loop.next();
  while (!step.done) {
    const key = promptKey(step.value.system, step.value.user);
    if (!Object.hasOwn(recordings, key)) return null;
    step = loop.next(recordings[key]);
  }
  return step.value;
}
