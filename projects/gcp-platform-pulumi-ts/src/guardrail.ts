export interface Rule {
  id: string;
  deny?: string[];
  denyAllExcept?: string[];
  outsideLocations?: string[];
}
export interface Guardrail {
  rules: Rule[];
  constraints: Record<string, boolean | string[]>;
}

export const locationValue = (region: string) => `in:${region}-locations`;

export function guardrailPolicy(region: string): Guardrail {
  return {
    rules: [
      { id: "ProtectAuditLogs", deny: ["logging.googleapis.com/sinks.delete", "logging.googleapis.com/sinks.update", "logging.googleapis.com/logs.delete", "orgpolicy.googleapis.com/policies.update"] },
      { id: "NoStandingKeys", deny: ["iam.googleapis.com/serviceAccountKeys.create", "iam.googleapis.com/serviceAccountKeys.upload"] },
      { id: "ApprovedLocationOnly",
        denyAllExcept: ["iam.googleapis.com/*", "cloudresourcemanager.googleapis.com/*", "orgpolicy.googleapis.com/*", "billing.googleapis.com/*", "cloudbilling.googleapis.com/*"],
        outsideLocations: [region] },
    ],
    constraints: {
      "constraints/storage.publicAccessPrevention": true,
      "constraints/iam.disableServiceAccountKeyCreation": true,
      "constraints/run.allowedIngress": ["internal-and-cloud-load-balancing"],
      "constraints/gcp.resourceLocations": [locationValue(region)],
    },
  };
}

const matches = (patterns: string[], permission: string) =>
  patterns.some((p) => new RegExp(`^${p.replace(/[.+?^${}()|[\]\\]/g, "\\$&").replace(/\*/g, ".*")}$`, "i").test(permission));

export interface Verdict {
  allowed: boolean;
  by?: string;
}

export function simulate(policy: Guardrail, permission: string, location: string): Verdict {
  for (const r of policy.rules) {
    const hit = r.deny ? matches(r.deny, permission) : r.denyAllExcept ? !matches(r.denyAllExcept, permission) : false;
    const applies = r.outsideLocations ? !r.outsideLocations.includes(location) : true;
    if (hit && applies) return { allowed: false, by: r.id };
  }
  return { allowed: true };
}

export interface Probe {
  action: string;
  region: string;
  expect: "deny" | "allow";
}

export const probes = (region: string): Probe[] => {
  const other = region === "europe-west1" ? "asia-south1" : "europe-west1";
  return [
    { action: "logging.googleapis.com/sinks.delete", region, expect: "deny" },
    { action: "logging.googleapis.com/logs.delete", region, expect: "deny" },
    { action: "orgpolicy.googleapis.com/policies.update", region, expect: "deny" },
    { action: "iam.googleapis.com/serviceAccountKeys.create", region, expect: "deny" },
    { action: "compute.googleapis.com/instances.create", region: other, expect: "deny" },
    { action: "compute.googleapis.com/instances.create", region, expect: "allow" },
    { action: "run.googleapis.com/services.create", region, expect: "allow" },
    { action: "pubsub.googleapis.com/topics.create", region, expect: "allow" },
    { action: "iam.googleapis.com/serviceAccounts.create", region: other, expect: "allow" },
  ];
};

export function checkProbes(policy: Guardrail, region: string) {
  return probes(region).map((p) => {
    const v = simulate(policy, p.action, p.region);
    return { ...p, got: v.allowed ? "allow" : "deny", by: v.by, ok: (v.allowed ? "allow" : "deny") === p.expect };
  });
}
