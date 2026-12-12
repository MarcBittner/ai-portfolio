import { Program, lit, raw } from "./emit.js";
import type { Env, Intent } from "./intent.js";
import { POLICIES } from "./burn.js";
import { guardrailPolicy } from "./scp.js";

export const EXISTING = ["inkwell-cards", "tilebox-photo"];
const ident = (slug: string) => slug.replace(/-/g, "_");
const CIDR: Record<Env, number> = { dev: 10, staging: 20, prod: 30 };
const trust = (service: string) =>
  raw(`JSON.stringify(${lit({ Version: "2012-10-17", Statement: [{ Effect: "Allow", Principal: { Service: service }, Action: "sts:AssumeRole" }] }, 0)})`);

export function organization(brands: string[], i: Intent): string {
  const p = new Program(['import * as aws from "@pulumi/aws";']);
  p.comment("Organization units, accounts and the guardrail SCP. Run once per new brand from the management account.");
  p.stmt("const org = aws.organizations.getOrganizationOutput({});");
  p.resource("brands", "aws.organizations.OrganizationalUnit", "brands", { name: "brands", parentId: raw("org.roots[0].id") });
  p.blank();
  p.resource("guardrails", "aws.organizations.Policy", "brand-guardrails", {
    name: "brand-guardrails",
    type: "SERVICE_CONTROL_POLICY",
    content: raw(`JSON.stringify(${lit(guardrailPolicy(i.region), 0)})`),
  });
  p.resource("guardrailsAttachment", "aws.organizations.PolicyAttachment", "brand-guardrails", {
    policyId: raw("guardrails.id"),
    targetId: raw("brands.id"),
  });
  const ids: Record<string, string> = {};
  for (const brand of brands) {
    p.blank();
    const ou = `ou_${ident(brand)}`;
    p.resource(ou, "aws.organizations.OrganizationalUnit", brand, { name: brand, parentId: raw("brands.id") });
    for (const env of i.environments) {
      const v = `acct_${ident(brand)}_${env}`;
      p.resource(v, "aws.organizations.Account", `${brand}-${env}`, {
        name: `${brand}-${env}`,
        email: `aws+${brand}-${env}@example.com`,
        parentId: raw(`${ou}.id`),
        roleName: "OrganizationAccountAccessRole",
        tags: { brand, env },
      }, { protect: env === "prod" });
      ids[`${brand}-${env}`] = `${v}.id`;
    }
  }
  p.exports({ accountIds: lit(Object.fromEntries(Object.entries(ids).map(([k, v]) => [k, raw(v)])), 0) });
  return p.source();
}

export function stack(i: Intent, env: Env): string {
  const name = `${i.brand}-${env}`;
  const nodes = env === "prod" ? 6 : 2;
  const cap = Math.trunc(i.budget * (env === "prod" ? 0.7 : 0.3 / Math.max(1, i.environments.length - 1)));
  const p = new Program(['import * as aws from "@pulumi/aws";', 'import * as pulumi from "@pulumi/pulumi";']);
  p.comment(`${name}: network, private EKS, encrypted uploads bucket and a monthly budget, in the account the organization program created.`);
  p.stmt("const config = new pulumi.Config();");
  p.resource("target", "aws.Provider", "target", {
    region: i.region,
    assumeRole: { roleArn: raw('`arn:aws:iam::${config.require("accountId")}:role/OrganizationAccountAccessRole`') },
    defaultTags: { tags: { brand: i.brand, env, pci: String(i.pci) } },
  });
  p.stmt("const opts = { provider: target };");
  p.blank();
  p.stmt('const zones = aws.getAvailabilityZonesOutput({ state: "available" }, opts);');
  p.resource("vpc", "aws.ec2.Vpc", "vpc", { cidrBlock: `10.${CIDR[env]}.0.0/16`, enableDnsHostnames: true }, raw("opts"));
  p.stmt("const privateSubnets = [0, 1, 2].map((n) =>");
  p.stmt("  new aws.ec2.Subnet(`private-${n}`, {");
  p.stmt("    vpcId: vpc.id,");
  p.stmt(`    cidrBlock: \`10.${CIDR[env]}.\${n * 16}.0/20\`,`);
  p.stmt("    availabilityZone: zones.names[n],");
  p.stmt("  }, opts));");
  p.blank();
  p.resource("dataKey", "aws.kms.Key", "data", { enableKeyRotation: true }, raw("opts"));
  p.resource("clusterRole", "aws.iam.Role", "cluster", { name: `${name}-cluster`, assumeRolePolicy: trust("eks.amazonaws.com") }, raw("opts"));
  p.resource("clusterPolicy", "aws.iam.RolePolicyAttachment", "cluster", {
    role: raw("clusterRole.name"),
    policyArn: "arn:aws:iam::aws:policy/AmazonEKSClusterPolicy",
  }, raw("opts"));
  p.resource("cluster", "aws.eks.Cluster", "cluster", {
    name,
    roleArn: raw("clusterRole.arn"),
    enabledClusterLogTypes: ["api", "audit", "authenticator"],
    vpcConfig: { subnetIds: raw("privateSubnets.map((s) => s.id)"), endpointPrivateAccess: true, endpointPublicAccess: false },
    encryptionConfig: { resources: ["secrets"], provider: { keyArn: raw("dataKey.arn") } },
  }, raw("{ ...opts, dependsOn: [clusterPolicy] }"));
  p.blank();
  p.resource("nodeRole", "aws.iam.Role", "node", { name: `${name}-node`, assumeRolePolicy: trust("ec2.amazonaws.com") }, raw("opts"));
  p.stmt('const nodePolicies = ["AmazonEKSWorkerNodePolicy", "AmazonEKS_CNI_Policy", "AmazonEC2ContainerRegistryReadOnly"].map((policy) =>');
  p.stmt("  new aws.iam.RolePolicyAttachment(`node-${policy}`, {");
  p.stmt("    role: nodeRole.name,");
  p.stmt("    policyArn: `arn:aws:iam::aws:policy/${policy}`,");
  p.stmt("  }, opts));");
  p.resource("nodes", "aws.eks.NodeGroup", "default", {
    clusterName: raw("cluster.name"),
    nodeRoleArn: raw("nodeRole.arn"),
    subnetIds: raw("privateSubnets.map((s) => s.id)"),
    instanceTypes: ["m7g.xlarge"],
    amiType: "AL2023_ARM_64_STANDARD",
    scalingConfig: { desiredSize: nodes, minSize: nodes, maxSize: nodes * 4 },
  }, raw("{ ...opts, dependsOn: nodePolicies }"));
  p.blank();
  p.resource("uploads", "aws.s3.BucketV2", "uploads", { bucketPrefix: `${name.slice(0, 30)}-` }, raw("opts"));
  p.resource("uploadsAccess", "aws.s3.BucketPublicAccessBlock", "uploads", {
    bucket: raw("uploads.id"),
    blockPublicAcls: true,
    blockPublicPolicy: true,
    ignorePublicAcls: true,
    restrictPublicBuckets: true,
  }, raw("opts"));
  p.resource("uploadsEncryption", "aws.s3.BucketServerSideEncryptionConfigurationV2", "uploads", {
    bucket: raw("uploads.id"),
    rules: [{ applyServerSideEncryptionByDefault: { sseAlgorithm: "aws:kms", kmsMasterKeyId: raw("dataKey.arn") } }],
  }, raw("opts"));
  p.resource("uploadsTiering", "aws.s3.BucketIntelligentTieringConfiguration", "uploads", {
    bucket: raw("uploads.id"),
    name: "archive-cold-photos",
    tierings: [{ accessTier: "ARCHIVE_ACCESS", days: 90 }],
  }, raw("opts"));
  p.blank();
  p.resource("monthly", "aws.budgets.Budget", "monthly", {
    name: `${name}-monthly`,
    budgetType: "COST",
    limitAmount: String(cap),
    limitUnit: "USD",
    timeUnit: "MONTHLY",
    notifications: [
      { comparisonOperator: "GREATER_THAN", threshold: 80, thresholdType: "PERCENTAGE", notificationType: "FORECASTED", subscriberEmailAddresses: ["platform-oncall@example.com"] },
      { comparisonOperator: "GREATER_THAN", threshold: 100, thresholdType: "PERCENTAGE", notificationType: "ACTUAL", subscriberEmailAddresses: ["platform-oncall@example.com"] },
    ],
  }, raw("opts"));
  p.exports({ clusterName: "cluster.name", uploadsBucket: "uploads.bucket", monthlyBudgetUsd: String(cap) });
  return p.source();
}

export function prometheusRules(brands: string[], slo: number): string {
  const budget = ((100 - slo) / 100).toFixed(6).replace(/0+$/, "");
  const out = ["groups:"];
  const windows = [...new Map(POLICIES.flatMap((x) => [x.long, x.short]).map((w) => [w.name, w])).values()].sort((a, b) => a.minutes - b.minutes);
  for (const brand of brands) {
    const sel = `brand="${brand}",route="checkout"`;
    out.push(`  - name: ${brand}-checkout-slo`, "    rules:");
    for (const w of windows)
      out.push(`      - record: slo:checkout_error_ratio:rate${w.name}`,
        `        expr: sum(rate(http_requests_total{${sel},code=~"5.."}[${w.name}])) / sum(rate(http_requests_total{${sel}}[${w.name}]))`,
        "        labels:", `          brand: ${brand}`);
    for (const x of POLICIES) {
      const limit = `(${x.factor.toFixed(1)} * ${budget})`;
      out.push(`      - alert: CheckoutBurn${x.long.name}`,
        `        expr: slo:checkout_error_ratio:rate${x.long.name}{brand="${brand}"} > ${limit} and slo:checkout_error_ratio:rate${x.short.name}{brand="${brand}"} > ${limit}`,
        "        labels:", `          severity: ${x.severity}`, `          brand: ${brand}`);
    }
  }
  return out.join("\n") + "\n";
}

const stackNames = (i: Intent) => i.environments.map((e) => `${i.brand}-${e}`);

export function workflow(i: Intent): string {
  const stacks = stackNames(i).join(", ");
  return `name: landing-zone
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
      - uses: aws-actions/configure-aws-credentials@v4
        with:
          role-to-assume: \${{ vars.PREVIEW_ROLE_ARN }}
          aws-region: ${i.region}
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
      - uses: aws-actions/configure-aws-credentials@v4
        with:
          role-to-assume: \${{ vars.APPLY_ROLE_ARN }}
          aws-region: ${i.region}
      - uses: pulumi/actions@v6
        with:
          command: up
          work-dir: stacks/\${{ matrix.stack }}
          stack-name: \${{ matrix.stack }}
`;
}

export function render(i: Intent): Record<string, string> {
  if (!/^[a-z0-9][a-z0-9-]{1,19}$/.test(i.brand)) throw new Error(`brand is not a valid slug: ${i.brand}`);
  const brands = [...EXISTING, ...(EXISTING.includes(i.brand) ? [] : [i.brand])];
  const files: Record<string, string> = {
    "package.json": JSON.stringify({
      name: "landing-zone", private: true,
      dependencies: { "@pulumi/aws": "^6.0.0", "@pulumi/pulumi": "^3.0.0" },
      devDependencies: { "@types/node": "^22", typescript: "~5.7.0" },
    }, null, 2) + "\n",
    "tsconfig.json": JSON.stringify({ compilerOptions: { target: "ES2022", module: "commonjs", strict: true, outDir: "bin", skipLibCheck: true, types: ["node"] }, include: ["org/*.ts", "stacks/*/*.ts"] }, null, 2) + "\n",
    "org/Pulumi.yaml": "name: landing-zone-org\nruntime: nodejs\ndescription: Organization units, accounts and the guardrail SCP\n",
    "org/index.ts": organization(brands, i),
  };
  for (const env of i.environments) {
    const name = `${i.brand}-${env}`;
    files[`stacks/${name}/Pulumi.yaml`] = `name: ${name}\nruntime: nodejs\ndescription: ${name} network, private EKS, uploads bucket and budget\n`;
    files[`stacks/${name}/Pulumi.${name}.yaml`] = `config:\n  aws:region: ${i.region}\n  ${name}:accountId: "000000000000"\n`;
    files[`stacks/${name}/index.ts`] = stack(i, env);
  }
  files["monitoring/checkout-burn-rules.yaml"] = prometheusRules(brands, i.slo);
  files[".github/workflows/landing-zone.yml"] = workflow(i);
  return files;
}
