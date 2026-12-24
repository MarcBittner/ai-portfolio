import { describe, expect, it } from "vitest";
import { SAMPLES } from "../sample/changes";
import { appProject, branchTrust, ESTATE, podTrust, policy, repository } from "../sample/estate";
import { WEEK } from "../sample/history";
import { review } from "./review";

const run = (change: string, estate = ESTATE) => review(estate, change, WEEK);
const starts = (change: string, estate = ESTATE) => run(change, estate).newRoutes.map((r) => r.start).sort();
const DATA = ["user:data-dev-1", "user:data-dev-2"];
const PAY = ["user:pay-dev-1", "user:pay-dev-2"];

const clusterRole = (rule: string, group = "data-eng", kind = "Group") => `apiVersion: rbac.authorization.k8s.io/v1
kind: ClusterRole
metadata: { name: extra }
rules: [${rule}]
---
apiVersion: rbac.authorization.k8s.io/v1
kind: ClusterRoleBinding
metadata: { name: extra }
roleRef: { kind: ClusterRole, name: extra }
subjects: [{ kind: ${kind}, name: "${group}"${kind === "ServiceAccount" ? ", namespace: tools" : ""} }]`;

// Each of these opens the key, or may, and must never be answered with "approve".
describe("changes that must not be approved", () => {
  it.each(["system:unauthenticated", "system:anonymous"])("cluster access for %s reaches everyone", (who) => {
    const kind = who.endsWith("anonymous") ? "User" : "Group";
    expect(starts(clusterRole(`{ resources: [pods], verbs: [create] }`, who, kind))).toEqual(expect.arrayContaining(DATA));
  });

  it("exec granted through */exec, and an ephemeral container, are both a shell in the signer pod", () => {
    expect(starts(clusterRole(`{ resources: ["*/exec"], verbs: [create] }`))).toEqual(DATA);
    expect(starts(clusterRole(`{ resources: ["pods/ephemeralcontainers"], verbs: [patch] }`))).toEqual(DATA);
  });

  it("an unwatched shell is shown ahead of a watched one", () => {
    const r = run(clusterRole(`{ resources: ["pods/exec", "pods/ephemeralcontainers"], verbs: [create, patch] }`));
    expect(r.newRoutes[0].hops[0].events[0].resource).toBe("pods/ephemeralcontainers");
    expect(r.newRoutes[0].seen).toBe(false);
  });

  it.each([
    ["applications", "create"], ["nodes/proxy", "get"], ["mutatingwebhookconfigurations", "create"], ["workflows", "create"],
  ])("write access to %s can lead to a workload and is held", (resource, verb) => {
    expect(run(clusterRole(`{ resources: ["${resource}"], verbs: [${verb}] }`)).verdict).toBe("hold");
  });

  it("a binding to a service account that is not in the estate is held", () => {
    expect(run(clusterRole(`{ resources: [pods], verbs: [create] }`, "deployer", "ServiceAccount")).verdict).toBe("hold");
  });

  it("a GitHub trust for a repository that is not in the estate is held", () => {
    expect(run(branchTrust("gh-deploy-api", "repo:contractor/tools:*")).verdict).toBe("hold");
  });

  it("a GitHub trust for tags is open to a writer, who can push a tag", () => {
    expect(starts(branchTrust("gh-deploy-api", "repo:org/api:ref:refs/tags/*"))).toEqual(PAY);
  });

  it("a wildcard in an Argo CD source repository matches the repository", () => {
    const project = appProject("data", "*");
    expect(project).toContain("https://github.com/org/*");
    expect(starts([repository("org/data-jobs", "data-eng", 0), project].join("\n---\n"))).toEqual(DATA);
  });

  it("policies written inside the role are read", () => {
    const sign = `{ Statement: [{ Effect: Allow, Action: "kms:Sign", Resource: "*" }] }`;
    const trust = podTrust("report-reader", "system:serviceaccount:data:report-runner");
    expect(starts(`${trust}\n  inlinePolicies: [{ name: x, policy: ${sign} }]`)).toContain("sa:data/report-runner");
    expect(run(`${trust}\n  managedPolicyArns: ["arn:aws:iam::aws:policy/AdministratorAccess"]`).verdict).toBe("hold");
  });

  it("a key policy that names another account or an AWS service is held", () => {
    const key = (principal: string) => `type: aws:kms/key:Key
name: mint-usd
inputs:
  tags: { moves-funds: "true" }
  policy:
    Statement:
      - { Effect: Allow, Principal: { AWS: "arn:aws:iam::111122223333:root" }, Action: "kms:*", Resource: "*" }
      - { Effect: Allow, Principal: ${principal}, Action: "kms:Sign", Resource: "*" }`;
    expect(run(key(`{ AWS: "arn:aws:iam::999999999999:root" }`)).verdict).toBe("hold");
    expect(run(key(`{ Service: "lambda.amazonaws.com" }`)).verdict).toBe("hold");
    expect(run(key(`{ AWS: "arn:aws:iam::111122223333:role/not-here" }`)).verdict).toBe("hold");
  });

  it("a role that trusts the whole account is held", () => {
    const trust = `type: aws:iam/role:Role
name: platform-admin
inputs: { assumeRolePolicy: { Statement: [{ Effect: Allow, Principal: { AWS: "arn:aws:iam::111122223333:root" }, Action: "sts:AssumeRole" }] } }`;
    expect(run(trust).verdict).toBe("hold");
  });

  it("an escalation hidden behind a wildcard is held", () => {
    expect(run(policy("p", "report-reader", ["iam:Pass*"], "*")).verdict).toBe("hold");
  });

  it("a repository admin can switch the review rule off", () => {
    const admin = repository("org/platform-gitops", "platform", 1) + "\nadmins: [data-eng]";
    expect(starts(admin)).toEqual(DATA);
  });

  it("a pod with access to its node is held", () => {
    const pod = (extra: string) => `apiVersion: v1
kind: Pod
metadata: { name: agent, namespace: data }
spec: { serviceAccountName: report-runner, ${extra} }`;
    expect(run(pod("containers: [{ name: a }]")).verdict).toBe("approve");
    for (const extra of ["hostPID: true", "containers: [{ name: a, securityContext: { privileged: true } }]", "volumes: [{ name: v, hostPath: { path: / } }]"])
      expect(run(pod(extra)).verdict).toBe("hold");
  });

  it("removing a rule or a log source is held even when no open route uses it", () => {
    expect(run("kind: DetectionRule\nid: exec-in-treasury\ndelete: true").verdict).toBe("hold");
    expect(run("kind: LogCollection\nsources: [cloudtrail, k8s-audit, github-audit, app]").verdict).toBe("hold");
  });

  it("an estate without a funds key is held, because there is nothing to compare with", () => {
    const harmless = SAMPLES.find((s) => s.id === "reports")!.change;
    expect(run(harmless, "").verdict).toBe("hold");
    expect(run(harmless, ESTATE.replace(`moves-funds: "true"`, "team: x")).verdict).toBe("hold");
  });

  it("an estate in which the required access does not work today is held", () => {
    const harmless = SAMPLES.find((s) => s.id === "reports")!.change;
    expect(run(harmless, ESTATE.replaceAll("key/mint-usd", "key/other")).verdict).toBe("hold");
  });
});

describe("an estate that is not the sample", () => {
  const own = (text: string) => text.replaceAll("111122223333", "444455556666").replaceAll("us-east-1", "eu-west-1");
  it("is read with its own account number and region", () => {
    for (const s of SAMPLES) {
      const [a, b] = [review(ESTATE, s.change, WEEK, s.needs), review(own(ESTATE), own(s.change), WEEK, s.needs)];
      expect([s.id, b.verdict, b.newRoutes.map((r) => r.start)]).toEqual([s.id, a.verdict, a.newRoutes.map((r) => r.start)]);
    }
  });

  it("uses the key address in a stack export", () => {
    const arn = "arn:aws:kms:us-east-1:111122223333:key/0f3c-uuid";
    const [first, ...rest] = ESTATE.split("\n---\n");
    expect(first).toContain("name: mint-usd");
    const inputs = { tags: { "moves-funds": "true" }, policy: JSON.stringify({ Statement: [{ Effect: "Allow", Principal: { AWS: "arn:aws:iam::111122223333:root" }, Action: "kms:*", Resource: "*" }] }) };
    const key = { type: "aws:kms/key:Key", urn: "urn:pulumi:prod::p::aws:kms/key:Key::mint-usd", inputs, outputs: { arn } };
    const estate = [JSON.stringify({ deployment: { resources: [key] } }), ...rest].join("\n---\n").replaceAll("arn:aws:kms:us-east-1:111122223333:key/mint-usd", arn);
    const recon = SAMPLES[0];
    expect(review(estate, "", WEEK).openRoutes.map((r) => r.start)).toEqual(["user:platform-lead"]);
    expect(review(estate, recon.change, WEEK).newRoutes).toHaveLength(3);
    expect(review(estate, SAMPLES.find((s) => s.id === "reports")!.change, WEEK).verdict).toBe("approve");
  });
});

describe("pushing an image", () => {
  const branch = SAMPLES.find((s) => s.id === "branch")!;
  const build = (resource: string) => [branchTrust("gh-build-api", "repo:org/api:*"), policy("gh-build-push", "gh-build-api", ["ecr:PutImage"], resource)].join("\n---\n");
  const REPO = "arn:aws:ecr:us-east-1:111122223333:repository/";

  it("to every repository can replace the image the signer runs", () => {
    const r = review(ESTATE, build("*"), WEEK, branch.needs);
    expect(r.newRoutes.map((n) => n.start)).toEqual(PAY);
    expect(r.newRoutes[0].hops.map((h) => h.how)).toEqual(["push", "oidc", "image", "web-identity", "sign"]);
  });
  it("to a repository the signer does not run from is harmless", () => {
    expect(review(ESTATE, build(`${REPO}branch-builds`), WEEK, branch.needs).verdict).toBe("approve");
    expect(starts(build(`${REPO}mint-signer`))).toEqual(PAY);
  });
  it("does not replace an image that is pinned by digest", () => {
    const pinned = ESTATE.replace(/(amazonaws\.com\/mint-signer):[\w.]+/, "$1@sha256:" + "a".repeat(64));
    expect(pinned).not.toBe(ESTATE);
    expect(starts(build("*"), pinned)).toEqual([]);
  });
});

describe("size", () => {
  it("refuses an estate with too many combinations instead of hanging the page", () => {
    const people = Array.from({ length: 300 }, (_, i) => `u${i}`);
    const many = [
      `kind: Team\nname: all\nmembers: [${people}]`,
      ...Array.from({ length: 2500 }, (_, i) => `kind: ServiceAccount\nmetadata: { name: s${i}, namespace: n }`),
      ...Array.from({ length: 400 }, (_, i) => `kind: Pod\nmetadata: { name: p${i}, namespace: n }\nspec: { serviceAccountName: s${i} }`),
      `kind: ClusterRoleBinding\nmetadata: { name: b }\nroleRef: { kind: ClusterRole, name: edit }\nsubjects: [{ kind: Group, name: system:authenticated }]`,
    ].join("\n---\n");
    const t = performance.now();
    try { review(ESTATE + "---\n" + many, SAMPLES[0].change, WEEK); } catch (e) { expect((e as Error).message).toMatch(/too large/i); }
    expect(performance.now() - t).toBeLessThan(5000);
  }, 60_000);
});
