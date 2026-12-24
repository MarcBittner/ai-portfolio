import { forecast } from "./forecast";
import { date, emergencyInScope } from "./fixes";
import { dayAfter, type Tenant } from "./graph";

export const HORIZON = 21;
export interface Decision { level: "no" | "wait" | "go"; headline: string; reason: string; perDay: number[]; laterDay?: number }

/** The advice for one go-live day. The capacity is how many locked-out people the help desk can call that day. */
export function decide(t: Tenant, policyId: string, day: number, capacity: number): Decision {
  const days = Array.from({ length: HORIZON + 1 }, (_, d) => forecast(t, policyId, d));
  const perDay = days.map((f) => f.locked.length);
  const when = date(dayAfter(t.asOf, day));
  const locked = perDay[day];
  const emergency = emergencyInScope(t, policyId);
  const later = perDay.findIndex((n, d) => d > day && n - locked > 0);
  const laterDay = later > 0 ? later : undefined;
  const after = laterDay === undefined ? "" : ` From ${date(dayAfter(t.asOf, laterDay))} it is ${perDay[laterDay]}, because grace or the check-in limit runs out.`;
  if (emergency.length) {
    return { level: "no", headline: `Do not switch it on ${when}`, reason: `${emergency.map((u) => u.displayName).join(", ")} is not excluded. When device compliance itself breaks, an account you count on for repairs is locked out too.${after}`, perDay, laterDay };
  }
  if (!days[day].covered) {
    return { level: "wait", headline: "No answer: no sign-in falls under this policy", reason: "Either the policy targets nobody in these lists, or the sign-ins are missing. That is not the same as nobody locked out.", perDay, laterDay };
  }
  if (locked > capacity) {
    return { level: "wait", headline: `Not ready for ${when}`, reason: `${locked} people would be locked out and the help desk can take ${capacity}.${after}`, perDay, laterDay };
  }
  const over = perDay.findIndex((n, d) => d > day && n > capacity);
  if (over > 0) {
    return { level: "wait", headline: `Ready for ${when}, but only until ${date(dayAfter(t.asOf, over))}`, reason: `${locked} locked out on the first day is within the ${capacity} the help desk can take. On ${date(dayAfter(t.asOf, over))} it is ${perDay[over]}, because grace or the check-in limit runs out. Repair the rest before then.`, perDay, laterDay };
  }
  return { level: "go", headline: `Ready for ${when}`, reason: `${locked === 0 ? "Nobody is" : `${locked} ${locked === 1 ? "person is" : "people are"}`} locked out${locked ? `, within the ${capacity} the help desk can take. Call them before that day` : ""}.${after}`, perDay, laterDay };
}
