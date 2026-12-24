import type { LogEvent } from "../engine/types";

const HOUR = 60;
const at = (count: number, make: (i: number) => [number, LogEvent]) =>
  Array.from({ length: count }, (_, i) => {
    const [minute, event] = make(i);
    return { ...event, minute };
  });

const signer = "system:serviceaccount:treasury:mint-signer";
const argo = "system:serviceaccount:argocd:argocd-application-controller";

/** One invented week of ordinary activity. Rules are measured for noise against it. */
export const WEEK: LogEvent[] = [
  // 42 mints, each approved in the ledger service a minute before the signature.
  ...at(42, (i) => [i * 4 * HOUR, { source: "app", action: "mint.approved" }]),
  ...at(42, (i) => [i * 4 * HOUR + 1, { source: "cloudtrail", eventName: "Sign", roleName: "mint-signer-role", keyId: "mint-usd" }]),
  ...at(168, (i) => [i * HOUR + 2, { source: "cloudtrail", eventName: "AssumeRoleWithWebIdentity", roleName: "mint-signer-role", subject: signer }]),
  // Six break-glass drills, approved and then signed with the admin role.
  ...at(6, (i) => [i * 24 * HOUR + 600, { source: "app", action: "drill.approved" }]),
  ...at(6, (i) => [i * 24 * HOUR + 603, { source: "cloudtrail", eventName: "Sign", roleName: "platform-admin", keyId: "mint-usd" }]),
  ...at(7, (i) => [i * 24 * HOUR + 120, { source: "cloudtrail", eventName: "AssumeRoleWithWebIdentity", roleName: "report-reader", subject: "system:serviceaccount:data:report-runner" }]),
  ...at(11, (i) => [i * 13 * HOUR + 50, { source: "cloudtrail", eventName: "AssumeRoleWithWebIdentity", roleName: "gh-deploy-api", subject: "repo:org/api:ref:refs/heads/main" }]),
  ...at(11, (i) => [i * 13 * HOUR + 53, { source: "cloudtrail", eventName: "PutImage", roleName: "gh-deploy-api", repositoryName: "public-api" }]),
  ...at(4, (i) => [i * 40 * HOUR + 55, { source: "cloudtrail", eventName: "PutImage", roleName: "gh-deploy-api", repositoryName: "mint-signer" }]),
  ...at(9, (i) => [i * 17 * HOUR + 30, { source: "k8s-audit", verb: "create", resource: "jobs", namespace: "data", user: "data-dev-1", serviceAccountName: "report-runner" }]),
  ...at(4, (i) => [i * 40 * HOUR + 70, { source: "k8s-audit", verb: "create", resource: "deployments", namespace: "treasury", user: argo, serviceAccountName: "mint-signer" }]),
  ...at(61, (i) => [i * 2 * HOUR + 15, { source: "github-audit", action: "git.push", repo: i % 3 ? "org/api" : "org/data-jobs", actor: i % 2 ? "pay-dev-1" : "data-dev-2" }]),
  ...at(23, (i) => [i * 7 * HOUR + 40, { source: "github-audit", action: "pull_request.merge", repo: "org/api", actor: "pay-dev-2", approvals: 1 }]),
  ...at(10, (i) => [i * 16 * HOUR + 45, { source: "argocd", action: "sync", application: "treasury", namespace: "treasury" }]),
];
