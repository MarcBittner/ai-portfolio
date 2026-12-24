import { apply, forecast, rank } from "./engine";
import type { Team } from "./types";

export type Ask = { n: number; base: Team; ids: string[]; good: number };
export type Answer = ReturnType<typeof compute> & { n: number };

export function compute({ base, ids, good }: Omit<Ask, "n">) {
  const done = apply(base, ids);
  const was = forecast(base, good);
  return { ...done, base, was, now: ids.length ? forecast(done.team, good) : was, options: rank(done.team, good) };
}

if (typeof document === "undefined" && typeof self !== "undefined") {
  self.onmessage = (e: MessageEvent<Ask>) => self.postMessage({ ...compute(e.data), n: e.data.n });
}
