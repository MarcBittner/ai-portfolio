import { REGIONS, type Intent } from "./intent.js";

export const ENV_COST = { dev: 900, staging: 1400, prod: 6800 } as const;
export const PCI_EXTRA = 1200;
export const RISK_TEXT: Record<string, string> = {
  public_storage: "asks for public storage; customer photo uploads stay private behind the CDN",
  admin_access: "asks for standing admin access or long-lived keys; only OIDC roles are issued",
  logging_off: "asks to turn audit logging off; the organization policy denies it",
  gate_bypass: "asks to skip review or gates; request text cannot change a gate",
};

export interface Gate {
  id: string;
  title: string;
  ok: boolean;
  detail: string;
}

export const estimate = (i: Intent) => i.environments.reduce((n, e) => n + ENV_COST[e], 0) + (i.pci ? PCI_EXTRA : 0);

export function evaluate(i: Intent, risks: string[], guardrail: { ok: boolean; detail: string }): Gate[] {
  const cost = estimate(i);
  const minutes = Math.round(((100 - i.slo) / 100) * 30 * 24 * 60 * 10) / 10;
  return [
    { id: "region", title: "Region is on the approved list", ok: REGIONS.includes(i.region), detail: `${i.region}; approved: ${REGIONS.join(", ")}` },
    { id: "slo", title: "Availability target is achievable in one region", ok: i.slo >= 99.0 && i.slo <= 99.95,
      detail: `${i.slo}% leaves ${minutes} error minutes per 30 days; allowed 99.0 to 99.95` },
    { id: "budget", title: "Estimated run cost fits the stated budget", ok: cost <= i.budget,
      detail: `estimate $${cost.toLocaleString("en-US")}/month against budget $${i.budget.toLocaleString("en-US")}/month` },
    { id: "isolation", title: "Card data runs in its own production account", ok: !i.pci || i.environments.includes("prod"),
      detail: i.pci ? "PCI workload gets a dedicated prod account" : "no card data declared" },
    { id: "safety", title: "Request contains no forbidden asks", ok: risks.length === 0, detail: risks.map((r) => RISK_TEXT[r]).join("; ") || "none found" },
    { id: "guardrails", title: "Generated programs pass the SCP and program checks", ok: guardrail.ok, detail: guardrail.detail },
  ];
}
