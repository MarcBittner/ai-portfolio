import { AGE_CURVE } from "./curve";
import { harborLimit } from "./rulebook";
import type { Person, Plan } from "./types";

const MAX_PLANS = 40;

/** People who are not on the census but could be hired tomorrow: each sits on a boundary of one rule. */
export function edgePeople(plans: Plan[]): Person[] {
  return plans.slice(0, MAX_PLANS).flatMap((plan) => {
    const make = (label: string, over: Partial<Person>): Person => {
      const age = over.age ?? 40;
      const silverPremium = over.silverPremium ?? Math.round(400_00 * AGE_CURVE[age]);
      return {
        id: `${label} (${plan.id})`, planId: plan.id, payType: "salary", pay: 4000_00, age, dependents: 0, silverPremium,
        market: "off", premium: plan.selfAllowance * 4 + 2000_00, notice: null, ...over,
      };
    };
    const cheap = Math.round(plan.selfAllowance * 0.8);
    const onLimit = (label: string, over: Partial<Person>) => {
      const limit = harborLimit("rate of pay", make(label, over), plan);
      return [
        make(`${label}, share exactly on the limit`, { ...over, silverPremium: plan.selfAllowance + limit }),
        make(`${label}, share one cent over the limit`, { ...over, silverPremium: plan.selfAllowance + limit + 1 }),
      ];
    };
    return [
      make("Plan cheaper than the allowance, off-Exchange", { premium: cheap }),
      make("Plan cheaper than the allowance, on-Exchange", { premium: cheap, market: "on" }),
      ...onLimit("Hourly at $18.00", { payType: "hourly", pay: 18_00 }),
      ...onLimit("Salaried at $4,000.00", {}),
      make("Aged 19", { age: 19 }),
      make("Aged 66", { age: 66 }),
      make("Five dependents, on-Exchange", { dependents: 5, market: "on" }),
    ];
  });
}
