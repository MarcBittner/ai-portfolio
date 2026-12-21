import { requiredBump, rank } from "./semver";
import { BASE } from "./spec";
import { Bump, Change, Finding } from "./types";

export function policyFindings(c: Change): Finding[] {
  const out: Finding[] = [];
  const i = c.spec.inputs;
  if (!i.public_access) out.push({ rule: "SEC-PUBLIC", message: "public_access input removed; stores can no longer be forced private", fixable: true });
  else if (i.public_access.default !== false) out.push({ rule: "SEC-PUBLIC", message: "public_access defaults to true; new stores would be reachable from the internet", fixable: true });
  if (!i.encryption || i.encryption.default !== true) out.push({ rule: "SEC-ENCRYPT", message: "encryption must exist and default to true", fixable: true });
  if (!i.tags) out.push({ rule: "TAGS", message: "tags input removed; cost and owner tags can no longer be enforced", fixable: true });
  const gaps = Object.entries(i).filter(([, v]) => !v.aws || !v.azure).map(([n, v]) => `${n} (${!v.aws ? "aws" : "azure"} missing)`);
  if (gaps.length) out.push({ rule: "PARITY", message: `inputs without both clouds: ${gaps.join(", ")}`, fixable: true });
  return out;
}

export function compatFindings(c: Change): Finding[] {
  const req = requiredBump(BASE, c.spec);
  if (rank(c.declaredBump) >= rank(req.bump)) return [];
  return [{
    rule: "SEMVER",
    message: `declared ${c.declaredBump} but the interface change needs ${req.bump} (${req.reasons.join("; ")})`,
    fixable: true,
  }];
}

export const requiredFor = (c: Change): Bump => requiredBump(BASE, c.spec).bump;
