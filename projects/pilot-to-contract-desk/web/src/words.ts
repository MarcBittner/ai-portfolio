import type { Answer, Desk, Facts, PlanRow } from "./types.ts";

export const percent = (x: number) => `${Math.round(x * 100)}%`;
export const money = (x: number) => `${x < 0 ? "-" : ""}$${(Math.abs(x) < 1000 ? Math.round(Math.abs(x)) : Math.round(Math.abs(x) / 100) * 100).toLocaleString("en-US")}`;
export const listed = (x: string[]) => (x.length < 2 ? x.join("") : `${x.slice(0, -1).join(", ")} and ${x[x.length - 1]}`);

/** A chance in words that a reader can repeat in a meeting. */
export function chance(x: number): string {
  if (x > 0.99) return "almost certain";
  if (x < 0.01) return "under 1 in 100";
  return `about ${Math.round(x * 100)} in 100`;
}

export function handled(r: PlanRow): string {
  if (!r.design) return "People do these cases";
  return r.threshold ? `Below ${percent(r.threshold)} confidence a person takes over` : "Never handed to a person";
}

export function facts(d: Desk, a: Answer): Facts | null {
  if (!a.plan?.sign) return null;
  const of = (alone: boolean) => a.plan!.kinds.filter((k) => (k.design !== null) === alone).map((k) => k.name);
  return { client: d.client, right: a.plan.sign.right, alone: a.plan.sign.alone, by_system: of(true), by_people: of(false) };
}

/** The top of the page: the verdict, and why. */
export function verdict(d: Desk, a: Answer): { title: string; bad: string; text: string } {
  const bar = percent(d.bar);
  if (d.stage === "draft") {
    const pilot = percent(a.draft.pilot_right / a.draft.cases);
    const mix = a.draft.mix_right === null ? "" : percent(a.draft.mix_right);
    return {
      title: `The pilot was ${pilot} right. On this client's own cases it is ${mix}.`,
      bad: a.draft.holds ? "" : `Do not sign ${bar}.`,
      text: a.draft.holds ? `The draft proposal lets "${a.draft.design}" handle each case alone, and its ${bar} stands up.`
        : `The draft proposal lets "${a.draft.design}" handle each case alone and promises ${bar}. The pilot had other cases than the client has. It is ${chance(a.draft.miss)} that the contract misses its promise.`,
    };
  }
  if (!a.plan) {
    return {
      title: d.forced.length ? `No design reaches ${bar} with ${listed(d.forced)} fully automated.` : `No design in this pilot reaches ${bar}.`,
      bad: "Do not sign.",
      text: a.highest ? `The most the first half of the pilot supports this way is ${percent(a.highest)}. Take the demand off the table, promise less, or test more of these cases.`
        : "This pilot supports no promise at all this way. Test more cases first.",
    };
  }
  if (!a.plan.sign) return { title: "In this plan people do all the work.", bad: "", text: "There is nothing to promise. Give at least one kind of case to a design." };
  const { right, alone } = a.plan.sign;
  if (a.plan.holds) return { title: `You can sign ${right}% right, with ${alone}% handled without a person.`, bad: "", text: `The client asked for ${bar}. This plan clears it on cases that had no part in choosing it. The chance to miss ${bar} is ${chance(a.plan.miss)}.` };
  return {
    title: `This plan does not hold ${bar}.`, bad: `It backs ${right}%.`,
    text: a.plan.by_hand ? `Measured on the second half of the pilot, your own plan supports ${right}% right with ${alone}% handled without a person.`
      : `It cleared ${bar} on the half of the pilot that chose it, and not on the half that checks it. Signed on the first half alone, the contract would miss its promise with a chance of ${chance(a.plan.miss)}.`,
  };
}
