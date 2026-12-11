import { Attrs, BadPlan, Edits, Finding, Plan, Review, ResourceChange, Verification, deepEqual, isEmpty, isObject } from "./types";

export const PORT = 5432;
export const APP_SG = "aws_security_group.rails_app.id";
const SG_TYPES = new Set(["aws_security_group", "aws_security_group_rule", "aws_vpc_security_group_ingress_rule"]);
const WORLD = ["0.0.0.0/0", "::/0"];

function changes(plan: unknown): ResourceChange[] {
  const rcs = isObject(plan) ? plan.resource_changes : undefined;
  if (!Array.isArray(rcs)) throw new BadPlan("expected the JSON from `terraform show -json plan.out`, with a resource_changes list");
  return rcs;
}

const patientData = (attrs: Attrs): boolean => String(attrs.tags?.data_class ?? "").toLowerCase() === "phi";

function worldOnPostgres(rtype: string, a: Attrs): boolean {
  const covers = (rule: Attrs): boolean => {
    const protocol = "protocol" in rule ? rule.protocol : (rule.ip_protocol ?? "tcp");
    if (String(protocol) === "-1") return true;
    const lo = rule.from_port;
    const hi = rule.to_port ?? rule.from_port;
    return lo != null && Number(lo) <= PORT && PORT <= Number(hi ?? lo);
  };
  const world = (rule: Attrs): boolean => {
    const cidrs = [...(rule.cidr_blocks ?? []), ...(rule.ipv6_cidr_blocks ?? []), rule.cidr_ipv4, rule.cidr_ipv6];
    return cidrs.some((c) => c && WORLD.includes(c));
  };
  if (rtype === "aws_security_group") return (a.ingress ?? []).some((r: Attrs) => covers(r) && world(r));
  if (rtype === "aws_security_group_rule" && (a.type ?? "ingress") !== "ingress") return false;
  return covers(a) && world(a);
}

export function checkResource(address: string, rtype: string, actions: string[], before: Attrs, after: Attrs): Finding[] {
  const phi = patientData(after) || patientData(before);
  const out: Finding[] = [];
  const add = (rule: string, title: string, why: string, hipaa: string, fixable = true) => out.push({ rule, address, title, why, hipaa, fixable, patient_data: phi });

  if (rtype === "aws_db_instance") {
    if (actions.includes("delete")) {
      add(
        "DB-DESTROY",
        "Destroys the database",
        "Terraform would delete this database. Reverting the commit brings back an empty one. Split the change: build the new one, copy, switch, remove the old one later.",
        "164.308(a)(7)(ii)(A) data backup",
        false,
      );
      if (!actions.includes("create")) return out;
    }
    if (after.publicly_accessible) {
      add("DB-PUBLIC", "Database gets a public address", "The database can be reached from the internet; only a password stands between it and anyone.", "164.312(a)(1) access control");
    }
    if (!after.storage_encrypted) {
      const isNew = actions.length === 1 && actions[0] === "create";
      add(
        "DB-ENCRYPT",
        "Storage is not encrypted",
        "Disks and snapshots are stored in the clear." + (isNew ? "" : " An existing database cannot be encrypted in place; restore an encrypted snapshot copy instead."),
        "164.312(a)(2)(iv) encryption",
        isNew,
      );
    }
    if (!after.replicate_source_db) {
      const days = after.backup_retention_period || 0;
      if (days < 7) {
        add("DB-BACKUP", "Backups kept under 7 days", `Retention is ${days} days, so point-in-time recovery is short or off.`, "164.308(a)(7)(ii)(A) data backup");
      }
      if (!after.deletion_protection) {
        add("DB-PROTECT", "Deletion protection is off", "One wrong apply or console click can delete the database.", "164.308(a)(7)(ii)(A) data backup");
      }
    }
  }
  if (SG_TYPES.has(rtype) && !actions.includes("delete") && worldOnPostgres(rtype, after)) {
    add("NET-5432", "Postgres port open to the internet", "The firewall rule lets any address connect to port 5432.", "164.312(e)(1) transmission security");
  }
  if (rtype === "aws_db_parameter_group" && !actions.includes("delete")) {
    for (const p of after.parameter ?? []) {
      if (p.name === "rds.force_ssl" && String(p.value) !== "1") {
        add("DB-TLS", "Unencrypted connections allowed", "rds.force_ssl is off, so patient records can cross the network in plain text.", "164.312(e)(1) transmission security");
      }
    }
  }
  return out;
}

export function review(plan: unknown): Review {
  const findings: Finding[] = [];
  let checked = 0;
  for (const rc of changes(plan)) {
    try {
      const actions = [...rc.change.actions];
      if (actions.length === 1 && (actions[0] === "no-op" || actions[0] === "read")) continue;
      checked++;
      findings.push(...checkResource(rc.address, rc.type, actions, rc.change.before ?? {}, rc.change.after ?? {}));
    } catch (exc) {
      if (exc instanceof TypeError) throw new BadPlan(`malformed resource change: ${exc.message}`);
      throw exc;
    }
  }
  findings.sort((a, b) => Number(a.fixable) - Number(b.fixable) || Number(!a.patient_data) - Number(!b.patient_data) || (a.rule < b.rule ? -1 : a.rule > b.rule ? 1 : 0));
  return { verdict: findings.length ? "block" : "pass", checked, findings };
}

const toApp = (r: unknown): boolean => isObject(r) && deepEqual(r.security_groups, [APP_SG]) && isEmpty(r.cidr_blocks);

export const SAFE: Record<string, (v: any) => boolean> = {
  publicly_accessible: (v) => v === false,
  storage_encrypted: (v) => v === true,
  deletion_protection: (v) => v === true,
  backup_retention_period: (v) => typeof v === "number" && Number.isInteger(v) && v >= 7 && v <= 35,
  cidr_blocks: isEmpty,
  ipv6_cidr_blocks: isEmpty,
  cidr_ipv4: (v) => v == null,
  cidr_ipv6: (v) => v == null,
  source_security_group_id: (v) => v === APP_SG,
  referenced_security_group_id: (v) => v === APP_SG,
  ingress: (v) => Array.isArray(v) && v.every(toApp),
  parameter: (v) => Array.isArray(v) && v.every((p) => isObject(p) && (p.name !== "rds.force_ssl" || String(p.value) === "1")),
};

export function draftFix(plan: Plan): Edits {
  const byAddress = new Map(changes(plan).map((rc) => [rc.address, rc]));
  const edits: Edits = {};
  for (const f of review(plan).findings) {
    if (!f.fixable) continue;
    const rc = byAddress.get(f.address)!;
    const after = rc.change.after ?? {};
    const e = (edits[f.address] ??= {});
    if (f.rule === "DB-PUBLIC") e.publicly_accessible = false;
    else if (f.rule === "DB-ENCRYPT") e.storage_encrypted = true;
    else if (f.rule === "DB-BACKUP") e.backup_retention_period = 14;
    else if (f.rule === "DB-PROTECT") e.deletion_protection = true;
    else if (f.rule === "DB-TLS") e.parameter = after.parameter.map((p: Attrs) => (p.name === "rds.force_ssl" ? { ...p, value: "1" } : p));
    else if (rc.type === "aws_security_group") {
      e.ingress = after.ingress.map((r: Attrs) =>
        worldOnPostgres("aws_security_group", { ingress: [r] })
          ? { from_port: r.from_port, to_port: r.to_port, protocol: r.protocol ?? "tcp", security_groups: [APP_SG] }
          : r,
      );
    } else if (rc.type === "aws_security_group_rule") {
      e.cidr_blocks = null;
      e.source_security_group_id = APP_SG;
      if (!isEmpty(after.ipv6_cidr_blocks)) e.ipv6_cidr_blocks = null;
    } else {
      e.cidr_ipv4 = null;
      e.referenced_security_group_id = APP_SG;
      if (after.cidr_ipv6) e.cidr_ipv6 = null;
    }
  }
  return Object.fromEntries(Object.entries(edits).filter(([, e]) => Object.keys(e).length));
}

export function applyEdits(plan: Plan, edits: Edits): Plan {
  const patched: Plan = structuredClone(plan);
  for (const rc of changes(patched)) {
    if (Object.hasOwn(edits, rc.address)) rc.change.after = { ...(rc.change.after ?? {}), ...edits[rc.address] };
  }
  return patched;
}

export function verify(plan: Plan, edits: unknown): Verification {
  if (!isObject(edits) || !Object.keys(edits).length || !Object.values(edits).every(isObject)) {
    return { accepted: false, problems: ["The proposal is not a map of resource to changed attributes."] };
  }
  const problems: string[] = [];
  const known = new Set(changes(plan).map((rc) => rc.address));
  for (const [address, attrs] of Object.entries(edits as Edits)) {
    if (!known.has(address)) problems.push(`It edits ${address}, which is not in the plan.`);
    for (const [k, v] of Object.entries(attrs)) {
      let ok = false;
      try {
        ok = Object.hasOwn(SAFE, k) && SAFE[k](v);
      } catch {
        ok = false;
      }
      if (!ok) problems.push(`It sets ${k} on ${address} to a value the gate does not allow.`);
    }
  }
  if (problems.length) return { accepted: false, problems };
  const patched = applyEdits(plan, edits as Edits);
  const before = new Set(review(plan).findings.map((f) => `${f.rule}|${f.address}`));
  const left = review(patched).findings;
  for (const f of left) if (f.fixable) problems.push(`Still open: ${f.title.toLowerCase()} on ${f.address}.`);
  for (const f of left) if (!before.has(`${f.rule}|${f.address}`)) problems.push(`New problem: ${f.title.toLowerCase()} on ${f.address}.`);
  return { accepted: !problems.length, problems, remaining: left, plan: patched };
}
