const ISSUER = "oidc.eks.us-east-1.amazonaws.com/id/SAMPLE";
const OIDC = `arn:aws:iam::111122223333:oidc-provider/${ISSUER}`;
const GITHUB = "arn:aws:iam::111122223333:oidc-provider/token.actions.githubusercontent.com";
const KEY = "arn:aws:kms:us-east-1:111122223333:key/mint-usd";

export const podTrust = (role: string, subject: string, operator = "StringEquals") => `type: aws:iam/role:Role
name: ${role}
inputs:
  assumeRolePolicy:
    Statement:
      - Effect: Allow
        Principal: { Federated: "${OIDC}" }
        Action: sts:AssumeRoleWithWebIdentity
        Condition: { ${operator}: { "${ISSUER}:sub": "${subject}" } }`;

export const branchTrust = (role: string, subject: string) => `type: aws:iam/role:Role
name: ${role}
inputs:
  assumeRolePolicy:
    Statement:
      - Effect: Allow
        Principal: { Federated: "${GITHUB}" }
        Action: sts:AssumeRoleWithWebIdentity
        Condition: { StringLike: { "token.actions.githubusercontent.com:sub": "${subject}" } }`;

export const policy = (name: string, role: string, actions: string[], resource: string) => `type: aws:iam/rolePolicy:RolePolicy
name: ${name}
inputs:
  role: ${role}
  policy:
    Statement:
      - { Effect: Allow, Action: ${JSON.stringify(actions)}, Resource: "${resource}" }`;

export const account = (ns: string, name: string, role?: string) => `apiVersion: v1
kind: ServiceAccount
metadata:
  name: ${name}
  namespace: ${ns}${role ? `\n  annotations: { eks.amazonaws.com/role-arn: "arn:aws:iam::111122223333:role/${role}" }` : ""}`;

const deployment = (ns: string, name: string) => `apiVersion: apps/v1
kind: Deployment
metadata: { name: ${name}, namespace: ${ns} }
spec:
  template:
    spec:
      serviceAccountName: ${name}
      containers:
        - { name: ${name}, image: "111122223333.dkr.ecr.us-east-1.amazonaws.com/${name}:1.8" }`;

export const cronJob = (ns: string, name: string) => `apiVersion: batch/v1
kind: CronJob
metadata: { name: ${name}, namespace: ${ns} }
spec:
  schedule: "0 2 * * *"
  jobTemplate: { spec: { template: { spec: { serviceAccountName: ${name} } } } }`;

export const jobRunner = (ns: string, binding: string, group: string) => `apiVersion: rbac.authorization.k8s.io/v1
kind: Role
metadata: { name: job-runner, namespace: ${ns} }
rules:
  - { apiGroups: [batch], resources: [jobs], verbs: [create, get, list] }
---
apiVersion: rbac.authorization.k8s.io/v1
kind: RoleBinding
metadata: { name: ${binding}, namespace: ${ns} }
roleRef: { apiGroup: rbac.authorization.k8s.io, kind: Role, name: job-runner }
subjects:
  - { apiGroup: rbac.authorization.k8s.io, kind: Group, name: ${group} }`;

export const repository = (name: string, writers: string, approvals: number) => `kind: Repository
name: ${name}
writers: [${writers}]
protection: { required_approving_review_count: ${approvals}, enforce_admins: true }`;

export const appProject = (name: string, namespace: string) => `apiVersion: argoproj.io/v1alpha1
kind: AppProject
metadata: { name: ${name}, namespace: argocd }
spec:
  sourceRepos: ["https://github.com/org/*"]
  destinations:
    - { server: "https://kubernetes.default.svc", namespace: "${namespace}" }`;

const application = (name: string, project: string, repo: string, ns: string) => `apiVersion: argoproj.io/v1alpha1
kind: Application
metadata: { name: ${name}, namespace: argocd }
spec:
  project: ${project}
  source: { repoURL: "https://github.com/${repo}.git", path: deploy }
  destination: { server: "https://kubernetes.default.svc", namespace: ${ns} }
  syncPolicy: { automated: { selfHeal: true } }`;

export const signRule = (unless: string) => `kind: DetectionRule
id: kms-sign-not-signer
title: Mint key used by a role other than the signer
source: cloudtrail
match: { eventName: Sign, keyId: mint-usd }
${unless}`;

export const ESTATE = [
  `type: aws:kms/key:Key
name: mint-usd
inputs:
  description: Signs mint transactions
  tags: { moves-funds: "true" }
  policy:
    Statement:
      - { Effect: Allow, Principal: { AWS: "arn:aws:iam::111122223333:root" }, Action: "kms:*", Resource: "*" }`,
  podTrust("mint-signer-role", "system:serviceaccount:treasury:mint-signer"),
  policy("mint-signer-sign", "mint-signer-role", ["kms:Sign", "kms:GetPublicKey"], KEY),
  `type: aws:iam/role:Role
name: platform-admin
inputs:
  assumeRolePolicy:
    Statement:
      - Effect: Allow
        Principal: { AWS: "arn:aws:iam::111122223333:user/platform-lead" }
        Action: sts:AssumeRole`,
  policy("platform-admin-all", "platform-admin", ["kms:*", "iam:*"], "*"),
  branchTrust("gh-deploy-api", "repo:org/api:ref:refs/heads/main"),
  policy("gh-deploy-push", "gh-deploy-api", ["ecr:PutImage"], "*"),
  policy("gh-deploy-trust", "gh-deploy-api", ["iam:UpdateAssumeRolePolicy"], "arn:aws:iam::111122223333:role/*"),
  podTrust("report-reader", "system:serviceaccount:data:report-runner"),
  account("treasury", "mint-signer", "mint-signer-role"),
  deployment("treasury", "mint-signer"),
  account("data", "report-runner", "report-reader"),
  cronJob("data", "report-runner"),
  jobRunner("data", "data-eng-jobs", "data-eng"),
  account("web", "public-api"),
  deployment("web", "public-api"),
  `kind: Team\nname: data-eng\nmembers: [data-dev-1, data-dev-2]`,
  `kind: Team\nname: payments-eng\nmembers: [pay-dev-1, pay-dev-2]`,
  `kind: Team\nname: platform\nmembers: [platform-lead]`,
  repository("org/platform-gitops", "payments-eng, platform", 1),
  repository("org/data-jobs", "data-eng", 1),
  repository("org/api", "payments-eng", 1),
  appProject("treasury", "treasury"),
  application("treasury", "treasury", "org/platform-gitops", "treasury"),
  appProject("data", "data"),
  application("data-jobs", "data", "org/data-jobs", "data"),
  signRule("unless: { roleName: mint-signer-role }"),
  `kind: DetectionRule
id: exec-in-treasury
title: Shell opened in a treasury pod
source: k8s-audit
match: { resource: pods/exec, namespace: treasury }`,
  `kind: DetectionRule
id: trust-or-key-policy-changed
title: A role or key policy was rewritten
source: cloudtrail
match: { eventName: [UpdateAssumeRolePolicy, PutRolePolicy, AttachRolePolicy, PutKeyPolicy, CreateGrant] }`,
  `kind: LogCollection\nsources: [cloudtrail, k8s-audit, github-audit, argocd, app]`,
  `kind: RequiredAccess
checks:
  - { label: the signer service can sign, who: "workload:mint-signer", can: "kms:Sign" }
  - { label: data engineers can run their own jobs, who: "group:data-eng", can: "run:report-runner" }`,
].join("\n---\n") + "\n";
