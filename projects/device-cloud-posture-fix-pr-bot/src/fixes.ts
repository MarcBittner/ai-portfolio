import { attr, kindOf, nameOf, parseRepo, refTarget } from './hcl';
import { asList, isBroadAction, readPolicy, Statement } from './rules';
import { Files, Finding, Fix, Inventory, Resource } from './types';

function find(files: Files, f: Finding): Resource | undefined {
  return parseRepo(files).find((r) => r.address === f.address && r.file === f.file);
}

function replaceLines(text: string, from: number, to: number, repl: string[]): string {
  const lines = text.split('\n');
  lines.splice(from, to - from, ...repl);
  return lines.join('\n');
}

function insertAfter(text: string, line: number, add: string[]): string {
  const lines = text.split('\n');
  lines.splice(line + 1, 0, ...add);
  return lines.join('\n');
}

const appendBlock = (text: string, block: string[]) => text.replace(/\n*$/, '\n\n') + block.join('\n') + '\n';

export function jsonLines(v: unknown): string[] {
  return JSON.stringify(v, null, 2).split('\n');
}

export function leastPrivilegeStatement(actions: string[], resources: string[]): Statement {
  return { Sid: 'LeastPrivilegeFromObservedUsage', Effect: 'Allow', Action: [...new Set(actions)].sort(), Resource: [...new Set(resources)].sort() };
}

export function iamFix(files: Files, f: Finding, inv: Inventory, actions?: string[], resources?: string[]): Fix | null {
  const r = find(files, f);
  const hd = r?.heredocs.policy;
  const p = hd && readPolicy(hd.text);
  if (!r || !hd || !p) return null;
  const role = nameOf(parseRepo(files).find((x) => x.address === refTarget(attr(r, 'role'))) ?? r);
  const use = inv.usage[role];
  const acts = actions ?? use?.actions;
  const ress = resources ?? use?.resources;
  if (!acts || !ress) return null;
  const rewritten = p.Statement.map((s) => (s.Effect === 'Allow' && asList(s.Action).some(isBroadAction) && asList(s.Resource).includes('*') ? leastPrivilegeStatement(acts, ress) : s));
  const next = { ...p, Statement: rewritten };
  return {
    files: { ...files, [f.file]: replaceLines(files[f.file], hd.start, hd.end, jsonLines(next)) },
    summary: `Replace the wildcard statement with the ${acts.length} actions ${role} actually called in the last 90 days.`,
  };
}

export function applyFix(files: Files, f: Finding, inv: Inventory): Fix | null {
  if (f.exception) return null;
  const r = find(files, f);
  const text = files[f.file];
  if (f.rule === 'GD-001') {
    const file = 'guardduty.tf';
    return {
      files: { ...files, [file]: ['resource "aws_guardduty_detector" "main" {', '  enable = true', '}', ''].join('\n') },
      summary: 'Add a GuardDuty detector for the account.',
    };
  }
  if (!r) return null;
  switch (f.rule) {
    case 'S3-001': {
      const next = r.attrs.acl ? replaceLines(text, r.attrs.acl.line, r.attrs.acl.line + 1, ['  acl    = "private"']) : text;
      const name = r.labels[1];
      const hasPab = parseRepo(files).some((x) => kindOf(x) === 'aws_s3_bucket_public_access_block' && refTarget(attr(x, 'bucket')) === r.address);
      if (hasPab) return { files: { ...files, [f.file]: next }, summary: `Make ${name} private.` };
      return {
        files: {
          ...files,
          [f.file]: appendBlock(next, [
            `resource "aws_s3_bucket_public_access_block" "${name}" {`,
            `  bucket                  = aws_s3_bucket.${name}.id`,
            '  block_public_acls       = true',
            '  block_public_policy     = true',
            '  ignore_public_acls      = true',
            '  restrict_public_buckets = true',
            '}',
          ]),
        },
        summary: `Make ${name} private and add a public access block with all four settings on.`,
      };
    }
    case 'S3-002': {
      const name = r.labels[1];
      const key = parseRepo(files).find((x) => kindOf(x) === 'aws_kms_key');
      const rule = key
        ? ['  rule {', '    apply_server_side_encryption_by_default {', '      sse_algorithm     = "aws:kms"', `      kms_master_key_id = aws_kms_key.${key.labels[1]}.arn`, '    }', '    bucket_key_enabled = true', '  }']
        : ['  rule {', '    apply_server_side_encryption_by_default {', '      sse_algorithm = "AES256"', '    }', '  }'];
      return {
        files: { ...files, [f.file]: appendBlock(text, [`resource "aws_s3_bucket_server_side_encryption_configuration" "${name}" {`, `  bucket = aws_s3_bucket.${name}.id`, ...rule, '}']) },
        summary: key ? `Encrypt ${name} by default with the account's KMS key.` : `Encrypt ${name} by default (AES256; no KMS key in this repo).`,
      };
    }
    case 'IAM-001':
      return iamFix(files, f, inv);
    case 'IAM-002': {
      const hd = r.heredocs.assume_role_policy;
      const p = readPolicy(hd.text);
      const acct = inv.trustedAccounts[nameOf(r)];
      if (!p || !acct) return null;
      const stmts = p.Statement.map((s) => ({
        ...s,
        Principal: { AWS: `arn:aws:iam::${acct}:root` },
        Condition: { StringEquals: { 'sts:ExternalId': '${var.partner_external_id}' } },
      }));
      let next = replaceLines(text, hd.start, hd.end, jsonLines({ ...p, Statement: stmts }));
      if (!parseRepo(files).some((x) => x.type === 'variable' && x.labels[0] === 'partner_external_id')) {
        next = appendBlock(next, ['variable "partner_external_id" {', '  type      = string', '  sensitive = true', '}']);
      }
      return { files: { ...files, [f.file]: next }, summary: `Trust only account ${acct} and require an external id.` };
    }
    case 'VPC-001': {
      const ing = r.nested.find((n) => n.type === 'ingress' && n.start + 1 === f.line);
      const cidr = ing?.attrs.cidr_blocks;
      if (!ing || !cidr) return null;
      return {
        files: { ...files, [f.file]: replaceLines(text, cidr.line, cidr.line + 1, [`    cidr_blocks = ["${inv.adminCidr}"]`]) },
        summary: `Limit the admin port to the internal range ${inv.adminCidr}.`,
      };
    }
    case 'KMS-001': {
      const a = r.attrs.enable_key_rotation;
      const line = '  enable_key_rotation     = true';
      return {
        files: { ...files, [f.file]: a ? replaceLines(text, a.line, a.line + 1, [line]) : insertAfter(text, r.start, [line]) },
        summary: 'Turn on automatic yearly key rotation.',
      };
    }
  }
  return null;
}
