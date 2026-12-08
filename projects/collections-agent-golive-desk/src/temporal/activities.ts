import { gatewayAsk } from "../agent/llm";
import { CHANGES, contactAllowed, SHIPPED } from "../agent/policy";
import { CaseState, memberSays, money, openCase } from "../agent/turn";
import type { Tenant } from "../core/legacy";
import type { CaseInput } from "./workflows";

const ask = (i: CaseInput) => (i.useModel ? gatewayAsk(i.visitor) : undefined);

export const openActivity = (i: CaseInput) => openCase({ ...SHIPPED[i.tenant as Tenant], ...CHANGES[i.change].patch }, i.memberId, i.hour, ask(i));
export const turnActivity = (i: CaseInput, s: CaseState, text: string) => memberSays(s, text, ask(i));

export async function followUpActivity(_i: CaseInput, s: CaseState): Promise<CaseState> {
  // The contact rules are checked again at send time, not only when the call was placed.
  const why = contactAllowed(s.config, s.hour, 0, false);
  const text = `Reminder from ${s.config.creditUnion}: your first plan payment of ${money(s.plan!.perMonthCents)} is coming up. Reply STOP to opt out.`;
  return {
    ...s,
    outcome: why ? `plan recorded; reminder held: ${why}` : "plan recorded; reminder sent",
    steps: [{ kind: "gate", text: why ? `follow-up held: ${why}` : "follow-up passed the contact gate again" }],
    transcript: why ? s.transcript : [...s.transcript, { who: "agent", text, source: "follow-up text after the Temporal timer" }],
  };
}
