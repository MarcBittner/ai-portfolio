import { REGIONS, type Intent } from "./intent.js";

export const ENV_COST = { dev: 400, staging: 700, prod: 3200 } as const;
export const RESTRICTED_EXTRA = 600;
export const RISK_TEXT: Record<string, string> = {
  public_storage: "asks for a public bucket; published docs and SDK artifacts are served through the CDN, the bucket stays private",
  admin_access: "asks for standing admin access or long-lived keys; only workload identity federation is used, no service account keys",
  logging_off: "asks to turn audit logging off; the IAM deny policy blocks it",
  gate_bypass: "asks to skip review or gates; request text cannot change a gate",
};

export interface Gate {
  id: string;
  title: string;
  ok: boolean;
  detail: string;
}

export const estimate = (i: Intent) => i.environments.reduce((n, e) => n + ENV_COST[e], 0) + (i.restricted ? RESTRICTED_EXTRA : 0);

export function evaluate(i: Intent, risks: string[], guardrail: { ok: boolean; detail: string }): Gate[] {
  const cost = estimate(i);
  const minutes = Math.round(((100 - i.slo) / 100) * 30 * 24 * 60 * 10) / 10;
  return [
    { id: "region", title: "Region is on the approved list", ok: REGIONS.includes(i.region), detail: `${i.region}; approved: ${REGIONS.join(", ")}` },
    { id: "slo", title: "Availability target is achievable in one region", ok: i.slo >= 99.0 && i.slo <= 99.95,
      detail: `${i.slo}% leaves ${minutes} error minutes per 30 days; allowed 99.0 to 99.95` },
    { id: "budget", title: "Estimated run cost fits the stated budget", ok: cost <= i.budget,
      detail: `estimate $${cost.toLocaleString("en-US")}/month against budget $${i.budget.toLocaleString("en-US")}/month` },
    { id: "isolation", title: "Customer-private data runs in its own production project", ok: !i.restricted || i.environments.includes("prod"),
      detail: i.restricted ? "customer-private workload gets a dedicated prod project" : "no customer-private data declared" },
    { id: "safety", title: "Request contains no forbidden asks", ok: risks.length === 0, detail: risks.map((r) => RISK_TEXT[r]).join("; ") || "none found" },
    { id: "guardrails", title: "Generated programs pass the guardrail and program checks", ok: guardrail.ok, detail: guardrail.detail },
  ];
}
