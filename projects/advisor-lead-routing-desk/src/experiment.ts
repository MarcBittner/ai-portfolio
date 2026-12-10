import { advisors, CARE_TYPES, METROS } from "./domain";
import { route, type Strategy } from "./route";

function rng(seed: number) {
  return () => (seed = (seed * 48271) % 2147483647) / 2147483647;
}

/** Replays the same synthetic week of leads through one arm of the routing flag. */
export function replayWeek(strategy: Strategy, count = 50, seed = 11) {
  const next = rng(seed);
  const pick = <T>(list: readonly T[]) => list[Math.floor(next() * list.length)];
  const team = advisors().map((a) => ({ ...a, open: 0 }));
  let assigned = 0;
  let specialist = 0;
  for (let i = 0; i < count; i++) {
    const inquiry = { text: "", metro: pick(METROS), language: next() < 0.12 ? ("Spanish" as const) : ("English" as const) };
    const d = route(inquiry, { careType: pick(CARE_TYPES), urgency: "this month", summary: "" }, team, strategy);
    if (d.advisor) {
      d.advisor.open += 1;
      assigned++;
      if (d.advisor.specialties.length <= 2) specialist++;
    }
    // Advisors close work as the week goes on.
    if (i % 10 === 9) for (const a of team) a.open = Math.max(0, a.open - 1);
  }
  const loads = team.map((a) => a.open / a.capacity);
  return {
    strategy,
    leads: count,
    assignedPct: Math.round((assigned / count) * 100),
    specialistPct: assigned ? Math.round((specialist / assigned) * 100) : 0,
    busiestAdvisorPct: Math.round(Math.max(...loads) * 100),
  };
}

export const experiment = () => [replayWeek("least-loaded"), replayWeek("best-fit")];
