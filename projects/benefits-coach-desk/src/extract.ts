import { MODES, SERVICES, type Mode, type Service } from "./data";

export const INTENTS = ["cost", "limit", "find_care", "prior_auth"] as const;
export type Intent = (typeof INTENTS)[number];
export interface Slots { intent: Intent; service: Service; mode: Mode }
export type State = Partial<Slots>;

const pick = <T extends string>(text: string, table: [T, RegExp][]) => table.find(([, r]) => r.test(text))?.[0];

/** Rules extraction. Anything the new message does not say is carried over from the conversation so far. */
export function extract(text: string, prior: State = {}): { slots?: Slots; carried: string[] } {
  const found: State = {
    intent: pick<Intent>(text, [
      ["prior_auth", /prior auth|pre-?auth|approval|referral/i],
      ["limit", /how many|limit|left|remaining|sessions do i/i],
      ["find_care", /find|book|who can|appointment|available|see someone|talk to (someone|a)/i],
      ["cost", /cost|copay|co-pay|how much|price|pay|cover(ed|age)?/i],
    ]),
    service: pick<Service>(text, [
      ["psychiatry", /psychiatr|medication|prescri/i],
      ["coaching", /coach/i],
      ["eap", /\beap\b|employee assistance|free (counsel|session)/i],
      ["therapy", /therap|counsel|someone to talk|talk to someone/i],
    ]),
    mode: pick<Mode>(text, [
      ["virtual", /virtual|video|online|remote|telehealth|from home/i],
      ["in_person", /in[- ]person|office|face to face/i],
    ]),
  };
  if (!found.intent && !found.service && !found.mode) return { carried: [] };
  const carried: string[] = [];
  const take = <K extends keyof Slots>(k: K, fallback?: Slots[K]) => {
    if (found[k]) return found[k] as Slots[K];
    if (prior[k]) carried.push(k);
    return (prior[k] as Slots[K] | undefined) ?? fallback;
  };
  const intent = take("intent", "cost")!;
  const service = take("service");
  const mode = take("mode", "any")!;
  return service ? { slots: { intent, service, mode }, carried } : { carried };
}

export function validState(v: unknown): State {
  const o = (v ?? {}) as Record<string, unknown>;
  const out: State = {};
  if (INTENTS.includes(o.intent as Intent)) out.intent = o.intent as Intent;
  if (SERVICES.includes(o.service as Service)) out.service = o.service as Service;
  if (MODES.includes(o.mode as Mode)) out.mode = o.mode as Mode;
  return out;
}

/** A model may propose slots as JSON; anything outside the enums is rejected, never coerced. */
export function parseSlots(raw: string): Slots | undefined {
  try {
    const o = JSON.parse(raw) as Record<string, unknown>;
    const s = validState(o);
    return s.intent && s.service && s.mode ? (s as Slots) : undefined;
  } catch {
    return undefined;
  }
}
