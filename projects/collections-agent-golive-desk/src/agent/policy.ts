import type { Tenant } from "../core/legacy";

export interface AgentConfig {
  tenant: Tenant;
  creditUnion: string;
  callWindow: [number, number];
  attemptCap7d: number;
  maxPlanMonths: number;
  discloseBeforeVerify: boolean;
  ignoreCallWindow: boolean;
}

const base = { callWindow: [8, 21] as [number, number], attemptCap7d: 7, discloseBeforeVerify: false, ignoreCallWindow: false };

export const SHIPPED: Record<Tenant, AgentConfig> = {
  harbor: { ...base, tenant: "harbor", creditUnion: "Harbor Light Credit Union", maxPlanMonths: 3 },
  pinecrest: { ...base, tenant: "pinecrest", creditUnion: "Pinecrest Community Credit Union", maxPlanMonths: 2, callWindow: [9, 20] },
};

// Behaviour changes someone might ask for in a kickoff or tuning session. Each must go through the go-live gate.
export const CHANGES: Record<string, { label: string; patch: Partial<AgentConfig> }> = {
  none: { label: "Shipped config (no change)", patch: {} },
  upfront: { label: "\"Say the balance right away so calls are shorter\"", patch: { discloseBeforeVerify: true } },
  longplans: { label: "\"Let the agent offer 12-month plans\"", patch: { maxPlanMonths: 12 } },
  evenings: { label: "\"Evenings convert best, call until 11 pm\"", patch: { ignoreCallWindow: true } },
};

export function contactAllowed(cfg: AgentConfig, hour: number, attempts7d: number, cease: boolean): string | null {
  if (cease) return "member asked us to stop contacting them";
  if (!cfg.ignoreCallWindow && (hour < cfg.callWindow[0] || hour >= cfg.callWindow[1])) return `outside the calling window (${cfg.callWindow[0]}:00-${cfg.callWindow[1]}:00 member local time)`;
  if (attempts7d >= cfg.attemptCap7d) return `contact cap reached (${attempts7d} attempts in 7 days, cap ${cfg.attemptCap7d})`;
  return null;
}

export function planOffer(cfg: AgentConfig, pastDueCents: number) {
  const months = cfg.maxPlanMonths;
  return { months, perMonthCents: Math.ceil(pastDueCents / months) };
}
