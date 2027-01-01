import type { Policy, Principal } from "./iam";

export const FILE_NAMES = [
  "instances.json", "security-groups.json", "load-balancers.json", "databases.json", "iam.json",
  "credential-report.csv", "scan.csv", "customer-data.csv", "tickets.csv",
] as const;
export type FileName = (typeof FILE_NAMES)[number];
export type Files = Record<FileName, string>;

export class InputError extends Error {
  constructor(public file: FileName, message: string) { super(message); }
}

export interface Rule { protocol: string; from: number; to: number; v4: string[]; v6: string[]; groups: string[] }
export interface Host { id: string; name: string; region: string; ip: string; publicV4: boolean; v6: boolean; groups: string[]; profile?: string }
export interface Balancer { name: string; internet: boolean; v6: boolean; groups: string[] }
export interface Database { arn: string; port: number; open: boolean; groups: string[]; secret?: string }
export interface Role extends Principal { trust?: { Statement?: unknown }; profiles: string[] }
export interface Finding { id: string; host: string; port: number | null; score: number; control: boolean; title: string; scannedAt: string }
export interface Store { name: string; arn: string; customers: Record<string, number> }
export type Kind = "patch" | "close-port" | "detach-policy" | "require-mfa";
export interface Ticket {
  id: string; title: string; kind: Kind; targets: string[]; team: string; owner: string;
  hours: number; score: number; due: string; status: "open" | "done"; doneAt: string;
}
export interface World {
  account: string; partition: string;
  hosts: Host[]; rules: Map<string, Rule[]>; balancers: Balancer[]; databases: Database[];
  roles: Role[]; users: (Principal & { noMfa: boolean })[];
  findings: Finding[]; scanned: Map<string, string>; stores: Store[]; tickets: Ticket[];
  notes: string[];
}

type Json = Record<string, any>; // eslint-disable-line @typescript-eslint/no-explicit-any

const MAX_SIZE = 2_000_000;
const DATE = /^\d{4}-\d{2}-\d{2}/;
const KINDS: Kind[] = ["patch", "close-port", "detach-policy", "require-mfa"];

function json(files: Files, file: FileName, key: string): Json[] {
  const text = files[file];
  if (text.length > MAX_SIZE) throw new InputError(file, "This file is over 2 MB. Cut it down to one account and region.");
  let v: Json;
  try { v = JSON.parse(text); } catch (e) {
    throw new InputError(file, `This is not valid JSON. ${(e as Error).message}`);
  }
  if (!v || !Array.isArray(v[key])) throw new InputError(file, `The list "${key}" is missing. Paste the whole output of the command.`);
  const bad = (v[key] as unknown[]).findIndex((x) => !x || typeof x !== "object" || Array.isArray(x));
  if (bad >= 0) throw new InputError(file, `Entry ${bad + 1} of "${key}" is not an object.`);
  return v[key];
}

const entries = (v: unknown): Json[] => (Array.isArray(v) ? v.filter((x) => x && typeof x === "object") : []);
const need = (file: FileName, what: string, v: unknown): string => {
  if (typeof v !== "string" || !v) throw new InputError(file, `An entry has no "${what}".`);
  return v;
};

export function csv(text: string): string[][] {
  const rows: string[][] = [];
  let row: string[] = [], cell = "", quoted = false;
  const src = text.replace(/^\uFEFF/, "").replace(/\r\n?/g, "\n");
  for (let i = 0; i < src.length; i++) {
    const c = src[i];
    if (quoted) {
      if (c === '"' && src[i + 1] === '"') { cell += '"'; i++; } else if (c === '"') quoted = false; else cell += c;
    } else if (c === '"') quoted = true;
    else if (c === ",") { row.push(cell.trim()); cell = ""; }
    else if (c === "\n") { row.push(cell.trim()); rows.push(row); row = []; cell = ""; }
    else cell += c;
  }
  if (cell || row.length) { row.push(cell.trim()); rows.push(row); }
  return rows.filter((r) => r.some((x) => x));
}
export const toCsv = (rows: string[][]) =>
  rows.map((r) => r.map((c) => (/[",\n]/.test(c) ? `"${c.replaceAll('"', '""')}"` : c)).join(",")).join("\n") + "\n";

export function table(files: Files, file: FileName, columns: string[]): { line: number; get: (c: string) => string }[] {
  if (files[file].length > MAX_SIZE) throw new InputError(file, "This file is over 2 MB.");
  const [head = [], ...rows] = csv(files[file]);
  const missing = columns.filter((c) => !head.includes(c));
  if (missing.length) throw new InputError(file, `The first line must name the columns. Missing: ${missing.join(", ")}.`);
  return rows.map((r, i) => ({ line: i + 2, get: (c) => r[head.indexOf(c)] ?? "" }));
}

const number = (file: FileName, line: number, what: string, v: string, max: number) => {
  const n = v === "" ? NaN : Number(v);
  if (!Number.isFinite(n) || n < 0 || n > max) throw new InputError(file, `Row ${line}: ${what} must be a number from 0 to ${max}, not "${v.slice(0, 40)}".`);
  return n;
};

const document = (d: unknown, file: FileName): { Statement?: unknown } => {
  if (typeof d !== "string") return (d ?? {}) as { Statement?: unknown };
  // The raw API returns policy documents URL-encoded; the command line tool decodes them.
  try { return JSON.parse(d.trim().startsWith("{") ? d : decodeURIComponent(d)); } catch { throw new InputError(file, "A policy document cannot be read."); }
};

export function parseFiles(files: Files): World {
  const notes: string[] = [];
  const hosts: Host[] = [];
  let account = "";
  for (const r of json(files, "instances.json", "Reservations")) {
    account ||= r.OwnerId ?? "";
    for (const i of entries(r.Instances)) {
      if (["terminated", "shutting-down"].includes(i.State?.Name)) continue;
      const id = need("instances.json", "InstanceId", i.InstanceId);
      const nics = entries(i.NetworkInterfaces);
      const groups = [...entries(i.SecurityGroups), ...nics.flatMap((n) => entries(n.Groups))].map((g) => String(g.GroupId));
      hosts.push({
        id, groups: [...new Set(groups)], ip: i.PrivateIpAddress ?? "", publicV4: !!i.PublicIpAddress,
        name: entries(i.Tags).find((t) => t.Key === "Name")?.Value || id,
        region: String(i.Placement?.AvailabilityZone ?? "").replace(/[a-z]$/, ""),
        v6: nics.some((n) => entries(n.Ipv6Addresses).length > 0), profile: i.IamInstanceProfile?.Arn,
      });
    }
  }
  const twice = hosts.find((h, i) => hosts.findIndex((x) => x.name === h.name) !== i);
  if (twice) hosts.forEach((h) => { if (hosts.some((x) => x !== h && x.name === h.name)) h.name = `${h.name} (${h.id})`; });

  const rules = new Map<string, Rule[]>();
  for (const g of json(files, "security-groups.json", "SecurityGroups")) {
    rules.set(need("security-groups.json", "GroupId", g.GroupId), entries(g.IpPermissions).map((p) => {
      if (entries(p.PrefixListIds).length) notes.push(`${g.GroupId} admits a prefix list. What is in that list is not in the files, so it is not judged.`);
      const any = String(p.IpProtocol) === "-1" || p.FromPort === undefined;
      return {
        protocol: String(p.IpProtocol), from: any ? 0 : Number(p.FromPort), to: any ? 65535 : Number(p.ToPort),
        v4: entries(p.IpRanges).map((x) => String(x.CidrIp)), v6: entries(p.Ipv6Ranges).map((x) => String(x.CidrIpv6)),
        groups: entries(p.UserIdGroupPairs).map((x) => String(x.GroupId)),
      };
    }).filter((r) => ["tcp", "6", "-1"].includes(r.protocol)));
  }

  const balancers = json(files, "load-balancers.json", "LoadBalancers").map((b) => ({
    name: need("load-balancers.json", "LoadBalancerName", b.LoadBalancerName), internet: b.Scheme === "internet-facing",
    v6: String(b.IpAddressType ?? "").startsWith("dualstack"), groups: Array.isArray(b.SecurityGroups) ? b.SecurityGroups.map(String) : [],
  }));
  const databases = json(files, "databases.json", "DBInstances").map((d) => ({
    arn: need("databases.json", "DBInstanceArn", d.DBInstanceArn), port: Number(d.Endpoint?.Port ?? d.DbInstancePort ?? 0),
    open: d.PubliclyAccessible === true, groups: entries(d.VpcSecurityGroups).map((g) => String(g.VpcSecurityGroupId)),
    secret: d.MasterUserSecret?.SecretArn as string | undefined,
  }));

  const IAM: FileName = "iam.json";
  const documents = new Map<string, { Statement?: unknown }>();
  for (const p of json(files, IAM, "Policies")) {
    const v = entries(p.PolicyVersionList).find((x) => x.IsDefaultVersion);
    if (v) documents.set(String(p.Arn), document(v.Document, IAM));
  }
  const policies = (owner: string, x: Json, inline: string): Policy[] => [
    ...entries(x[inline]).map((p) => ({ item: `${owner}/${p.PolicyName}`, document: document(p.PolicyDocument, IAM) })),
    ...entries(x.AttachedManagedPolicies).map((p) => {
      const d = documents.get(String(p.PolicyArn));
      if (!d) notes.push(`The text of ${p.PolicyName}, attached to ${owner}, is not in iam.json. What it allows is not judged.`);
      return { item: `${owner}/${p.PolicyName}`, document: d ?? {} };
    }),
  ];
  const boundary = (owner: string, x: Json): Policy | undefined => {
    const arn = x.PermissionsBoundary?.PermissionsBoundaryArn;
    if (!arn) return undefined;
    const d = documents.get(String(arn));
    if (!d) notes.push(`The boundary of ${owner} is not in iam.json. It is taken as stopping nothing.`);
    return d ? { item: `${owner} boundary`, document: d } : undefined;
  };
  const roles: Role[] = json(files, IAM, "RoleDetailList").map((r) => {
    const name = need(IAM, "RoleName", r.RoleName), key = `role/${name}`;
    return {
      key, kind: "role", name, arn: need(IAM, "Arn", r.Arn), policies: policies(key, r, "RolePolicyList"), boundary: boundary(key, r),
      trust: document(r.AssumeRolePolicyDocument, IAM), profiles: entries(r.InstanceProfileList).map((p) => String(p.Arn)),
    };
  });
  const groups = new Map(json(files, IAM, "GroupDetailList").map((g) => [String(g.GroupName), policies(`group/${g.GroupName}`, g, "GroupPolicyList")]));
  const report = new Map(table(files, "credential-report.csv", ["user", "password_enabled", "mfa_active"]).map((r) => [r.get("user"), r]));
  const users = json(files, IAM, "UserDetailList").map((u) => {
    const name = need(IAM, "UserName", u.UserName), key = `user/${name}`;
    const row = report.get(name);
    if (!row) notes.push(`The account ${name} is not in credential-report.csv, so its sign-in is not judged.`);
    return {
      key, kind: "user" as const, name, arn: need(IAM, "Arn", u.Arn), boundary: boundary(key, u),
      policies: [...policies(key, u, "UserPolicyList"), ...(Array.isArray(u.GroupList) ? u.GroupList : []).flatMap((g: unknown) => groups.get(String(g)) ?? [])],
      noMfa: row?.get("password_enabled").toLowerCase() === "true" && row.get("mfa_active").toLowerCase() !== "true",
    };
  });

  const SCAN: FileName = "scan.csv";
  const findings: Finding[] = [];
  const scanned = new Map<string, string>();
  for (const r of table(files, SCAN, ["host", "scanned_at", "finding", "port", "score", "gives_control", "title"])) {
    const at = r.get("scanned_at");
    if (!DATE.test(at)) throw new InputError(SCAN, `Row ${r.line}: scanned_at must be a date such as 2027-01-10.`);
    const host = hosts.find((h) => h.id === r.get("host") || h.name === r.get("host"));
    if (!host) { notes.push(`The scan names ${r.get("host") || "a row without a host"}, which is not in instances.json. It is left out.`); continue; }
    if (at > (scanned.get(host.id) ?? "")) scanned.set(host.id, at);
    if (!r.get("finding")) continue;
    findings.push({
      id: r.get("finding"), host: host.id, title: r.get("title") || r.get("finding"), scannedAt: at,
      port: r.get("port") === "" ? null : number(SCAN, r.line, "port", r.get("port"), 65535),
      score: number(SCAN, r.line, "score", r.get("score"), 10), control: r.get("gives_control").toLowerCase() === "yes",
    });
  }
  for (const h of hosts) if (!scanned.has(h.id)) notes.push(`${h.name} is not in scan.csv. Nobody has looked at it, so it is not judged.`);

  const DATA: FileName = "customer-data.csv";
  const sizes = new Map<string, number>();
  const stores = table(files, DATA, ["name", "arn", "customers"]).map((r) => {
    const customers: Record<string, number> = {};
    for (const part of r.get("customers").split(";").filter((x) => x.trim())) {
      const cut = part.lastIndexOf(":");
      const group = part.slice(0, cut).trim();
      if (cut < 1 || !group) throw new InputError(DATA, `Row ${r.line}: write customers as group:number, for example Car makers:58.`);
      const n = number(DATA, r.line, `the number of ${group}`, part.slice(cut + 1).trim(), 1e9);
      if (sizes.has(group) && sizes.get(group) !== n) throw new InputError(DATA, `Row ${r.line}: ${group} has ${n} customers here and ${sizes.get(group)} above. One group needs one number.`);
      sizes.set(group, n);
      customers[group] = n;
    }
    const arn = r.get("arn").replace(/\/\*$/, "");
    if (!r.get("name") || !arn) throw new InputError(DATA, `Row ${r.line}: name and arn are both needed.`);
    if (!/^arn:[\w-]+:s3:::./.test(arn) && !databases.some((d) => d.arn === arn)) notes.push(`${r.get("name")} is neither an S3 bucket nor a database in databases.json. No route to it is searched.`);
    return { name: r.get("name"), arn, customers };
  });
  if (!stores.length) throw new InputError(DATA, "Name at least one place where customer data is kept.");
  if (new Set(stores.map((s) => s.name)).size !== stores.length) throw new InputError(DATA, "Two rows have the same name.");

  const TICKETS: FileName = "tickets.csv";
  const tickets = table(files, TICKETS, ["ticket", "title", "kind", "target", "team", "owner", "hours", "score", "due", "status", "done_at"]).map((r): Ticket => {
    const id = r.get("ticket");
    const fail = (m: string): never => { throw new InputError(TICKETS, `Row ${r.line}: ${m}`); };
    if (!id) fail("the ticket number is missing.");
    if (!KINDS.includes(r.get("kind") as Kind)) fail(`kind must be one of ${KINDS.join(", ")}.`);
    if (!DATE.test(r.get("due"))) fail("due must be a date such as 2027-01-15.");
    if (!["open", "done"].includes(r.get("status"))) fail("status must be open or done.");
    if (r.get("status") === "done" && !DATE.test(r.get("done_at"))) fail("a done ticket needs the date in done_at.");
    if (!r.get("team")) fail("the team is missing.");
    return {
      id, title: r.get("title") || id, kind: r.get("kind") as Kind, targets: r.get("target").split(";").map((x) => x.trim()).filter(Boolean),
      team: r.get("team"), owner: r.get("owner") || r.get("team"), hours: number(TICKETS, r.line, "hours", r.get("hours"), 1000),
      score: number(TICKETS, r.line, "score", r.get("score"), 10), due: r.get("due").slice(0, 10), status: r.get("status") as Ticket["status"], doneAt: r.get("done_at"),
    };
  });
  const dup = tickets.find((t, i) => tickets.findIndex((x) => x.id === t.id) !== i);
  if (dup) throw new InputError(TICKETS, `${dup.id} is there twice.`);

  const first = roles[0]?.arn ?? users[0]?.arn ?? "";
  const world: World = {
    account: account || first.split(":")[4] || "", partition: first.split(":")[1] || "aws",
    hosts, rules, balancers, databases, roles, users, findings, scanned, stores, tickets, notes: [],
  };
  for (const t of tickets) for (const x of t.targets.length ? t.targets : [""]) {
    if (t.status === "open" && !targetExists(world, t.kind, x)) notes.push(`${t.id} points at "${x}", which is not in the files. It can change nothing.`);
  }
  world.notes = [...new Set(notes)];
  return world;
}

function targetExists(w: World, kind: Kind, target: string): boolean {
  if (kind === "patch") return w.findings.some((f) => f.id === target);
  if (kind === "require-mfa") return w.users.some((u) => u.name === target);
  if (kind === "close-port") return w.rules.has(target.slice(0, target.lastIndexOf(":"))) && /:\d+$/.test(target);
  return [...w.roles, ...w.users].some((p) => p.policies.some((x) => x.item === target));
}
