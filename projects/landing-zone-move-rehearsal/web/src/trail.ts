import type { Call, Keys, Target } from "./iam";

// CloudTrail event names are API names. Most equal the IAM action; these do not.
const PREFIX: Record<string, string> = { monitoring: "cloudwatch", email: "ses", tagging: "tag", "models.lex": "lex", "runtime.lex": "lex", "runtime.sagemaker": "sagemaker" };
const ACTION: Record<string, string> = {
  "s3:ListBuckets": "ListAllMyBuckets", "s3:ListObjects": "ListBucket", "s3:ListObjectsV2": "ListBucket", "s3:ListObjectVersions": "ListBucketVersions", "s3:HeadBucket": "ListBucket",
  "s3:HeadObject": "GetObject", "s3:CopyObject": "PutObject", "s3:CreateMultipartUpload": "PutObject", "s3:UploadPart": "PutObject", "s3:UploadPartCopy": "PutObject",
  "s3:CompleteMultipartUpload": "PutObject", "s3:DeleteObjects": "DeleteObject", "s3:ListParts": "ListMultipartUploadParts", "s3:ListMultipartUploads": "ListBucketMultipartUploads",
  "s3:GetBucketEncryption": "GetEncryptionConfiguration", "s3:PutBucketEncryption": "PutEncryptionConfiguration", "s3:DeleteBucketEncryption": "PutEncryptionConfiguration",
  "s3:GetBucketLifecycle": "GetLifecycleConfiguration", "s3:PutBucketLifecycle": "PutLifecycleConfiguration", "s3:DeleteBucketLifecycle": "PutLifecycleConfiguration",
  "s3:GetBucketReplication": "GetReplicationConfiguration", "s3:PutBucketReplication": "PutReplicationConfiguration", "s3:DeleteBucketReplication": "PutReplicationConfiguration",
  "s3:GetPublicAccessBlock": "GetBucketPublicAccessBlock", "s3:PutPublicAccessBlock": "PutBucketPublicAccessBlock", "s3:DeletePublicAccessBlock": "PutBucketPublicAccessBlock",
  "s3:DeleteBucketPublicAccessBlock": "PutBucketPublicAccessBlock", "s3:DeleteAccountPublicAccessBlock": "PutAccountPublicAccessBlock",
  "s3:DeleteBucketTagging": "PutBucketTagging", "s3:DeleteBucketCors": "PutBucketCORS", "s3:PutBucketCors": "PutBucketCORS", "s3:GetBucketCors": "GetBucketCORS",
  "lambda:Invoke": "InvokeFunction",
};

type Json = any;

export function iamAction(eventSource: string, eventName: string): { service: string; action: string | null } {
  const host = eventSource.replace(/\.amazonaws\.com(\.cn)?$/, "");
  const service = PREFIX[host] ?? host;
  if (service === "apigateway") return { service, action: null }; // its IAM actions are HTTP verbs on resources
  const name = service === "lambda" ? eventName.replace(/\d{8}(v\d+)?$/, "") : eventName;
  return { service, action: `${service}:${ACTION[`${service}:${name}`] ?? name}` };
}

function exemption(u: Json, account: string): string | null {
  if (u.type === "AWSService" || (!u.type && u.invokedBy)) return "called by an AWS service, which service control policies do not reach";
  if (String(u.sessionContext?.sessionIssuer?.arn ?? "").includes(":role/aws-service-role/")) return "a service-linked role, which service control policies do not reach";
  if (u.type === "AWSAccount" || (u.accountId && u.accountId !== account)) return "called from another account, where that account's own policies apply";
  return null;
}

function requestKeys(r: Json, service: string): Keys {
  const u = r.userIdentity;
  const keys: Keys = {
    "aws:requestedregion": [r.awsRegion], "aws:principalisawsservice": ["false"], "aws:viaawsservice": [u.invokedBy ? "true" : "false"],
  };
  const principal = u.sessionContext?.sessionIssuer?.arn ?? u.arn;
  if (typeof principal === "string") keys["aws:principalarn"] = [principal];
  if (typeof u.accountId === "string") keys["aws:principalaccount"] = [u.accountId];
  if (typeof u.principalId === "string") keys["aws:userid"] = [u.principalId];
  if (u.type === "IAMUser" && typeof u.userName === "string") keys["aws:username"] = [u.userName];
  const mfa = u.sessionContext?.attributes?.mfaAuthenticated;
  if (mfa !== undefined) keys["aws:multifactorauthpresent"] = [String(mfa)];
  else if (u.type === "IAMUser") keys["aws:multifactorauthpresent"] = null;
  if (/^\d+\.\d+\.\d+\.\d+$/.test(r.sourceIPAddress ?? "")) keys["aws:sourceip"] = [r.sourceIPAddress];
  const tls = /^TLSv(\d\.\d)$/.exec(r.tlsDetails?.tlsVersion ?? "")?.[1];
  if (tls) {
    keys["aws:securetransport"] = ["true"];
    if (service === "s3") keys["s3:tlsversion"] = [tls];
  }
  return keys;
}

function requestTargets(r: Json, action: string | null, account: string): Target[] {
  if (action === "ec2:RunInstances") {
    const q = r.requestParameters ?? {};
    const got = r.responseElements?.instancesSet?.items?.[0] ?? {};
    const keys: Keys = {};
    const type = got.instanceType ?? q.instanceType;
    const tokens = got.metadataOptions?.httpTokens ?? q.metadataOptions?.httpTokens;
    if (type) keys["ec2:instancetype"] = [type];
    if (tokens) keys["ec2:metadatahttptokens"] = [tokens];
    const none: Keys = { "ec2:instancetype": null, "ec2:metadatahttptokens": null };
    const arn = (kind: string, owner = account) => `arn:aws:ec2:${r.awsRegion}:${owner}:${kind}/*`;
    return [{ arn: arn("instance"), keys }, ...["volume", "network-interface", "subnet", "security-group"].map((k) => ({ arn: arn(k), keys: none })), { arn: arn("image", ""), keys: none }];
  }
  const named = (Array.isArray(r.resources) ? r.resources : []).map((x: Json) => x?.ARN ?? x?.arn).filter((x: unknown): x is string => typeof x === "string");
  if (named.length) return [...new Set<string>(named)].map((arn) => ({ arn }));
  const p = r.requestParameters ?? {};
  if (r.eventSource === "s3.amazonaws.com" && p.bucketName) return [{ arn: `arn:aws:s3:::${p.bucketName}${p.key ? `/${p.key}` : ""}` }];
  if (r.eventSource === "iam.amazonaws.com" && p.userName) return [{ arn: `arn:aws:iam::${account}:user/${p.userName}` }];
  return [{ arn: null }];
}

function outcome(r: Json): Call["outcome"] {
  if (!/AccessDenied|Unauthorized/.test(r.errorCode ?? "")) return "ok"; // other errors come after authorization
  return /service control policy/i.test(r.errorMessage ?? "") ? "denied-scp" : "denied";
}

function readRecords(text: string): Json[] {
  const bad = new Error("This is not CloudTrail JSON. Use a log file with \"Records\", the output of lookup-events, or one record per line.");
  let data: Json;
  try { data = JSON.parse(text); } catch {
    const lines = text.split("\n").map((l) => l.trim()).filter(Boolean);
    if (!lines.length) throw bad;
    try { data = lines.map((l) => JSON.parse(l)); } catch { throw bad; }
  }
  if (Array.isArray(data?.Events)) return data.Events.map((e: Json) => { try { return JSON.parse(e.CloudTrailEvent); } catch { return null; } });
  if (Array.isArray(data?.Records)) return data.Records;
  if (Array.isArray(data)) return data;
  if (data?.eventSource) return [data];
  throw bad;
}

export interface TrailResult { calls: Call[]; records: number; skipped: Record<string, number>; dataEvents: Record<string, Record<string, number>>; seen: Set<string> }

export const parseTrail = (text: string, seen?: Set<string>): TrailResult => fromRecords(readRecords(text), seen);

/** seen holds "account|eventID" of records loaded before: AWS may deliver one twice, and a reader may load a file twice. */
export function fromRecords(source: Json[], before: Set<string> = new Set()): TrailResult {
  const seen = new Set(before);
  const groups = new Map<string, Call>();
  const skipped: Record<string, number> = {};
  const dataEvents: TrailResult["dataEvents"] = {};
  const skip = (why: string) => { skipped[why] = (skipped[why] ?? 0) + 1; };
  let records = 0;
  for (const r of source) {
    const account = r?.recipientAccountId ?? r?.userIdentity?.accountId;
    if (![r?.eventSource, r?.eventName, r?.awsRegion, r?.eventTime, account].every((x) => typeof x === "string") || Number.isNaN(Date.parse(r.eventTime)) || typeof r.userIdentity !== "object" || !r.userIdentity) { skip("not a CloudTrail record"); continue; }
    if (r.eventSource === "signin.amazonaws.com") { skip("sign-in event, not an IAM action"); continue; }
    if (typeof r.eventID === "string") {
      const id = `${account}|${r.eventID}`;
      if (seen.has(id)) { skip("already loaded"); continue; }
      seen.add(id);
    }
    records++;
    const { service, action } = iamAction(r.eventSource, r.eventName);
    const keys = requestKeys(r, service);
    const targets = requestTargets(r, action, account);
    const principal = keys["aws:principalarn"]?.[0] ?? (typeof r.userIdentity.type === "string" ? r.userIdentity.type : "unknown caller");
    const result = outcome(r);
    const { "aws:userid": _session, "aws:sourceip": _ip, ...stable } = keys;
    // Grouped by what a policy can see, except session id and address, which would split every call.
    const id = JSON.stringify([account, service, r.eventName, r.awsRegion, principal, result, stable, targets]);
    if (r.eventCategory === "Data") { const a = (dataEvents[account] ??= {}); a[service] = (a[service] ?? 0) + 1; }
    const known = groups.get(id);
    if (known) {
      known.count++;
      if (r.eventTime > known.lastSeen) known.lastSeen = r.eventTime;
      for (const k of ["aws:userid", "aws:sourceip"]) {
        if (keys[k]?.[0] !== known.keys[k]?.[0]) delete known.keys[k]; // differs within the group: not one known value
      }
    } else groups.set(id, { id, account, source: "log", service, action, eventName: r.eventName, region: r.awsRegion, principal, exempt: exemption(r.userIdentity, account), keys, targets, count: 1, lastSeen: r.eventTime, outcome: result, raw: r });
  }
  return { calls: [...groups.values()], records, skipped, dataEvents, seen };
}
