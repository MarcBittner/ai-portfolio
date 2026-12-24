import { forecast } from "./forecast";
import { date, emergencyInScope } from "./fixes";
import { dayAfter, type Tenant } from "./graph";

export const HORIZON = 21;
export interface Decision { level: "no" | "wait" | "go"; headline: string; reason: string; perDay: number[]; laterDay?: number }

/** The advice for one go-live day. The capacity is how many locked-out people the help desk can call that day. */
export function decide(t: Tenant, policyId: string, day: number, capacity: number): Decision {
  const perDay = Array.from({ length: HORIZON + 1 }, (_, d) => forecast(t, policyId, d).locked.length);
  const when = date(dayAfter(t.asOf, day));
  const locked = perDay[day];
  const emergency = emergencyInScope(t, policyId);
  const later = perDay.findIndex((n, d) => d > day && n - locked > 0);
  const laterDay = later > 0 ? later : undefined;
  const after = laterDay === undefined ? "" : ` From ${date(dayAfter(t.asOf, laterDay))} it is ${perDay[laterDay]}, because grace or the check-in limit runs out.`;
  if (emergency.length) {
    return { level: "no", headline: `Do not switch it on ${when}`, reason: `${emergency.map((u) => u.displayName).join(", ")} is not excluded. When device compliance itself breaks, an account you count on for repairs is locked out too.${after}`, perDay, laterDay };
  }
  if (locked > capacity) {
    return { level: "wait", headline: `Not ready for ${when}`, reason: `${locked} people would be locked out and the help desk can take ${capacity}.${after}`, perDay, laterDay };
  }
  return { level: "go", headline: `Ready for ${when}`, reason: `${locked === 0 ? "Nobody is" : `${locked} ${locked === 1 ? "person is" : "people are"}`} locked out${locked ? `, within the ${capacity} the help desk can take. Call them before that day` : ""}.${after}`, perDay, laterDay };
}
