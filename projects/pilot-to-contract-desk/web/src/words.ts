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

/** The pilot's rate is no higher than the rate at the client's mix, so the mix is not the trouble. */
export const carries = (a: Answer) => a.draft.mix_right !== null && percent(a.draft.mix_right) >= percent(a.draft.pilot_right / a.draft.cases);

/** The top of the page: the verdict, and why. */
export function verdict(d: Desk, a: Answer): { title: string; bad: string; text: string } {
  const bar = percent(d.bar);
  if (d.stage === "draft") {
    const pilot = percent(a.draft.pilot_right / a.draft.cases);
    const untested = a.kinds.filter((k) => k.monthly > 0 && !k.draft_cases).map((k) => k.name);
    const title = a.draft.mix_right === null ? `The pilot was ${pilot} right, but not on a kind of case this client sends.`
      : `The pilot was ${pilot} right. On ${untested.length ? "the kinds it was tested on, at this client's volumes," : "this client's own cases"} it is ${percent(a.draft.mix_right)}.`;
    const cause = untested.length ? `It was not tested on ${listed(untested)}.`
      : carries(a) ? `The pilot alone does not prove ${bar}.` : "The pilot had fewer of the hard cases than the client has.";
    return {
      title,
      bad: a.draft.holds ? "" : `Do not sign ${bar}.`,
      text: a.draft.holds ? `The draft proposal lets "${a.draft.design}" handle each case alone, and its ${bar} stands up.`
        : `The draft proposal lets "${a.draft.design}" handle each case alone and promises ${bar}. ${cause} It is ${chance(a.draft.miss)} that the contract misses its promise.`,
    };
  }
  if (!a.plan && a.unpaid) {
    return {
      title: `No plan that reaches ${bar} saves this client money.`, bad: "Do not sign.",
      text: "On the half of the pilot that chooses, run costs and mistakes cost more than the work saved. Check the cost of a person's hour, the minutes by hand and the cost of a mistake.",
    };
  }
  if (!a.plan) {
    return {
      title: d.forced.length ? `No design reaches ${bar} with ${listed(d.forced)} fully automated.` : `No design in this pilot reaches ${bar}.`,
      bad: "Do not sign.",
      text: a.highest ? `The half of the pilot that chooses supports at most ${percent(a.highest)} this way. Take the demand off the table, promise less, or test more of these cases.`
        : "This pilot supports no promise at all this way. Test more cases first.",
    };
  }
  if (!a.plan.sign) return { title: "In this plan people do all the work.", bad: "", text: "There is nothing to promise. Give at least one kind of case to a design." };
  const { right, alone } = a.plan.sign;
  if (a.plan.holds) return { title: `You can sign ${right}% right, with ${alone}% handled without a person.`, bad: "", text: `The client asked for ${bar}. This plan clears it on cases that had no part in choosing it. The chance to miss ${bar} is ${chance(a.plan.miss)}.` };
  return {
    title: `This plan does not hold ${bar}.`, bad: `It backs ${right}%.`,
    text: a.plan.by_hand ? `Measured on the half of the pilot that checks, your own plan supports ${right}% right with ${alone}% handled without a person.`
      : `It cleared ${bar} on the half of the pilot that chose it, and not on the half that checks it. Signed at ${bar}, the contract would miss its promise with a chance of ${chance(a.plan.miss)}.`,
  };
}
