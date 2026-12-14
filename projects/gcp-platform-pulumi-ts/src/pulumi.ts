import { Program, lit, raw } from "./emit.js";
import type { Env, Intent } from "./intent.js";
import { POLICIES } from "./burn.js";
import { guardrailPolicy } from "./guardrail.js";

export const EXISTING = ["docs-renderer", "sdk-generator"];
const ident = (slug: string) => slug.replace(/-/g, "_");
const short = (s: string, n: number) => s.slice(0, n).replace(/-+$/, "");

export function organization(services: string[], i: Intent): string {
  const policy = guardrailPolicy(i.region);
  const p = new Program(['import * as gcp from "@pulumi/gcp";', 'import * as pulumi from "@pulumi/pulumi";']);
  p.comment("Folders, projects and the guardrails (organization policy constraints and an IAM deny policy). Run once per new service from the organization project.");
  p.stmt("const config = new pulumi.Config();");
  p.stmt('const orgId = config.require("orgId");');
  p.stmt('const billingAccount = config.require("billingAccount");');
  p.blank();
  p.resource("services", "gcp.organizations.Folder", "services", { displayName: "services", parent: raw("`organizations/${orgId}`") });
  p.blank();
  for (const [constraint, value] of Object.entries(policy.constraints)) {
    const rule = value === true ? { enforce: "TRUE" } : { values: { allowedValues: value } };
    p.resource(`policy_${ident(constraint.split("/")[1].replace(/\./g, "_"))}`, "gcp.orgpolicy.Policy", constraint.split("/")[1], {
      name: raw(`\`organizations/\${orgId}/policies/${constraint.split("/")[1]}\``),
      parent: raw("`organizations/${orgId}`"),
      spec: { rules: [rule] },
    });
  }
  p.resource("guardrails", "gcp.iam.v2.DenyPolicy", "service-guardrails", {
    parent: raw("encodeURIComponent(`cloudresourcemanager.googleapis.com/organizations/${orgId}`)"),
    name: "service-guardrails",
    rules: policy.rules.filter((r) => r.deny).map((r) => ({
      description: r.id,
      denyRule: { deniedPrincipals: ["principalSet://goog/public:all"], deniedPermissions: r.deny },
    })),
  });
  const ids: Record<string, string> = {};
  for (const service of services) {
    p.blank();
    const fv = `folder_${ident(service)}`;
    p.resource(fv, "gcp.organizations.Folder", service, { displayName: service, parent: raw("services.name") });
    for (const env of i.environments) {
      const v = `project_${ident(service)}_${env}`;
      p.resource(v, "gcp.organizations.Project", `${service}-${env}`, {
        name: `${service}-${env}`,
        projectId: `${service}-${env}`,
        folderId: raw(`${fv}.name`),
        billingAccount: raw("billingAccount"),
        labels: { service, env },
        deletionPolicy: env === "prod" ? "PREVENT" : "DELETE",
      });
      ids[`${service}-${env}`] = `${v}.projectId`;
    }
  }
  p.exports({ projectIds: lit(Object.fromEntries(Object.entries(ids).map(([k, v]) => [k, raw(v)])), 0) });
  return p.source();
}

export function stack(i: Intent, env: Env): string {
  const name = `${i.service}-${env}`;
  const prod = env === "prod";
  const cap = Math.trunc(i.budget * (prod ? 0.7 : 0.3 / Math.max(1, i.environments.length - 1)));
  const p = new Program(['import * as gcp from "@pulumi/gcp";', 'import * as pulumi from "@pulumi/pulumi";']);
  p.comment(`${name}: Cloud Run service, Pub/Sub with a dead-letter topic, a private artifacts bucket, CMEK and a monthly budget, in the project the organization program created.`);
  p.stmt("const config = new pulumi.Config();");
  p.stmt('const project = config.require("project");');
  p.resource("target", "gcp.Provider", "target", {
    project: raw("project"),
    region: i.region,
    defaultLabels: { service: i.service, env, restricted: String(i.restricted) },
  });
  p.stmt("const opts = { provider: target };");
  p.blank();
  p.resource("ring", "gcp.kms.KeyRing", "ring", { name, location: i.region }, raw("opts"));
  p.resource("dataKey", "gcp.kms.CryptoKey", "data", { name: "data", keyRing: raw("ring.id"), rotationPeriod: "7776000s" }, raw("opts"));
  p.resource("runtime", "gcp.serviceaccount.Account", "runtime", { accountId: short(`run-${env}-${i.service}`, 30), displayName: `${name} runtime` }, raw("opts"));
  p.blank();
  p.resource("apiToken", "gcp.secretmanager.Secret", "api-token", {
    secretId: `${name}-api-token`,
    replication: { userManaged: { replicas: [{ location: i.region }] } },
  }, raw("opts"));
  p.resource("artifacts", "gcp.storage.Bucket", "artifacts", {
    name: raw("`${project}-" + name + "-artifacts`"),
    location: i.region,
    uniformBucketLevelAccess: true,
    publicAccessPrevention: "enforced",
    encryption: { defaultKmsKeyName: raw("dataKey.id") },
    versioning: { enabled: prod },
    lifecycleRules: [{ condition: { age: 90 }, action: { type: "SetStorageClass", storageClass: "COLDLINE" } }],
  }, raw("opts"));
  p.blank();
  p.resource("api", "gcp.cloudrunv2.Service", "api", {
    name,
    location: i.region,
    ingress: "INGRESS_TRAFFIC_INTERNAL_LOAD_BALANCER",
    deletionProtection: prod,
    template: {
      serviceAccount: raw("runtime.email"),
      scaling: { minInstanceCount: prod ? 2 : 0, maxInstanceCount: prod ? 50 : 5 },
      containers: [{
        image: raw('config.require("image")'),
        resources: { limits: { cpu: "2", memory: "1Gi" } },
        envs: [
          { name: "ARTIFACT_BUCKET", value: raw("artifacts.name") },
          { name: "API_TOKEN", valueSource: { secretKeyRef: { secret: raw("apiToken.secretId"), version: "latest" } } },
        ],
      }],
    },
  }, raw("opts"));
  p.resource("pushInvoker", "gcp.cloudrunv2.ServiceIamMember", "push-invoker", {
    name: raw("api.name"),
    location: i.region,
    role: "roles/run.invoker",
    member: raw("pulumi.interpolate`serviceAccount:${runtime.email}`"),
  }, raw("opts"));
  p.blank();
  p.resource("events", "gcp.pubsub.Topic", "events", { name: `${name}-events`, kmsKeyName: raw("dataKey.id") }, raw("opts"));
  p.resource("dead", "gcp.pubsub.Topic", "dead-letter", { name: `${name}-events-dead`, kmsKeyName: raw("dataKey.id") }, raw("opts"));
  p.resource("worker", "gcp.pubsub.Subscription", "worker", {
    name: `${name}-worker`,
    topic: raw("events.id"),
    ackDeadlineSeconds: 60,
    retryPolicy: { minimumBackoff: "10s", maximumBackoff: "600s" },
    deadLetterPolicy: { deadLetterTopic: raw("dead.id"), maxDeliveryAttempts: 5 },
    pushConfig: { pushEndpoint: raw("pulumi.interpolate`${api.uri}/events`"), oidcToken: { serviceAccountEmail: raw("runtime.email") } },
  }, raw("opts"));
  p.resource("reconcile", "gcp.cloudscheduler.Job", "reconcile", {
    name: `${name}-reconcile`,
    region: i.region,
    schedule: "*/15 * * * *",
    pubsubTarget: { topicName: raw("events.id"), data: raw('Buffer.from("reconcile").toString("base64")') },
  }, raw("opts"));
  p.blank();
  p.resource("monthly", "gcp.billing.Budget", "monthly", {
    billingAccount: raw('config.require("billingAccount")'),
    displayName: `${name}-monthly`,
    budgetFilter: { projects: [raw("`projects/${project}`")] },
    amount: { specifiedAmount: { currencyCode: "USD", units: String(cap) } },
    thresholdRules: [
      { thresholdPercent: 0.8, spendBasis: "FORECASTED_SPEND" },
      { thresholdPercent: 1.0, spendBasis: "CURRENT_SPEND" },
    ],
  });
  p.exports({ serviceUrl: "api.uri", artifactsBucket: "artifacts.name", deadLetterTopic: "dead.name", monthlyBudgetUsd: String(cap) });
  return p.source();
}

export function prometheusRules(services: string[], slo: number): string {
  const budget = ((100 - slo) / 100).toFixed(6).replace(/0+$/, "");
  const out = ["groups:"];
  const windows = [...new Map(POLICIES.flatMap((x) => [x.long, x.short]).map((w) => [w.name, w])).values()].sort((a, b) => a.minutes - b.minutes);
  for (const service of services) {
    const sel = `service="${service}",route="publish"`;
    out.push(`  - name: ${service}-publish-slo`, "    rules:");
    for (const w of windows)
      out.push(`      - record: slo:publish_error_ratio:rate${w.name}`,
        `        expr: sum(rate(http_requests_total{${sel},code=~"5.."}[${w.name}])) / sum(rate(http_requests_total{${sel}}[${w.name}]))`,
        "        labels:", `          service: ${service}`);
    for (const x of POLICIES) {
      const limit = `(${x.factor.toFixed(1)} * ${budget})`;
      out.push(`      - alert: PublishBurn${x.long.name}`,
        `        expr: slo:publish_error_ratio:rate${x.long.name}{service="${service}"} > ${limit} and slo:publish_error_ratio:rate${x.short.name}{service="${service}"} > ${limit}`,
        "        labels:", `          severity: ${x.severity}`, `          service: ${service}`);
    }
  }
  return out.join("\n") + "\n";
}

const stackNames = (i: Intent) => i.environments.map((e) => `${i.service}-${e}`);

export function workflow(i: Intent): string {
  const stacks = stackNames(i).join(", ");
  return `name: platform-stacks
on:
  pull_request:
  push:
    branches: [main]
permissions:
  id-token: write
  contents: read
  pull-requests: write
jobs:
  preview:
    runs-on: ubuntu-latest
    strategy:
      matrix:
        stack: [${stacks}]
    steps:
      - uses: actions/checkout@v4
      - uses: actions/setup-node@v4
        with: { node-version: "22" }
      - run: npm ci
      - run: npx tsc --noEmit
      - uses: google-github-actions/auth@v2
        with:
          workload_identity_provider: \${{ vars.WIF_PROVIDER }}
          service_account: \${{ vars.PREVIEW_SA }}
      - uses: pulumi/actions@v6
        with:
          command: preview
          work-dir: stacks/\${{ matrix.stack }}
          stack-name: \${{ matrix.stack }}
          comment-on-pr: true
  apply:
    if: github.ref == 'refs/heads/main'
    needs: preview
    runs-on: ubuntu-latest
    environment: production
    strategy:
      max-parallel: 1
      matrix:
        stack: [${stacks}]
    steps:
      - uses: actions/checkout@v4
      - uses: actions/setup-node@v4
        with: { node-version: "22" }
      - run: npm ci
      - uses: google-github-actions/auth@v2
        with:
          workload_identity_provider: \${{ vars.WIF_PROVIDER }}
          service_account: \${{ vars.APPLY_SA }}
      - uses: pulumi/actions@v6
        with:
          command: up
          work-dir: stacks/\${{ matrix.stack }}
          stack-name: \${{ matrix.stack }}
`;
}

export function render(i: Intent): Record<string, string> {
  if (!/^[a-z0-9][a-z0-9-]{1,19}$/.test(i.service)) throw new Error(`service is not a valid slug: ${i.service}`);
  const services = [...EXISTING, ...(EXISTING.includes(i.service) ? [] : [i.service])];
  const files: Record<string, string> = {
    "package.json": JSON.stringify({
      name: "platform-stacks", private: true,
      dependencies: { "@pulumi/gcp": "^8.0.0", "@pulumi/pulumi": "^3.0.0" },
      devDependencies: { "@types/node": "^22", typescript: "~5.7.0" },
    }, null, 2) + "\n",
    "tsconfig.json": JSON.stringify({ compilerOptions: { target: "ES2022", module: "commonjs", strict: true, outDir: "bin", skipLibCheck: true, types: ["node"] }, include: ["org/*.ts", "stacks/*/*.ts"] }, null, 2) + "\n",
    "org/Pulumi.yaml": "name: platform-org\nruntime: nodejs\ndescription: Folders, projects and the guardrails\n",
    "org/index.ts": organization(services, i),
  };
  for (const env of i.environments) {
    const name = `${i.service}-${env}`;
    files[`stacks/${name}/Pulumi.yaml`] = `name: ${name}\nruntime: nodejs\ndescription: ${name} Cloud Run, Pub/Sub, artifacts bucket and budget\n`;
    files[`stacks/${name}/Pulumi.${name}.yaml`] = `config:\n  gcp:region: ${i.region}\n  ${name}:project: ${name}\n  ${name}:billingAccount: "000000-000000-000000"\n  ${name}:image: ${i.region}-docker.pkg.dev/${name}/apps/${i.service}:latest\n`;
    files[`stacks/${name}/index.ts`] = stack(i, env);
  }
  files["monitoring/publish-burn-rules.yaml"] = prometheusRules(services, i.slo);
  files[".github/workflows/platform-stacks.yml"] = workflow(i);
  return files;
}
