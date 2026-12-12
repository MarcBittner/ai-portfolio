export interface Statement {
  Sid: string;
  Effect: "Deny";
  Action?: string[];
  NotAction?: string[];
  Resource: "*";
  Condition?: { StringNotEquals: { "aws:RequestedRegion": string[] } };
}
export interface Scp {
  Version: "2012-10-17";
  Statement: Statement[];
}

export function guardrailPolicy(region: string): Scp {
  return {
    Version: "2012-10-17",
    Statement: [
      { Sid: "ProtectAuditTrail", Effect: "Deny", Resource: "*",
        Action: ["organizations:LeaveOrganization", "cloudtrail:StopLogging", "cloudtrail:DeleteTrail", "s3:PutAccountPublicAccessBlock"] },
      { Sid: "NoStandingKeys", Effect: "Deny", Resource: "*", Action: ["iam:CreateAccessKey", "iam:CreateUser"] },
      { Sid: "ApprovedRegionOnly", Effect: "Deny", Resource: "*",
        NotAction: ["iam:*", "sts:*", "organizations:*", "support:*", "budgets:*"],
        Condition: { StringNotEquals: { "aws:RequestedRegion": [region] } } },
    ],
  };
}

const matches = (patterns: string[], action: string) =>
  patterns.some((p) => new RegExp(`^${p.replace(/[.+?^${}()|[\]\\]/g, "\\$&").replace(/\*/g, ".*")}$`, "i").test(action));

export interface Verdict {
  allowed: boolean;
  by?: string;
}

export function simulate(policy: Scp, action: string, region: string): Verdict {
  for (const s of policy.Statement) {
    const hit = s.Action ? matches(s.Action, action) : s.NotAction ? !matches(s.NotAction, action) : false;
    const applies = s.Condition ? !s.Condition.StringNotEquals["aws:RequestedRegion"].includes(region) : true;
    if (hit && applies) return { allowed: false, by: s.Sid };
  }
  return { allowed: true };
}

export interface Probe {
  action: string;
  region: string;
  expect: "deny" | "allow";
}

export const probes = (region: string): Probe[] => {
  const other = region === "eu-west-1" ? "ap-south-1" : "eu-west-1";
  return [
  { action: "cloudtrail:StopLogging", region, expect: "deny" },
  { action: "cloudtrail:DeleteTrail", region, expect: "deny" },
  { action: "s3:PutAccountPublicAccessBlock", region, expect: "deny" },
  { action: "organizations:LeaveOrganization", region, expect: "deny" },
  { action: "iam:CreateAccessKey", region, expect: "deny" },
  { action: "ec2:RunInstances", region: other, expect: "deny" },
  { action: "ec2:RunInstances", region, expect: "allow" },
  { action: "eks:CreateCluster", region, expect: "allow" },
  { action: "iam:CreateRole", region: other, expect: "allow" },
  ];
};

export function checkProbes(policy: Scp, region: string) {
  return probes(region).map((p) => {
    const v = simulate(policy, p.action, p.region);
    return { ...p, got: v.allowed ? "allow" : "deny", by: v.by, ok: (v.allowed ? "allow" : "deny") === p.expect };
  });
}
