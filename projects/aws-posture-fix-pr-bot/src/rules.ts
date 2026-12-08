import { attr, kindOf, nameOf, parseRepo, refTarget } from './hcl';
import { Files, Finding, Inventory, Resource, Severity } from './types';

export const RULES: Record<string, { title: string; severity: Severity; soc2: string }> = {
  'S3-001': { title: 'Bucket is not blocked from public access', severity: 'critical', soc2: 'CC6.1' },
  'S3-002': { title: 'Bucket has no default encryption', severity: 'medium', soc2: 'CC6.7' },
  'IAM-001': { title: 'Policy allows wildcard actions on every resource', severity: 'high', soc2: 'CC6.3' },
  'IAM-002': { title: 'Role trust policy lets any principal assume it', severity: 'critical', soc2: 'CC6.1' },
  'VPC-001': { title: 'Admin port open to the internet', severity: 'high', soc2: 'CC6.6' },
  'KMS-001': { title: 'Customer key has no automatic rotation', severity: 'medium', soc2: 'CC6.7' },
  'GD-001': { title: 'GuardDuty is not enabled', severity: 'medium', soc2: 'CC7.2' },
};

export const SEVERITY_WEIGHT: Record<Severity, number> = { critical: 10, high: 6, medium: 3, low: 1 };

export interface Statement {
  Effect?: string;
  Action?: string | string[];
  Resource?: string | string[];
  Principal?: unknown;
  Condition?: unknown;
  [k: string]: unknown;
}

export function readPolicy(text: string): { Statement: Statement[] } | null {
  try {
    const p = JSON.parse(text);
    const s = Array.isArray(p.Statement) ? p.Statement : p.Statement ? [p.Statement] : [];
    return { ...p, Statement: s };
  } catch {
    return null;
  }
}

export const asList = (v: string | string[] | undefined): string[] => (v === undefined ? [] : Array.isArray(v) ? v : [v]);

export function isBroadAction(a: string): boolean {
  return a === '*' || a.endsWith(':*');
}

const tagValue = (r: Resource, key: string): string | undefined => {
  const t = r.nested.find((n) => n.type === 'tags');
  return t?.attrs[key]?.value;
};

function mk(rule: string, r: Resource, line: number, detail: string, exception?: string): Finding {
  const d = RULES[rule];
  return { id: `${rule}:${r.address}`, rule, ...d, file: r.file, line: line + 1, address: r.address, detail, exception };
}

export function scan(files: Files, inv: Inventory): Finding[] {
  const res = parseRepo(files);
  const out: Finding[] = [];
  const refs = (kind: string) => new Set(res.filter((r) => kindOf(r) === kind).map((r) => refTarget(attr(r, 'bucket'))));

  const pab = refs('aws_s3_bucket_public_access_block');
  const sse = refs('aws_s3_bucket_server_side_encryption_configuration');
  for (const r of res.filter((x) => kindOf(x) === 'aws_s3_bucket')) {
    const pub = tagValue(r, 'public-by-design') === 'true';
    const publicAcl = attr(r, 'acl')?.startsWith('public');
    if (!pab.has(r.address) || publicAcl) {
      out.push(mk('S3-001', r, r.start, publicAcl ? `acl is ${attr(r, 'acl')}` : 'no public access block references this bucket', pub ? 'tagged public-by-design: the bucket serves a public site, so the bot will not close it' : undefined));
    }
    if (!sse.has(r.address)) out.push(mk('S3-002', r, r.start, 'no server-side encryption configuration references this bucket'));
  }

  for (const r of res.filter((x) => ['aws_iam_policy', 'aws_iam_role_policy'].includes(kindOf(x)))) {
    const p = readPolicy(r.heredocs.policy?.text ?? '');
    if (!p) continue;
    const bad = p.Statement.some((s) => s.Effect === 'Allow' && asList(s.Action).some(isBroadAction) && asList(s.Resource).includes('*'));
    if (!bad) continue;
    const role = nameOf(res.find((x) => x.address === refTarget(attr(r, 'role')) ) ?? r);
    const use = inv.usage[role];
    out.push(mk('IAM-001', r, r.heredocs.policy.start, `wildcard action on resource "*" (attached to ${role})`, use ? undefined : `no usage evidence for ${role} in the last 90 days: the bot will not guess a least-privilege set`));
  }

  for (const r of res.filter((x) => kindOf(x) === 'aws_iam_role')) {
    const p = readPolicy(r.heredocs.assume_role_policy?.text ?? '');
    if (!p) continue;
    const open = p.Statement.some((s) => {
      const pr = s.Principal as { AWS?: string | string[] } | string | undefined;
      const any = pr === '*' || (typeof pr === 'object' && pr !== null && asList(pr.AWS).includes('*'));
      return s.Effect === 'Allow' && any && !s.Condition;
    });
    if (open) out.push(mk('IAM-002', r, r.heredocs.assume_role_policy.start, 'Principal is "*" with no condition', inv.trustedAccounts[nameOf(r)] ? undefined : `no known partner account for ${nameOf(r)}`));
  }

  for (const r of res.filter((x) => kindOf(x) === 'aws_security_group')) {
    for (const ing of r.nested.filter((n) => n.type === 'ingress')) {
      const from = Number(attr(ing, 'from_port'));
      const to = Number(attr(ing, 'to_port'));
      const open = (attr(ing, 'cidr_blocks') ?? '').includes('"0.0.0.0/0"');
      const port = [22, 3389].find((p) => p >= from && p <= to);
      if (open && port) out.push(mk('VPC-001', r, ing.start, `port ${port} reachable from 0.0.0.0/0`));
    }
  }

  for (const r of res.filter((x) => kindOf(x) === 'aws_kms_key')) {
    if (attr(r, 'enable_key_rotation') !== 'true') out.push(mk('KMS-001', r, r.start, 'enable_key_rotation is not true'));
  }

  if (!res.some((r) => kindOf(r) === 'aws_guardduty_detector')) {
    const anchor = res.find((r) => kindOf(r) === 'aws_s3_bucket') ?? res[0];
    if (anchor) out.push({ id: 'GD-001:account', rule: 'GD-001', ...RULES['GD-001'], file: anchor.file, line: 1, address: 'account', detail: 'no aws_guardduty_detector in the repo' });
  }
  return out;
}

export function score(findings: Finding[]): number {
  return Math.max(0, 100 - findings.reduce((n, f) => n + SEVERITY_WEIGHT[f.severity], 0));
}
