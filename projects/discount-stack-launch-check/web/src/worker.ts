import { check, compare, type Option, type Result } from "./check";
import { runAll } from "./runner";
import type { Cart, Code, Settings } from "./types";

export interface Job { code: string; carts: Cart[]; codes: Code[]; settings: Settings }
export type Reply = { result: Result } | { options: Option[] | null };

// The page starts a new worker for each job and ends the old one, so a stuck function never blocks the page.
self.onmessage = async ({ data }: MessageEvent<Job>) => {
  const answers = await runAll(data.code, data.carts, data.settings);
  self.postMessage({ result: check(data.carts, answers, data.codes, data.settings) } satisfies Reply);
  const hopeless = answers.every((a) => !a.ok);
  self.postMessage({ options: hopeless ? null : await compare(data.code, data.carts, data.codes, data.settings) } satisfies Reply);
};
