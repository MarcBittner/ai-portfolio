import { TRIGGER_BIT, maskOf } from "./fixes.ts";
import type { Fix } from "./fixes.ts";
import type { Advice } from "./planner.ts";
import { activeOldPhones, addDays, blockers, cheapest, daysBetween, isClean, moveDays } from "./rules.ts";
import type { Evidence, Settings, WeddingEvidence } from "./types.ts";

export const shortDate = (date: string): string =>
  new Date(date).toLocaleDateString("en-GB", { weekday: "short", day: "numeric", month: "short", timeZone: "UTC" });
export const names = (fixes: Fix[]): string => fixes.map((f) => f.name).join(" + ");

export type Tone = "moved" | "split" | "today" | "later" | "hold" | "blocked";
export interface Reading { tone: Tone; text: string }

export function explain(w: WeddingEvidence, evidence: Evidence, advice: Advice, settings: Settings): Reading {
  if (w.split.length) return { tone: "split", text: "The two stores disagree since the move. Settle it." };
  if (w.store === "postgres") return { tone: "moved", text: "Reads from Postgres." };

  const liveBy = (day: number): number =>
    evidence.shipped | maskOf(advice.plan.steps.filter((s) => s.liveOn !== null && s.liveOn <= day).map((s) => s.fix));
  const needed = (within: number, on = evidence.asOf): Fix[] | null => cheapest(evidence.shipped, settings, (mask) =>
    (mask & ~within) === 0 && isClean(w, mask)
    && (!!(mask & TRIGGER_BIT) || activeOldPhones(w, on, settings).length === 0));

  const day = advice.plan.moves[w.id];
  if (day === 0) return { tone: "today", text: "Both lists match. Move it today." };
  if (day !== undefined) {
    const live = liveBy(day);
    const fixes = needed(live, addDays(evidence.asOf, day)) ?? [];
    const reasons = [
      ...(fixes.length ? [`after ${names(fixes)}`] : []),
      ...(daysBetween(addDays(evidence.asOf, day), w.date) < 0 ? ["once the wedding is over"] : []),
      ...(!((maskOf(fixes.map((f) => f.id)) | evidence.shipped) & TRIGGER_BIT) && activeOldPhones(w, evidence.asOf, settings).length
        ? [`once the old phone has been silent for more than ${settings.phoneWindow} days`] : []),
    ];
    const text = reasons.join(", ") || "on the next working day";
    return { tone: "later", text: `${text[0]!.toUpperCase()}${text.slice(1)}.` };
  }

  const any = needed(31);
  if (!any) return { tone: "blocked", text: "The queue does not explain the difference. Take a new export." };
  const now = blockers(w, evidence.asOf, evidence.shipped, settings);
  if (now.includes("frozen")) {
    return { tone: "hold", text: `Hold until the wedding is over.${any.length ? ` Then it needs ${names(any)}.` : ""}` };
  }
  const planned = needed(liveBy(moveDays(evidence.asOf).at(-1)!));
  if (!planned) return { tone: "blocked", text: `Needs ${names(any)}. Not in this week's plan.` };
  return { tone: "hold", text: `${planned.length ? names(planned) : "The old phone"} comes too late: the freeze starts on ${shortDate(addDays(w.date, 1 - settings.freezeDays))}.` };
}
