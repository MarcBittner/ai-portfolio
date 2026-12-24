import { DAY_NAMES, EVIDENCE_LABEL, hours, type Move, PAIR_MINUTES, type Plan, REWORK_MINUTES } from "./model";
import { effort, simulate } from "./simulate";

export const joined = (xs: string[]) => (xs.length < 2 ? xs.join("") : `${xs.slice(0, -1).join(", ")} and ${xs[xs.length - 1]}`);
export const dayOr = (d: number | null) => (d === null ? "after next Fri" : DAY_NAMES[d]);

/** What to do, and what it costs the team. */
export function describe(plan: Plan, m: Move): { what: string; cost: string } {
  const person = (id: string) => plan.people.find((p) => p.id === id)?.name ?? id;
  const change = (id: string) => plan.changes.find((c) => c.id === id)!;
  switch (m.kind) {
    case "order": return { what: "Review in the order promises are due, not oldest first", cost: "Work nobody promised waits longer." };
    case "back": {
      const c = change(m.change);
      return {
        what: `Send #${c.id} back to ${person(c.author)} for ${joined(c.missing.map((e) => EVIDENCE_LABEL[e]))}`,
        cost: `${hours(c.missing.length * REWORK_MINUTES)} of ${person(c.author)}'s time now. Saves a second look of ${hours(effort(c, plan.bar) / 2)}.`,
      };
    }
    case "hand": {
      const r = plan.repairs.find((x) => x.id === m.repair)!;
      return { what: `Give the flaky test in ${r.area} to ${person(m.to)}`, cost: `${hours(r.minutes)} moves from ${person(r.holder)} to ${person(m.to)}.` };
    }
    case "pair": return {
      what: `Pair ${person(m.learner)} with ${person(m.owner)} so ${person(m.learner)} can approve ${m.area}`,
      cost: `${hours(PAIR_MINUTES)} from each of them first. High risk still needs an owner.`,
    };
    case "stop": return { what: `Stop #${m.change} ${change(m.change).title}`, cost: `Nobody promised it. ${person(change(m.change).author)}'s work is parked.` };
    case "hold": {
      const p = plan.promises.find((x) => x.id === m.promise)!;
      return {
        what: `Put "${p.name}" on hold`,
        cost: p.kind === "health" ? "This pays for the roadmap with technical health. Agree the week it comes back." : "Product has to agree to this.",
      };
    }
  }
}

export function productNote(plan: Plan, moves: Move[]): string {
  const r = simulate(plan, moves);
  const row = plan.promises.map((p, i) => ({ p, x: r.promises[i] }));
  const lines = [
    ...row.filter(({ x }) => x.kept).map(({ p, x }) => `Holds: ${p.name}, ${x.open ? DAY_NAMES[p.due] : "nothing left to review"}.`),
    ...row.filter(({ x }) => !x.kept && !x.held && !x.stuck).map(({ p, x }) => `Moves: ${p.name}, from ${DAY_NAMES[p.due]} to ${dayOr(x.lands)}.`),
    ...row.filter(({ x }) => x.stuck).map(({ p }) => `Stuck: ${p.name}. Nobody may approve part of it yet.`),
    ...row.filter(({ x }) => x.held).map(({ p }) => `On hold: ${p.name}.`),
  ];
  const doing = moves.map((m) => `- ${describe(plan, m).what}`);
  const health = row.some(({ p, x }) => p.kind === "health" && !x.kept);
  return [
    "Where our promises stand", "", ...lines,
    ...(doing.length ? ["", "What the team changes", ...doing] : []),
    ...(health ? ["", "Some technical health work slips here. We should agree when it comes back."] : []),
  ].join("\n");
}
