import yaml from "js-yaml";
import { describe, expect, it } from "vitest";
import { group, headline } from "../describe";
import { SAMPLES } from "../sample/changes";
import { account, cronJob, ESTATE, podTrust, policy } from "../sample/estate";
import { WEEK } from "../sample/history";
import { reviewComment } from "./comment";
import { review } from "./review";
import { suggest } from "./suggest";

const run = (change: string) => review(ESTATE, change, WEEK);
const bind = (kind: string, role: string, group: string) => `apiVersion: rbac.authorization.k8s.io/v1
kind: ${kind}
metadata: { name: extra, namespace: treasury }
roleRef: { kind: ClusterRole, name: ${role} }
subjects: [{ kind: Group, name: ${group} }]`;

describe("ways a change could slip past", () => {
  it("knows the built-in cluster roles", () => {
    expect(run(bind("RoleBinding", "edit", "data-eng")).verdict).toBe("block");
    expect(run(bind("ClusterRoleBinding", "cluster-admin", "data-eng")).verdict).toBe("block");
    expect(run(bind("RoleBinding", "view", "data-eng")).verdict).toBe("approve");
  });

  it("treats system:authenticated as everyone", () => {
    expect(run(bind("RoleBinding", "edit", "system:authenticated")).newRoutes.length).toBeGreaterThan(3);
  });

  it("holds a binding to a group or role it knows nothing about", () => {
    expect(run(bind("RoleBinding", "edit", "contractors")).verdict).toBe("hold");
    expect(run(bind("RoleBinding", "made-up", "data-eng")).verdict).toBe("hold");
  });

  it("holds a grant on a key it has never seen", () => {
    const r = run(policy("other-sign", "report-reader", ["kms:Sign"], "arn:aws:kms:us-east-1:111122223333:key/1234abcd"));
    expect(r.verdict).toBe("hold");
  });

  it("holds trust in another account, or in an AWS service", () => {
    const trust = (principal: string) => `type: aws:iam/role:Role
name: report-reader
inputs: { assumeRolePolicy: { Statement: [{ Effect: Allow, Principal: ${principal}, Action: "sts:AssumeRole" }] } }`;
    expect(run(trust(`{ AWS: "arn:aws:iam::999999999999:root" }`)).verdict).toBe("hold");
    expect(run(trust(`{ Service: "lambda.amazonaws.com" }`)).verdict).toBe("hold");
  });

  it("holds an escalation action it does not follow", () => {
    expect(run(policy("pass", "report-reader", ["iam:PassRole"], "*")).verdict).toBe("hold");
  });

  it("still guards a key whose funds tag the change removes", () => {
    const untag = `type: aws:kms/key:Key
name: mint-usd
inputs: { tags: {}, policy: { Statement: [{ Effect: Allow, Principal: { AWS: "*" }, Action: "kms:Sign", Resource: "*" }] } }`;
    const r = run(untag);
    expect(r.verdict).toBe("block");
    expect(r.newRoutes.length).toBeGreaterThan(0);
  });

  it("does not let a change name a new signer for itself", () => {
    const sneaky = [
      SAMPLES[0].change,
      `kind: RequiredAccess\nchecks: [{ label: x, who: "workload:recon", can: "kms:Sign" }]`,
    ].join("\n---\n");
    expect(run(sneaky).newRoutes.map((n) => n.start)).toContain("sa:treasury/recon");
  });

  it("holds a second workload that runs as the signer", () => {
    const r = run(cronJob("treasury", "mint-signer").replace("name: mint-signer, namespace", "name: helper, namespace"));
    expect(r.verdict).toBe("hold");
    expect(r.unread.join()).toContain("helper");
  });

  it("holds an automated application whose repository rules are unknown", () => {
    const r = run(`apiVersion: argoproj.io/v1alpha1
kind: Application
metadata: { name: extra, namespace: argocd }
spec: { project: treasury, source: { repoURL: "https://github.com/someone/else.git" }, destination: { namespace: treasury }, syncPolicy: { automated: {} } }`);
    expect(r.verdict).toBe("hold");
  });

  it("holds a grant to read secrets", () => {
    const r = run(`apiVersion: rbac.authorization.k8s.io/v1
kind: Role
metadata: { name: job-runner, namespace: data }
rules: [{ apiGroups: [""], resources: [secrets], verbs: [get] }, { apiGroups: [batch], resources: [jobs], verbs: [create] }]`);
    expect(r.verdict).toBe("hold");
  });

  it("answers quickly for a large change", () => {
    const many = Array.from({ length: 60 }, (_, i) => [account("data", `job-${i}`), podTrust(`r-${i}`, `system:serviceaccount:data:job-${i}`), cronJob("data", `job-${i}`)].join("\n---\n")).join("\n---\n");
    const t = performance.now();
    expect(run(many).verdict).toBe("approve");
    expect(performance.now() - t).toBeLessThan(2000);
  });
});

describe("malformed resources", () => {
  it("never crashes when a field anywhere has the wrong type", () => {
    const docs = yaml.loadAll([ESTATE, ...SAMPLES.map((s) => s.change)].filter(Boolean).join("\n---\n")) as object[];
    const junk = [null, 7, "x", [], {}, [null], { a: null }];
    const failures: string[] = [];
    for (const doc of docs) {
      const paths: string[][] = [];
      const walk = (v: unknown, path: string[]) => {
        if (path.length) paths.push(path);
        if (v && typeof v === "object") for (const [k, c] of Object.entries(v)) walk(c, [...path, k]);
      };
      walk(doc, []);
      for (const path of paths) {
        for (const value of junk) {
          const copy = structuredClone(doc) as Record<string, unknown>;
          const holder = path.slice(0, -1).reduce((o, k) => o[k] as Record<string, unknown>, copy);
          holder[path[path.length - 1]] = value;
          try {
            const r = run(yaml.dump(copy));
            headline(r);
            reviewComment("t", r);
            for (const g of group(r.newRoutes)) suggest(g.route, WEEK, new Set(["cloudtrail"]));
          } catch (e) {
            failures.push(`${path.join(".")}=${JSON.stringify(value)}: ${(e as Error).message}`);
          }
        }
      }
    }
    expect([...new Set(failures)].slice(0, 10)).toEqual([]);
  }, 60_000);
});

describe("pulumi formats", () => {
  const binding = { apiVersion: "rbac.authorization.k8s.io/v1", metadata: { name: "b", namespace: "treasury" }, roleRef: { kind: "ClusterRole", name: "edit" }, subjects: [{ kind: "Group", name: "data-eng" }] };
  const state = { type: "kubernetes:rbac.authorization.k8s.io/v1:RoleBinding", inputs: binding };

  it("finds the route in a preview that creates a binding", () => {
    const preview = { steps: [{ op: "create", urn: "urn:pulumi:prod::p::x::b", newState: state }] };
    expect(run(JSON.stringify(preview)).verdict).toBe("block");
  });

  it("reads an estate given as a stack export", () => {
    const exported = JSON.stringify({ deployment: { resources: [{ ...state, urn: "urn:pulumi:prod::p::x::b" }] } });
    expect(review(`${ESTATE}---\n${exported}`, "", WEEK).openRoutes.length).toBeGreaterThan(1);
  });
});
