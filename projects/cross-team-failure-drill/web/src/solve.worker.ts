import type { Design } from "./design";
import { advise, type Advice } from "./solve";

export interface Ask { design: Design; frozen: string[]; teams: string[] }
/** The advice comes first. Then, for each team still free to move, what it costs to do without that team: null for no plan. */
export type Told = { advice: Advice } | { team: string; without: number | null | "unknown" };

self.onmessage = (e: MessageEvent<Ask>) => {
  const { design, frozen, teams } = e.data;
  const tell = (t: Told) => self.postMessage(t);
  tell({ advice: advise(design, frozen) });
  for (const team of teams.filter((t) => !frozen.includes(t))) {
    const a = advise(design, [...frozen, team]);
    tell({ team, without: a.plan ? a.plan.effort : a.complete ? null : "unknown" });
  }
};
