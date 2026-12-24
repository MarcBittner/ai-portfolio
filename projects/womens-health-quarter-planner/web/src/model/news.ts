import { readLaunch } from "./claim";
import { readBeta } from "./evidence";
import type { Quarter } from "./types";

export type News = { id: string; button: string; said: string; apply: (q: Quarter) => Quarter };

/** Things that can happen after the plan was made, taken from the quarter on screen. */
export function newsFor(q: Quarter): News[] {
  const out: News[] = [];
  const half = Math.round(q.hours.clinical / 2);
  if (half < q.hours.clinical) out.push({
    id: "leave", button: "A clinical reviewer goes on leave",
    said: `A clinical reviewer goes on leave: Clinical has ${half} hours a week, not ${q.hours.clinical}.`,
    apply: (x) => ({ ...x, hours: { ...x.hours, clinical: half } }),
  });
  const edit = (name: string, f: (l: Quarter["launches"][number]) => Quarter["launches"][number]) =>
    (x: Quarter) => ({ ...x, launches: x.launches.map((l) => (l.id === name ? f(l) : l)) });
  const claim = q.launches.find((l) => l.reach > 0 && l.narrowClaim && readLaunch(l).tier === "wellness");
  if (claim) {
    out.push({
      id: "ruling", button: `Regulatory calls ${claim.name} medical`,
      said: `Regulatory rules that the wording of ${claim.name} is medical.`,
      apply: edit(claim.id, (l) => ({ ...l, ruling: "medical" })),
    });
  }
  const flat = q.launches.find((l) => l.beta && l.reach > 0 && readBeta(l).verdict === "flat");
  if (flat) {
    out.push({
      id: "beta", button: `A new beta of ${flat.name} works`,
      said: `A new beta of ${flat.name} shows a lift of about ${2 * flat.worthLift} points.`,
      apply: edit(flat.id, (l) => {
        const b = l.beta!;
        const rate = Math.min(1, b.controlHelped / b.controlMembers + (2 * l.worthLift) / 100);
        return { ...l, beta: { ...b, helped: Math.round(rate * b.members) } };
      }),
    });
  }
  return out;
}
