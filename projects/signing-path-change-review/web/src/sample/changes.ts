import type { Check } from "../engine/types";
import { account, appProject, branchTrust, cronJob, jobRunner, podTrust, policy, repository, signRule } from "./estate";

export interface Fix { label: string; text: string }
export interface Sample {
  id: string;
  tab: string;
  title: string;
  reason: string;
  needs: Check[];
  change: string;
  fixes: Fix[];
}

const join = (...docs: string[]) => docs.join("\n---\n") + "\n";
const PINNED = podTrust("mint-signer-role", "system:serviceaccount:treasury:mint-signer");
const WIDE = podTrust("mint-signer-role", "system:serviceaccount:treasury:*", "StringLike");
const KEY = "arn:aws:kms:us-east-1:111122223333:key/mint-usd";
const reconRole = (ns: string) => [
  podTrust("recon-pubkey", `system:serviceaccount:${ns}:recon`),
  policy("recon-pubkey-read", "recon-pubkey", ["kms:GetPublicKey"], KEY),
];
const reconJob = (ns: string, role: string) => [account(ns, "recon", role), cronJob(ns, "recon"), jobRunner(ns, "data-eng-recon", "data-eng")];

export const SAMPLES: Sample[] = [
  {
    id: "recon",
    tab: "Recon job",
    title: "Run the nightly reconciliation job next to the signer",
    reason: "The job checks signatures, so it needs the public key. Data engineers must be able to rerun it.",
    needs: [
      { label: "the recon job can read the public key", who: "workload:recon", can: "kms:GetPublicKey" },
      { label: "data engineers can rerun the recon job", who: "group:data-eng", can: "run:recon" },
    ],
    change: join(WIDE, ...reconJob("treasury", "mint-signer-role")),
    fixes: [
      { label: "Pin the trust back to the signer", text: join(PINNED, ...reconJob("treasury", "mint-signer-role")) },
      { label: "Give the job its own read-only role", text: join(...reconRole("treasury"), ...reconJob("treasury", "recon-pubkey")) },
      { label: "Move the job to its own namespace", text: join(...reconRole("recon"), ...reconJob("recon", "recon-pubkey")) },
    ],
  },
  {
    id: "branch",
    tab: "CI branches",
    title: "Let CI build images from any branch",
    reason: "Feature branches need to push images for testing before review.",
    needs: [{ label: "a build from an unreviewed branch can push an image", who: "branch:org/api", can: "ecr:PutImage" }],
    change: join(branchTrust("gh-deploy-api", "repo:org/api:*")),
    fixes: [
      { label: "Allow release branches only", text: join(branchTrust("gh-deploy-api", "repo:org/api:ref:refs/heads/release/*")) },
      {
        label: "Add a push-only role for branches",
        text: join(branchTrust("gh-build-api", "repo:org/api:*"), policy("gh-build-push", "gh-build-api", ["ecr:PutImage"], "*")),
      },
      {
        label: "Push branches to their own image repository",
        text: join(
          branchTrust("gh-build-api", "repo:org/api:*"),
          policy("gh-build-push", "gh-build-api", ["ecr:PutImage"], "arn:aws:ecr:us-east-1:111122223333:repository/branch-builds"),
        ),
      },
    ],
  },
  {
    id: "unblock",
    tab: "Skip review",
    title: "Unblock the data team: no review on data jobs",
    reason: "Fixes wait hours for a reviewer. The team also wants to deploy to new namespaces without a ticket.",
    needs: [{ label: "a data engineer can ship a fix without a reviewer", who: "group:data-eng", can: "merge:org/data-jobs" }],
    change: join(repository("org/data-jobs", "data-eng", 0), appProject("data", "*")),
    fixes: [
      { label: "Require one review again", text: join(repository("org/data-jobs", "data-eng", 1), appProject("data", "*")) },
      { label: "Keep the project in the data namespace", text: join(repository("org/data-jobs", "data-eng", 0), appProject("data", "data")) },
    ],
  },
  {
    id: "quiet",
    tab: "Quiet an alert",
    title: "Stop break-glass drills paging on-call",
    reason: "Each drill signs with the admin role and pages. The change excludes that role.",
    needs: [],
    change: join(signRule("unless: [{ roleName: mint-signer-role }, { roleName: platform-admin }]")),
    fixes: [
      {
        label: "Page unless a drill was approved",
        text: join(signRule("unless: { roleName: mint-signer-role }\nwithout: { source: app, match: { action: drill.approved }, minutes: 30 }")),
      },
    ],
  },
  {
    id: "reports",
    tab: "Ledger exports",
    title: "Let reporting read the ledger exports",
    reason: "The daily report needs the export files.",
    needs: [{ label: "the report job can read the exports", who: "workload:report-runner", can: "s3:GetObject" }],
    change: join(policy("report-exports", "report-reader", ["s3:GetObject"], "arn:aws:s3:::ledger-exports/*")),
    fixes: [],
  },
];
