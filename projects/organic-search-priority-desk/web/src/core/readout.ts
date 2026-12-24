import { forecast } from "./brief";
import { VERDICT_NAME, showDate } from "./cycle";
import type { Dates, Review } from "./cycle";

import type { Diagnosis, Plan, Settings } from "./types";

export interface Facts {
  period: string;
  totals: { all_before: number; all_now: number; nonbranded_before: number; nonbranded_now: number; branded_before: number; branded_now: number };
  causes: Record<"demand" | "ranking" | "ai_answers" | "click_rate", number>;
  push: { channel: string; topic: string; clicks: number } | null;
  answers: { cited: number; tracked: number };
  going: { rank: number; title: string; forecast: string }[];
  held: { title: string; reason: string }[];
  results: { title: string; verdict: string }[];
  measure_from: string;
  measure_to: string;
}

const cut = (s: string, n = 160) => (s.length > n ? s.slice(0, n - 1) + "…" : s);

/** Only these totals and work titles leave the browser. Rows from the export never do. */
export function factsFor(d: Diagnosis, plan: Plan, s: Settings, dates: Dates, last: Review | null): Facts {
  const r = Math.round;
  const t = d.totals;
  return {
    period: cut(`${s.curLabel} against ${s.prevLabel}`),
    totals: { all_before: r(t.before), all_now: r(t.now), nonbranded_before: r(t.openBefore), nonbranded_now: r(t.openNow), branded_before: r(t.brandedBefore), branded_now: r(t.brandedNow) },
    causes: { demand: r(d.causes.demand), ranking: r(d.causes.ranking), ai_answers: r(d.causes.ai), click_rate: r(d.causes.snippet) },
    push: s.pushes[0] && Math.abs(d.pushClicks) >= 1 ? { channel: cut(s.pushes[0].channel, 40), topic: cut(s.pushes.map((p) => p.topic).join(", "), 80), clicks: r(d.pushClicks) } : null,
    answers: d.answers,
    going: plan.lines.filter((l) => l.status === "go").slice(0, 12).map((l) => ({ rank: l.rank!, title: cut(l.title), forecast: forecast(l) })),
    held: plan.lines.filter((l) => l.status === "held").slice(0, 5).map((l) => ({ title: cut(l.title), reason: cut(l.claims.reasons.join(" "), 300) })),
    results: (last?.results ?? []).slice(0, 12).map((x) => ({ title: cut(x.item.title), verdict: VERDICT_NAME[x.verdict] })),
    measure_from: showDate(dates.from),
    measure_to: showDate(dates.to, true),
  };
}
