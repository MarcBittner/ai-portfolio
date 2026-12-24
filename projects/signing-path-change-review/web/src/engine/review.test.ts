import { describe, expect, it } from "vitest";
import { review } from "./review";
import type { LogEvent } from "./types";

// Every expected route below was traced by hand from these few resources.
const KEY = `
type: aws:kms/key:Key
name: mint
inputs:
  tags: { moves-funds: "true" }
  policy:
    Statement:
      - { Effect: Allow, Principal: { AWS: "arn:aws:iam::111122223333:root" }, Action: "kms:*", Resource: "*" }
`;
const signerRole = (condition: string) => `
type: aws:iam/role:Role
name: signer
inputs:
  assumeRolePolicy:
    Statement:
      - Effect: Allow
        Principal: { Federated: "arn:aws:iam::111122223333:oidc-provider/oidc.eks.example/id/A" }
        Action: sts:AssumeRoleWithWebIdentity
        Condition: ${condition}
---
type: aws:iam/rolePolicy:RolePolicy
name: signer-sign
inputs:
  role: signer
  policy:
    Statement:
      - { Effect: Allow, Action: "kms:Sign", Resource: "arn:aws:kms:us-east-1:111122223333:key/mint" }
`;
const PINNED = `{ StringEquals: { "oidc.eks.example/id/A:sub": "system:serviceaccount:treasury:signer" } }`;
const WORKLOADS = `
apiVersion: v1
kind: ServiceAccount
metadata: { name: signer, namespace: treasury }
---
apiVersion: apps/v1
kind: Deployment
metadata: { name: signer, namespace: treasury }
spec: { template: { spec: { serviceAccountName: signer } } }
---
apiVersion: v1
kind: ServiceAccount
metadata: { name: batch, namespace: treasury }
---
apiVersion: batch/v1
kind: CronJob
metadata: { name: batch, namespace: treasury }
spec: { jobTemplate: { spec: { template: { spec: { serviceAccountName: batch } } } } }
---
kind: Team
name: data
members: [dev-a]
---
kind: RequiredAccess
checks:
  - { label: signer signs, who: "workload:signer", can: "kms:Sign" }
---
kind: LogCollection
sources: [cloudtrail, k8s-audit, github-audit, argocd, app]
`;
const ESTATE = [KEY, signerRole(PINNED), WORKLOADS].join("\n---\n");
const BIND = (verbs: string) => `
apiVersion: rbac.authorization.k8s.io/v1
kind: Role
metadata: { name: jobs, namespace: treasury }
rules: [{ apiGroups: [batch], resources: [jobs], verbs: ${verbs} }]
---
apiVersion: rbac.authorization.k8s.io/v1
kind: RoleBinding
metadata: { name: data-jobs, namespace: treasury }
roleRef: { kind: Role, name: jobs }
subjects: [{ kind: Group, name: data }]
`;
const run = (change: string, estate = ESTATE) => review(estate, change, []);
const starts = (change: string, estate = ESTATE) => run(change, estate).newRoutes.map((r) => r.start).sort();

describe("the signing path", () => {
  it("is closed when nothing but the signer can reach the key", () => {
    const r = run("");
    expect(r.openRoutes).toEqual([]);
    expect(r.verdict).toBe("approve");
  });

  it("opens when a team may create jobs beside the signer, because a job can name any service account", () => {
    const r = run(BIND("[create]"));
    expect(r.verdict).toBe("block");
    expect(r.newRoutes).toHaveLength(1);
    expect(r.newRoutes[0].hops.map((h) => h.to)).toEqual(["sa:treasury/signer", "role:signer", "sign:mint"]);
    expect(r.newRoutes[0].start).toBe("user:dev-a");
  });

  it("stays closed when the team may only read jobs", () => {
    expect(run(BIND("[get, list]")).verdict).toBe("approve");
  });

  it("opens for a neighbouring workload when the trust is widened to the namespace", () => {
    const wide = `{ StringLike: { "oidc.eks.example/id/A:sub": "system:serviceaccount:treasury:*" } }`;
    expect(starts(signerRole(wide))).toEqual(["sa:treasury/batch"]);
  });

  it("opens for every workload when the trust forgets the subject", () => {
    const none = `{ StringEquals: { "oidc.eks.example/id/A:aud": "sts.amazonaws.com" } }`;
    expect(starts(signerRole(none))).toEqual(["sa:treasury/batch"]);
  });

  it("honours an explicit deny on the key, but a deny cannot stop whoever becomes the signer", () => {
    const guard = (allowed: string) => KEY + `      - Effect: Deny
        Principal: "*"
        Action: "kms:Sign"
        Resource: "*"
        Condition: { ArnNotEquals: { "aws:PrincipalArn": "arn:aws:iam::111122223333:role/${allowed}" } }
`;
    const estate = (allowed: string) => [guard(allowed), signerRole(PINNED), WORKLOADS].join("\n---\n");
    expect(run(BIND("[create]"), estate("other")).newRoutes).toEqual([]);
    expect(run(BIND("[create]"), estate("signer")).newRoutes).toHaveLength(1);
  });

  it("reports a change that stops the signer from signing", () => {
    const r = run(`type: aws:iam/rolePolicy:RolePolicy\nname: signer-sign\ndelete: true`);
    expect(r.broken.map((b) => b.label)).toEqual(["signer signs"]);
    expect(r.verdict).toBe("block");
  });

  it("follows a merge without review through automated sync into any namespace the project allows", () => {
    const repo = (approvals: number) => `
kind: Repository
name: org/jobs
writers: [data]
protection: { required_approving_review_count: ${approvals}, enforce_admins: true }
`;
    const argo = (ns: string) => `
apiVersion: argoproj.io/v1alpha1
kind: AppProject
metadata: { name: data, namespace: argocd }
spec: { destinations: [{ namespace: "${ns}", server: "*" }] }
---
apiVersion: argoproj.io/v1alpha1
kind: Application
metadata: { name: jobs, namespace: argocd }
spec: { project: data, source: { repoURL: "https://github.com/org/jobs.git" }, destination: { namespace: data }, syncPolicy: { automated: {} } }
`;
    const estate = [ESTATE, repo(1), argo("data")].join("\n---\n");
    expect(starts(argo("*"), estate)).toEqual([]);
    expect(starts(repo(0), estate)).toEqual([]);
    expect(starts([repo(0), argo("*")].join("\n---\n"), estate)).toEqual(["user:dev-a"]);
  });

  it("follows a CI token from any branch to a role that can rewrite the signer's trust", () => {
    const ci = (sub: string) => `
type: aws:iam/role:Role
name: ci
inputs:
  assumeRolePolicy:
    Statement:
      - Effect: Allow
        Principal: { Federated: "arn:aws:iam::111122223333:oidc-provider/token.actions.githubusercontent.com" }
        Action: sts:AssumeRoleWithWebIdentity
        Condition: { StringLike: { "token.actions.githubusercontent.com:sub": "${sub}" } }
---
type: aws:iam/rolePolicy:RolePolicy
name: ci-iam
inputs:
  role: ci
  policy: '{"Statement":[{"Effect":"Allow","Action":"iam:UpdateAssumeRolePolicy","Resource":"arn:aws:iam::111122223333:role/*"}]}'
`;
    const repo = `
kind: Repository
name: org/api
writers: [data]
protection: { required_approving_review_count: 1, enforce_admins: true }
`;
    const estate = [ESTATE, repo, ci("repo:org/api:ref:refs/heads/main")].join("\n---\n");
    expect(run("", estate).openRoutes).toEqual([]);
    expect(starts(ci("repo:org/api:*"), estate)).toEqual(["user:dev-a"]);
    expect(starts(ci("repo:org/api:ref:refs/heads/release/*"), estate)).toEqual(["user:dev-a"]);
  });
});

describe("what it cannot read", () => {
  it("holds instead of approving an unknown resource type", () => {
    const r = run("type: aws:lambda/function:Function\nname: f\ninputs: {}");
    expect(r.verdict).toBe("hold");
    expect(r.unread[0]).toContain("aws:lambda/function:Function");
  });

  it("holds on NotAction", () => {
    const r = run(`type: aws:iam/rolePolicy:RolePolicy
name: odd
inputs: { role: signer, policy: { Statement: [{ Effect: Allow, NotAction: "s3:*", Resource: "*" }] } }`);
    expect(r.verdict).toBe("hold");
  });

  it("refuses text that is not YAML or JSON", () => {
    expect(() => run("kind: [unclosed")).toThrow(/could not read/i);
    expect(() => run("just a sentence")).toThrow(/could not read/i);
  });

  it("refuses an alias bomb and a self-referencing document", () => {
    let bomb = "a0: &a0 [x, x, x, x, x, x, x, x, x, x]\n";
    for (let i = 1; i < 9; i++) bomb += `a${i}: &a${i} [${Array(10).fill(`*a${i - 1}`).join(",")}]\n`;
    expect(() => run(bomb)).toThrow(/too large/i);
    expect(() => run("a: &a\n  b: *a")).toThrow(/too large/i);
  });

  it("survives wrong types in known fields", () => {
    const r = run("apiVersion: rbac.authorization.k8s.io/v1\nkind: RoleBinding\nmetadata: { name: x, namespace: treasury }\nsubjects: 7\nroleRef: nope");
    expect(r.verdict).toBe("hold");
  });

  it("reads a pulumi preview", () => {
    const preview = JSON.stringify({
      steps: [{ op: "delete", urn: "urn:pulumi:prod::p::aws:iam/rolePolicy:RolePolicy::signer-sign", oldState: { type: "aws:iam/rolePolicy:RolePolicy", inputs: {} } }],
    });
    expect(run(preview).broken).toHaveLength(1);
  });
});

describe("whether anyone would notice", () => {
  const rule = (unless: string) => `
kind: DetectionRule
id: sign-not-signer
title: Mint key used by another principal
source: cloudtrail
match: { eventName: Sign }
${unless}
`;
  const admin = `
type: aws:iam/role:Role
name: admin
inputs:
  assumeRolePolicy: { Statement: [{ Effect: Allow, Principal: { AWS: "arn:aws:iam::111122223333:user/dev-a" }, Action: "sts:AssumeRole" }] }
---
type: aws:iam/rolePolicy:RolePolicy
name: admin-kms
inputs: { role: admin, policy: { Statement: [{ Effect: Allow, Action: "kms:*", Resource: "*" }] } }
`;
  const estate = [ESTATE, admin, rule("unless: { roleName: signer }")].join("\n---\n");

  it("sees the admin signing", () => {
    const route = run("", estate).openRoutes[0];
    expect(route.hops.at(-1)!.coverage.status).toBe("fires");
  });

  it("blocks a tuning change that blinds an open route", () => {
    const r = run(rule("unless: [{ roleName: signer }, { roleName: admin }]"), estate);
    expect(r.verdict).toBe("block");
    expect(r.blinded.map((b) => b.ruleId)).toEqual(["sign-not-signer"]);
  });

  it("does not report a second way for someone who can already sign alone, unless it is silent", () => {
    const again = (action: string) => `type: aws:iam/role:Role
name: second
inputs:
  assumeRolePolicy: { Statement: [{ Effect: Allow, Principal: { AWS: "arn:aws:iam::111122223333:user/dev-a" }, Action: "sts:AssumeRole" }] }
  inlinePolicies: [{ name: x, policy: { Statement: [{ Effect: Allow, Action: "${action}", Resource: "*" }] } }]`;
    expect(run(again("kms:Sign"), estate).newRoutes).toEqual([]);
    const quiet = run([again("kms:Sign"), rule("unless: [{ roleName: signer }, { roleName: second }]")].join("\n---\n"), estate);
    expect(quiet.newRoutes.map((r) => [r.start, r.seen])).toEqual([["user:dev-a", false]]);
  });

  it("blocks dropping the log source a rule reads", () => {
    const r = run("kind: LogCollection\nsources: [k8s-audit]", estate);
    expect(r.blinded).toHaveLength(1);
  });

  it("says the signer rule does not see an attacker who became the signer", () => {
    const r = run(BIND("[create]"), [ESTATE, rule("unless: { roleName: signer }")].join("\n---\n"));
    expect(r.newRoutes[0].hops.at(-1)!.coverage.status).toBe("excluded");
    expect(r.newRoutes[0].seen).toBe(false);
  });

  it("pairs each signature with one approval", () => {
    const paired = `
kind: DetectionRule
id: unapproved
title: Signature without an approval
source: cloudtrail
match: { eventName: Sign }
without: { source: app, match: { action: mint.approved }, minutes: 5 }
`;
    const log: LogEvent[] = [
      { minute: 1, source: "app", action: "mint.approved" },
      { minute: 2, source: "cloudtrail", eventName: "Sign" },
      { minute: 3, source: "cloudtrail", eventName: "Sign" },
    ];
    const r = review([ESTATE, paired].join("\n---\n"), "", log);
    expect(r.ruleNoise["unapproved"]).toBe(1);
  });
});
