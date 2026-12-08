import { BENEFIT_BY_CODE, GRACE_DAYS, PLANS } from "./data";
import { Adjudication, Classified, Code, Member, Priced } from "./types";

const pct = (cents: number, p: number) => Math.round((cents * p) / 100);

export function coverageState(m: Member): Adjudication["coverage"] {
  if (m.standing === "active") return "in_force";
  return m.daysPastDue <= GRACE_DAYS ? "grace" : "paused";
}

/** Integer cents only. Plan + discount + member always sums to gross; usage never passes the plan limit. */
export function adjudicate(member: Member, lines: Classified[]): Adjudication {
  const plan = PLANS.find((p) => p.id === member.planId);
  if (!plan) throw new Error(`unknown plan ${member.planId}`);
  const coverage = coverageState(member);
  const remaining = new Map<Code, number>(plan.benefits.map((b) => [b.code, b.limit - (member.used[b.code] ?? 0)]));
  const consumed: Partial<Record<Code, number>> = {};
  const priced: Priced[] = lines.map((l) => {
    const gross = l.qty * l.unitCents;
    const full = (reason: string, treatment: Priced["treatment"] = "full"): Priced =>
      ({ ...l, grossCents: gross, planCents: 0, discountCents: 0, memberCents: gross, treatment, reason });
    if (coverage === "paused") return full("plan paused for non-payment: list price");
    if (l.code === null) return full("not mapped yet: billed at list price until staff confirm");
    if (l.code === "NONE") return full("not a plan benefit: list price");
    const benefit = BENEFIT_BY_CODE.get(l.code);
    const left = remaining.get(l.code) ?? 0;
    if (!benefit || !plan.benefits.some((b) => b.code === l.code)) return full("not in this plan: list price");
    const discount = (cents: number) => pct(cents, plan.discountPct);
    if (left < l.qty) {
      const d = discount(gross);
      return { ...l, grossCents: gross, planCents: 0, discountCents: d, memberCents: gross - d, treatment: "discount", reason: `yearly limit used up: ${plan.discountPct}% plan discount only` };
    }
    remaining.set(l.code, left - l.qty);
    consumed[l.code] = (consumed[l.code] ?? 0) + l.qty;
    const planCents = Math.min(gross, l.qty * benefit.allowanceCents);
    const rest = gross - planCents;
    const d = discount(rest);
    return { ...l, grossCents: gross, planCents, discountCents: d, memberCents: rest - d, treatment: rest > 0 ? "plan+discount" : "plan",
      reason: rest > 0 ? `plan pays up to ${benefit.allowanceCents / 100} per unit; ${plan.discountPct}% off the rest` : "covered in full by the plan" };
  });
  const sum = (k: "grossCents" | "planCents" | "discountCents" | "memberCents") => priced.reduce((a, p) => a + p[k], 0);
  return { lines: priced, grossCents: sum("grossCents"), planCents: sum("planCents"), discountCents: sum("discountCents"), memberCents: sum("memberCents"), coverage, consumed };
}
