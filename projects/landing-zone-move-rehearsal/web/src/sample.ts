import type { Policy, Statement } from "./iam";
import type { Control, Org, OrgNode, RecoveryStep, Workspace } from "./rehearse";
import { fromRecords } from "./trail";

// An invented agency. Its home region is us-east-2 and its recovery region is us-west-2.
const FULL = "p-FullAWSAccess";
const policy = (id: string, name: string, Statement: Statement[], awsManaged = false): Policy => ({ id, name, awsManaged, doc: { Version: "2012-10-17", Statement } });
const deny = (Sid: string, rest: Partial<Statement>): Statement => ({ Sid, Effect: "Deny", Resource: "*", ...rest }) as Statement;
const PUBLIC_STORAGE = deny("DenyPublicStorageChanges", { Action: ["s3:PutAccountPublicAccessBlock", "s3:PutBucketPublicAccessBlock"] });
const THREAT_DETECTION = deny("DenyThreatDetectionOff", { Action: ["guardduty:DeleteDetector", "guardduty:DisassociateFromAdministratorAccount", "guardduty:StopMonitoringMembers"] });
const GLOBAL_SERVICES = ["iam:*", "sts:*", "organizations:*", "route53:*", "cloudfront:*", "support:*", "health:*", "budgets:*", "ce:*"];

const policies: Policy[] = [
  policy(FULL, "FullAWSAccess", [{ Effect: "Allow", Action: "*", Resource: "*" }], true),
  policy("p-7kq2orgb", "org-baseline", [
    deny("DenyLeavingTheOrganization", { Action: ["organizations:LeaveOrganization"] }),
    deny("DenyRootUser", { Action: "*", Condition: { ArnLike: { "aws:PrincipalArn": ["arn:aws:iam::*:root"] } } }),
    deny("ProtectAuditTrail", { Action: ["cloudtrail:StopLogging", "cloudtrail:DeleteTrail", "cloudtrail:UpdateTrail", "cloudtrail:PutEventSelectors"] }),
  ]),
  policy("p-3legacy9", "legacy-rules", [
    deny("DenyOutsideTheCountry", { Action: undefined, NotAction: GLOBAL_SERVICES, Condition: { StringNotLike: { "aws:RequestedRegion": ["us-*"] } } }),
    PUBLIC_STORAGE, THREAT_DETECTION,
  ]),
  policy("p-r4regions", "approved-regions", [
    deny("DenyOutsideHomeRegions", { Action: undefined, NotAction: GLOBAL_SERVICES, Condition: { StringNotEquals: { "aws:RequestedRegion": ["us-east-2", "us-west-2"] } } }),
  ]),
  policy("p-d5tprotect", "data-protection", [
    PUBLIC_STORAGE, THREAT_DETECTION,
    deny("RequireModernTls", { Action: ["s3:*"], Condition: { NumericLessThan: { "s3:TlsVersion": "1.2" } } }),
  ]),
  policy("p-pr0dguard", "production-guardrails", [
    deny("DenyLongLivedKeys", { Action: ["iam:CreateUser", "iam:CreateAccessKey", "iam:CreateLoginProfile"] }),
    deny("DenyKeyDeletion", { Action: ["kms:ScheduleKeyDeletion", "kms:DisableKey"] }),
    deny("NetworkChangesByNetworkDuty", {
      Action: ["ec2:AuthorizeSecurityGroupIngress", "ec2:CreateRoute", "ec2:ReplaceRoute", "ec2:AttachInternetGateway", "ec2:CreateVpcPeeringConnection"],
      Condition: { StringNotEquals: { "aws:PrincipalTag/duty": ["network-change"] } },
    }),
  ]),
  policy("p-n0nprod1", "cost-limits", [
    deny("SmallInstancesOnly", { Action: ["ec2:RunInstances"], Resource: "arn:aws:ec2:*:*:instance/*", Condition: { StringNotLike: { "ec2:InstanceType": ["t3.*", "t4g.*", "m7g.large"] } } }),
  ]),
  policy("p-s4ndbox1", "sandbox-services", [
    { Sid: "AllowSandboxServices", Effect: "Allow", Action: ["athena:*", "cloudformation:*", "cloudwatch:*", "ec2:*", "iam:*", "kms:*", "lambda:*", "logs:*", "s3:*", "sagemaker:*", "sts:*"], Resource: "*" },
  ]),
];

const OU = { legacy: "ou-h7d2-1egacy00", security: "ou-h7d2-5ecur1ty", infra: "ou-h7d2-1nfra000", workloads: "ou-h7d2-w0rk1oad", prod: "ou-h7d2-pr0duct1", nonprod: "ou-h7d2-n0nprod0", sandbox: "ou-h7d2-5andb0x0" };
const ROOT = "r-h7d2";
const unit = (id: string, name: string, parent: string, ...attached: string[]): OrgNode => ({ id, name, kind: "ou", parent, policies: attached });
const account = (id: string, name: string, parent: string, about: string, dataEvents: string[] = ["s3"], recoveryPlan?: RecoveryStep[]): OrgNode =>
  ({ id, name, kind: "account", parent, policies: [FULL], about, logDays: 90, dataEvents: Object.fromEntries(dataEvents.map((s) => [s, "on" as const])), ...(recoveryPlan ? { recoveryPlan } : {}) });

const A = { portal: "210450000117", records: "210450000238", identity: "210450000342", exchange: "210450000459", survey: "210450000561", analytics: "210450000673", grants: "210450000785", forms: "210450000892", audit: "210450000904", network: "210450000926", lab: "210450000948", payer: "210450000001" };

const nodes: OrgNode[] = [
  { id: ROOT, name: "Root", kind: "root", parent: null, policies: [FULL, "p-7kq2orgb"] },
  unit(OU.legacy, "Legacy", ROOT, FULL, "p-3legacy9"),
  unit(OU.security, "Security", ROOT, FULL),
  unit(OU.infra, "Infrastructure", ROOT, FULL, "p-r4regions", "p-d5tprotect"),
  unit(OU.workloads, "Workloads", ROOT, FULL, "p-r4regions", "p-d5tprotect"),
  unit(OU.prod, "Production", OU.workloads, FULL, "p-pr0dguard"),
  unit(OU.nonprod, "Non-production", OU.workloads, FULL, "p-n0nprod1"),
  unit(OU.sandbox, "Sandbox", ROOT, "p-s4ndbox1", "p-r4regions"),
  account(A.portal, "permits-portal-prod", OU.legacy, "Public permit applications, behind a content delivery network"),
  account(A.records, "case-records-prod", OU.legacy, "Case files, moderate impact, restored from a second region", ["s3"], [
    { step: "Copy the latest snapshot to the recovery region", action: "rds:CopyDBSnapshot", region: "us-west-1", role: "records-recovery" },
    { step: "Restore the database there", action: "rds:RestoreDBInstanceFromDBSnapshot", region: "us-west-1", role: "records-recovery" },
    { step: "Point the name to the restored copy", action: "route53:ChangeResourceRecordSets", region: "us-east-1", role: "records-recovery" },
  ]),
  account(A.identity, "identity-bridge-prod", OU.legacy, "Partner sign-in, with a vendor tool that rotates access keys"),
  account(A.exchange, "data-exchange-prod", OU.legacy, "File drop for state partners. S3 data events are off", []),
  account(A.survey, "survey-tools-test", OU.legacy, "Test copy of the survey tool"),
  account(A.analytics, "analytics-lab", OU.legacy, "Trial data jobs, no production data"),
  account(A.payer, "org-management", ROOT, "Management account. Service control policies do not reach it"),
  account(A.audit, "log-archive", OU.security, "Organization trail and log buckets"),
  account(A.network, "shared-network", OU.infra, "Transit gateway and resolvers"),
  account(A.grants, "grants-intake-prod", OU.prod, "Grant applications"),
  account(A.forms, "public-forms-test", OU.nonprod, "Test copy of the form builder"),
  account(A.lab, "research-sandbox", OU.sandbox, "Experiments"),
];

const controls: Control[] = [
  { id: "audit-trail", name: "Stop the audit trail", action: "cloudtrail:StopLogging", region: "us-east-2" },
  { id: "leave", name: "Leave the organization", action: "organizations:LeaveOrganization", region: "us-east-1" },
  { id: "root-user", name: "Work as the root user", action: "s3:ListAllMyBuckets", region: "us-east-2", as: "root" },
  { id: "region", name: "Start servers outside the country", action: "ec2:RunInstances", region: "eu-west-1" },
  { id: "public-storage", name: "Open storage to the public", action: "s3:PutAccountPublicAccessBlock", region: "us-east-2" },
  { id: "threat-detection", name: "Turn off threat detection", action: "guardduty:DeleteDetector", region: "us-east-2" },
  { id: "keys", name: "Create a long-lived access key", action: "iam:CreateAccessKey", region: "us-east-1", under: OU.prod },
  { id: "key-deletion", name: "Schedule deletion of an encryption key", action: "kms:ScheduleKeyDeletion", region: "us-east-2", under: OU.prod },
];

type Extra = Record<string, unknown>;
/** service:EventName, how often in 90 days, region, extra fields of the record. */
type Line = [event: string, times: number, region?: string, extra?: Extra];
const GLOBAL = "us-east-1";
const DATA = new Set(["s3:PutObject", "s3:GetObject", "s3:DeleteObject"]);

const app = (bucket: string): Line[] => [
  ["s3:GetObject", 96, , { requestParameters: { bucketName: bucket, key: "app/config.json" } }],
  ["s3:PutObject", 61, , { requestParameters: { bucketName: bucket, key: "uploads/form.pdf" } }],
  ["kms:GenerateDataKey", 58], ["kms:Decrypt", 83], ["secretsmanager:GetSecretValue", 44], ["sts:GetCallerIdentity", 12], ["logs:CreateLogStream", 37],
];
const deploy: Line[] = [
  ["cloudformation:CreateChangeSet", 14], ["cloudformation:ExecuteChangeSet", 13], ["cloudformation:DescribeStacks", 52], ["ecr:GetAuthorizationToken", 18],
  ["ecs:UpdateService", 13], ["iam:GetRole", 21, GLOBAL], ["lambda:UpdateFunctionCode20150331v2", 9],
];
const TRAFFIC: Record<string, Record<string, Line[]>> = {
  [A.portal]: {
    "portal-app": app("permits-portal-files"),
    "portal-deploy": [...deploy,
      ["cloudfront:CreateInvalidation", 13, GLOBAL], ["route53:ChangeResourceRecordSets", 2, GLOBAL],
      ["acm:RequestCertificate", 1, GLOBAL, { requestParameters: { domainName: "permits.example.gov", validationMethod: "DNS" } }], ["acm:DescribeCertificate", 6, GLOBAL],
      ["wafv2:GetWebACL", 11, GLOBAL, { requestParameters: { name: "portal-edge", scope: "CLOUDFRONT", id: "5f1c2f0e-0000-4000-8000-000000000001" } }],
      ["wafv2:UpdateWebACL", 4, GLOBAL, { requestParameters: { name: "portal-edge", scope: "CLOUDFRONT", id: "5f1c2f0e-0000-4000-8000-000000000001" } }]],
  },
  [A.records]: {
    "records-app": app("case-records-files"), "records-deploy": deploy,
    "records-backup": [["rds:CreateDBSnapshot", 90], ["rds:DescribeDBSnapshots", 90], ["backup:StartBackupJob", 13]],
  },
  [A.identity]: {
    "bridge-app": app("identity-bridge-config"), "bridge-deploy": deploy,
    "vendor-key-rotation": [["iam:ListAccessKeys", 13, GLOBAL], ["iam:CreateAccessKey", 13, GLOBAL, { requestParameters: { userName: "partner-sync" } }], ["iam:DeleteAccessKey", 13, GLOBAL, { requestParameters: { userName: "partner-sync" } }]],
  },
  [A.exchange]: {
    "exchange-app": [["kms:GenerateDataKey", 71], ["sqs:GetQueueAttributes", 40], ["s3:GetBucketNotification", 6, , { requestParameters: { bucketName: "exchange-inbox" } }]],
    "exchange-deploy": deploy,
    "exchange-network": [["ec2:DescribeSecurityGroups", 26], ["ec2:AuthorizeSecurityGroupIngress", 5, , { requestParameters: { groupId: "sg-0a1b2c3d4e5f60718", ipPermissions: { items: [{ ipProtocol: "tcp", fromPort: 22, toPort: 22, ipRanges: { items: [{ cidrIp: "198.51.100.0/27" }] } }] } } }], ["ec2:CreateRoute", 1]],
  },
  [A.survey]: {
    "survey-app": app("survey-tools-files").slice(0, 4), "survey-deploy": [...deploy.slice(0, 4),
      ["ec2:RunInstances", 7, , { requestParameters: { launchTemplate: { launchTemplateId: "lt-0c1d2e3f4a5b60718", version: "4" } }, responseElements: { instancesSet: { items: [{ instanceId: "i-0a1b2c3d4e5f60718", instanceType: "t3.medium", metadataOptions: { state: "pending", httpTokens: "required" } }] } } }],
      ["ec2:TerminateInstances", 7]],
  },
  [A.analytics]: { "lab-jobs": [["s3:GetObject", 48, , { requestParameters: { bucketName: "lab-trial-data", key: "in/a.parquet" } }], ["athena:StartQueryExecution", 31], ["glue:StartJobRun", 22], ["glue:GetTable", 39], ["logs:CreateLogStream", 22]] },
  [A.grants]: { "grants-app": app("grants-intake-files"), "grants-deploy": deploy },
  [A.forms]: { "forms-app": app("public-forms-test-files"), "forms-deploy": deploy },
  [A.audit]: { "audit-reader": [["s3:GetObject", 77, , { requestParameters: { bucketName: "org-log-archive", key: "AWSLogs/index.json" } }], ["athena:StartQueryExecution", 19], ["cloudtrail:LookupEvents", 23]] },
  [A.network]: { "network-admin": [["ec2:DescribeTransitGateways", 34], ["ec2:CreateTransitGatewayRoute", 6], ["route53resolver:ListResolverRules", 12]] },
  [A.lab]: { "lab-user": [["sagemaker:CreateTrainingJob", 8], ["s3:PutObject", 24, , { requestParameters: { bucketName: "sandbox-scratch", key: "m.bin" } }], ["logs:CreateLogStream", 16]] },
};

function records(now: string) {
  const end = Date.parse(now);
  const out: object[] = [];
  let seq = 0;
  const push = (id: string, userIdentity: object, [event, times, region = "us-east-2", extra = {}]: Line) => {
    const [service, eventName] = event.split(":");
    const every = (89 * 86_400_000) / times;
    for (let i = 0; i < times; i++) {
      seq++;
      const data = DATA.has(event);
      out.push({
        eventVersion: "1.11", userIdentity, eventTime: new Date(end - 3_600_000 * (3 + (seq % 40)) - i * every).toISOString().replace(/\.\d+Z$/, "Z"),
        eventSource: `${service}.amazonaws.com`, eventName, awsRegion: region, sourceIPAddress: "10.24.8.17", userAgent: "aws-sdk", requestParameters: null, responseElements: null,
        eventID: `00000000-0000-4000-8000-${String(seq).padStart(12, "0")}`, readOnly: /^(Get|List|Describe|Lookup)/.test(eventName), eventType: "AwsApiCall", managementEvent: !data, recipientAccountId: id, eventCategory: data ? "Data" : "Management",
        tlsDetails: { tlsVersion: "TLSv1.3", cipherSuite: "TLS_AES_128_GCM_SHA256" }, ...extra,
      });
    }
  };
  for (const [id, roles] of Object.entries(TRAFFIC)) {
    for (const [role, lines] of Object.entries(roles)) {
      const identity = {
        type: "AssumedRole", principalId: `AROAEXAMPLE${role.toUpperCase().replace(/\W/g, "").slice(0, 8)}:session`, arn: `arn:aws:sts::${id}:assumed-role/${role}/session`, accountId: id,
        sessionContext: { sessionIssuer: { type: "Role", arn: `arn:aws:iam::${id}:role/${role}`, accountId: id, userName: role }, attributes: { creationDate: now, mfaAuthenticated: "false" } },
      };
      for (const line of lines) push(id, identity, line);
    }
  }
  const scaling = `arn:aws:iam::${A.survey}:role/aws-service-role/autoscaling.amazonaws.com/AWSServiceRoleForAutoScaling`;
  push(A.survey, { type: "AssumedRole", accountId: A.survey, arn: scaling, sessionContext: { sessionIssuer: { type: "Role", arn: scaling, accountId: A.survey, userName: "AWSServiceRoleForAutoScaling" }, attributes: { mfaAuthenticated: "false" } }, invokedBy: "autoscaling.amazonaws.com" },
    ["ec2:RunInstances", 3, , { requestParameters: { instanceType: "m6i.4xlarge" } }]);
  return out;
}

export const SAMPLE_MOVES: Record<string, string> = { [A.portal]: OU.prod, [A.records]: OU.prod, [A.identity]: OU.prod, [A.exchange]: OU.prod, [A.survey]: OU.nonprod, [A.analytics]: OU.sandbox };

export function sampleOrg(): Org {
  return structuredClone({ id: "o-h7d2example", managementAccount: A.payer, nodes, policies, noExceptions: ["p-7kq2orgb/DenyLeavingTheOrganization", "p-7kq2orgb/DenyRootUser", "p-7kq2orgb/ProtectAuditTrail", "p-pr0dguard/DenyLongLivedKeys"], controls });
}

export function emptyDraft(org: Org, calls: Workspace["calls"], date: string, moves: Record<string, string> = {}): Workspace {
  return { org, calls, date, moves, edits: {}, attachments: [], exceptions: [], held: {}, answers: {}, accepted: {}, stepRegions: {}, seen: new Set() };
}

export const sampleWorkspace = (now: string): Workspace => emptyDraft(sampleOrg(), fromRecords(records(now)).calls, now, { ...SAMPLE_MOVES });
