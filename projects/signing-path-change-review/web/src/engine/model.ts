import { glob } from "./glob";
import { arr, obj, str, type Obj } from "./input";
import type { Check, Resource, Rule } from "./types";

export const ACCOUNT = "111122223333";
export const roleArn = (name: string) => `arn:aws:iam::${ACCOUNT}:role/${name}`;
export const userArn = (name: string) => `arn:aws:iam::${ACCOUNT}:user/${name}`;
export const keyArn = (name: string) => `arn:aws:kms:us-east-1:${ACCOUNT}:key/${name}`;
const ROOT = `arn:aws:iam::${ACCOUNT}:root`;

export interface Statement {
  allow: boolean;
  actions: string[];
  resources: string[];
  aws: string[];
  federated: string[];
  services: string[];
  condition: Obj;
  from: string;
}

export interface Role { name: string; id: string; trust: Statement[]; identity: Statement[] }
export interface Key { name: string; id: string; movesFunds: boolean; policy: Statement[] }
export interface Binding { id: string; ns: string; roleKey: string; subjects: Obj[] }
export interface Workload { id: string; kind: string; ns: string; name: string; sa: string }
export interface Repo { name: string; id: string; writers: string[]; admins: string[]; bypass: string[]; approvals: number; enforceAdmins: boolean }
export interface Project { id: string; destinations: string[]; sourceRepos: string[]; clusterRbac: boolean }
export interface App { id: string; name: string; project: string; repo: string; ns: string; automated: boolean }
export interface Note { from: string; text: string }

export interface Model {
  roles: Map<string, Role>;
  keys: Map<string, Key>;
  serviceAccounts: Set<string>;
  workloads: Workload[];
  rbac: Map<string, { id: string; rules: Obj[] }>;
  bindings: Binding[];
  teams: Map<string, string[]>;
  repos: Map<string, Repo>;
  projects: Map<string, Project>;
  apps: App[];
  rules: Rule[];
  logs: Set<string>;
  checks: Check[];
  namespaces: Set<string>;
  notes: Note[];
}

export const repoName = (url: string) => url.replace(/^.*github\.com[/:]/, "").replace(/\.git$/, "");

function statements(policy: unknown, from: string, note: (text: string) => void): Statement[] {
  let doc = policy;
  if (typeof doc === "string") {
    try {
      doc = JSON.parse(doc);
    } catch {
      note("a policy that is not valid JSON");
      return [];
    }
  }
  const out: Statement[] = [];
  for (const raw of arr(obj(doc).Statement)) {
    const s = obj(raw);
    const odd = ["NotAction", "NotResource", "NotPrincipal"].find((k) => k in s);
    if (odd) {
      note(`a statement with ${odd}`);
      continue;
    }
    const principal = typeof s.Principal === "string" ? { AWS: s.Principal } : obj(s.Principal);
    out.push({
      allow: s.Effect === "Allow",
      actions: arr(s.Action).map(str),
      resources: arr(s.Resource).map(str),
      aws: arr(principal.AWS).map(str).map((p) => (p === ACCOUNT ? ROOT : p)),
      federated: arr(principal.Federated).map(str),
      services: arr(principal.Service).map(str),
      condition: obj(s.Condition),
      from,
    });
  }
  return out;
}

export interface Context { sub?: string; principalArn?: string }

/**
 * A condition this cannot evaluate never narrows an Allow and never enforces a Deny,
 * so a misunderstood condition can only make the answer stricter.
 */
export function holds(s: Statement, ctx: Context, note?: (n: Note) => void): boolean {
  for (const [op, pairs] of Object.entries(s.condition)) {
    for (const [key, raw] of Object.entries(obj(pairs))) {
      const values = arr(raw).map(str);
      const negated = op.includes("Not");
      const known = /^(String|Arn)(Not)?(Equals|Like)$/.test(op);
      const actual = key.endsWith(":sub") ? ctx.sub : key === "aws:PrincipalArn" ? ctx.principalArn : undefined;
      if (key.endsWith(":aud") && known && !negated) continue;
      if (!known || actual === undefined) {
        note?.({ from: s.from, text: `condition ${op} on ${key} is not evaluated` });
        if (!s.allow) return false;
        continue;
      }
      const hit = values.some((v) => (op.endsWith("Like") ? glob(v, actual) : v === actual));
      if (hit === negated) return false;
    }
  }
  return true;
}

export const actionMatches = (s: Statement, action: string) => s.actions.some((a) => glob(a.toLowerCase(), action.toLowerCase()));
const resourceMatches = (s: Statement, arn: string) => s.resources.some((r) => glob(r, arn));

export function identityAllows(model: Model, role: Role, action: string, arn: string): Statement | undefined {
  const ctx = { principalArn: roleArn(role.name) };
  const note = (n: Note) => model.notes.push(n);
  const hits = role.identity.filter((s) => actionMatches(s, action) && resourceMatches(s, arn) && holds(s, ctx, note));
  return hits.some((s) => !s.allow) ? undefined : hits.find((s) => s.allow);
}

const namesPrincipal = (s: Statement, arn: string) => s.aws.includes("*") || s.aws.includes(arn);

/** AWS key authorisation: an explicit deny wins, then the key policy names you or delegates to IAM. */
export function keyAllows(model: Model, key: Key, principal: string, role: Role | undefined, action: string): string[] | undefined {
  const arn = keyArn(key.name);
  const note = (n: Note) => model.notes.push(n);
  const on = key.policy.filter((s) => actionMatches(s, action) && holds(s, { principalArn: principal }, note));
  if (on.some((s) => !s.allow && (namesPrincipal(s, principal) || s.aws.includes(ROOT)))) return undefined;
  if (role?.identity.some((s) => !s.allow && actionMatches(s, action) && resourceMatches(s, arn) && holds(s, { principalArn: principal }, note))) return undefined;
  if (on.some((s) => s.allow && namesPrincipal(s, principal))) return [key.id];
  const own = role && identityAllows(model, role, action, arn);
  if (own && on.some((s) => s.allow && s.aws.includes(ROOT))) return [own.from, key.id];
  return undefined;
}

// Escalations AWS allows that the route search does not walk. Naming one stops an approval.
const NOT_FOLLOWED = ["iam:passrole", "iam:createpolicyversion", "iam:createaccesskey", "iam:addusertogroup", "lambda:updatefunctioncode", "eks:createaccessentry", "ssm:sendcommand"];

const WORKLOAD_RULE = {
  resources: ["pods", "pods/exec", "deployments", "statefulsets", "daemonsets", "replicasets", "jobs", "cronjobs", "secrets"],
  verbs: ["create", "get", "patch", "update"],
};
const BUILT_IN: Record<string, Obj[]> = {
  "cluster-admin": [{ resources: ["*"], verbs: ["*"] }],
  admin: [WORKLOAD_RULE],
  edit: [WORKLOAD_RULE],
  view: [],
};

/** Grants that point outside what is in front of us, where "no route" would only mean "did not look". */
function blindSpots(m: Model) {
  const add = (from: string, text: string) => m.notes.push({ from, text });
  const people = new Set([...m.teams.values()].flat());
  for (const b of m.bindings) {
    const name = b.id.split("/").pop();
    if (!m.rbac.has(b.roleKey)) add(b.id, `Binding ${name} names the role "${b.roleKey.split("/")[1]}", which is not in the estate`);
    for (const s of b.subjects) {
      const who = str(s.name);
      if (s.kind === "Group" && !who.startsWith("system:") && !m.teams.has(who)) add(b.id, `Binding ${name} grants to the group "${who}", whose members are not known`);
      if (s.kind === "User" && !who.startsWith("system:") && !people.has(who)) add(b.id, `Binding ${name} grants to the user "${who}", who is not in any team`);
    }
  }
  for (const role of m.roles.values()) {
    for (const s of role.trust.filter((t) => t.allow)) {
      for (const p of s.aws)
        if (p !== "*" && p !== ROOT && !p.startsWith(`arn:aws:iam::${ACCOUNT}:role/`) && !p.startsWith(`arn:aws:iam::${ACCOUNT}:user/`))
          add(s.from, `${role.name} trusts ${p}, which is outside what is reviewed`);
      for (const service of s.services) add(s.from, `${role.name} trusts the AWS service ${service}, and what controls that service is not followed`);
    }
    for (const s of role.identity.filter((t) => t.allow)) {
      for (const a of s.actions) if (NOT_FOLLOWED.includes(a.toLowerCase())) add(s.from, `${role.name} is given ${a}, an escalation that is not followed`);
      if (!["kms:Sign", "kms:PutKeyPolicy", "kms:CreateGrant"].some((a) => actionMatches(s, a))) continue;
      for (const r of s.resources)
        if (r.startsWith("arn:aws:kms:") && !r.includes("*") && ![...m.keys.keys()].some((k) => keyArn(k) === r))
          add(s.from, `${role.name} may sign with ${r}, a key that is not in the estate`);
    }
  }
  for (const app of m.apps)
    if (app.automated && !m.repos.has(app.repo)) add(app.id, `${app.name} syncs from ${app.repo}, whose review rules are not known`);
}

export function build(items: Resource[]): Model {
  const m: Model = {
    roles: new Map(), keys: new Map(), serviceAccounts: new Set(), workloads: [], rbac: new Map(), bindings: [],
    teams: new Map(), repos: new Map(), projects: new Map(), apps: [], rules: [], logs: new Set(), checks: [],
    namespaces: new Set(), notes: [],
  };
  for (const [name, rules] of Object.entries(BUILT_IN)) m.rbac.set(`/${name}`, { id: `built-in/${name}`, rules });
  const policies = new Map<string, unknown>();
  const later: Resource[] = [];
  const account = (ns: string, name: string) => {
    m.namespaces.add(ns);
    m.serviceAccounts.add(`${ns}/${name}`);
  };

  for (const r of items) {
    const b = r.body;
    const spec = obj(b.spec);
    const note = (what: string) => m.notes.push({ from: r.id, text: `${r.kind} ${r.name}: ${what} is not evaluated` });
    switch (r.kind) {
      case "Role":
        if (r.id.startsWith("aws/")) m.roles.set(r.name, { name: r.name, id: r.id, trust: statements(b.assumeRolePolicy, r.id, note), identity: [] });
        else m.rbac.set(`${r.ns}/${r.name}`, { id: r.id, rules: arr(b.rules).map(obj) });
        break;
      case "ClusterRole":
        m.rbac.set(`/${r.name}`, { id: r.id, rules: arr(b.rules).map(obj) });
        break;
      case "RoleBinding":
      case "ClusterRoleBinding": {
        const ref = obj(b.roleRef);
        if (!str(ref.name)) {
          note("a binding without a roleRef");
          break;
        }
        const roleKey = `${str(ref.kind) === "ClusterRole" ? "" : r.ns}/${str(ref.name)}`;
        m.bindings.push({ id: r.id, ns: r.ns, roleKey, subjects: arr(b.subjects).map(obj) });
        if (r.ns) m.namespaces.add(r.ns);
        break;
      }
      case "ServiceAccount":
        account(r.ns, r.name);
        break;
      case "Pod": case "Deployment": case "StatefulSet": case "DaemonSet": case "Job": case "CronJob": {
        let pod = spec;
        if (r.kind === "CronJob") pod = obj(obj(obj(obj(spec.jobTemplate).spec).template).spec);
        else if (r.kind !== "Pod") pod = obj(obj(spec.template).spec);
        const sa = str(pod.serviceAccountName) || "default";
        m.workloads.push({ id: r.id, kind: r.kind, ns: r.ns, name: r.name, sa });
        account(r.ns, sa);
        break;
      }
      case "Key":
        m.keys.set(r.name, { name: r.name, id: r.id, movesFunds: str(obj(b.tags)["moves-funds"]) === "true", policy: statements(b.policy, r.id, note) });
        break;
      case "Policy":
        policies.set(`arn:aws:iam::${ACCOUNT}:policy/${r.name}`, b.policy);
        break;
      case "RolePolicy":
      case "Attachment":
        later.push(r);
        break;
      case "Team":
        m.teams.set(r.name, arr(b.members).map(str));
        break;
      case "Repository": {
        const p = obj(b.protection);
        m.repos.set(r.name, {
          name: r.name, id: r.id, writers: arr(b.writers).map(str), admins: arr(b.admins).map(str), bypass: arr(p.bypass).map(str),
          approvals: Number(p.required_approving_review_count) || 0, enforceAdmins: p.enforce_admins === true,
        });
        break;
      }
      case "AppProject": {
        const any = (list: unknown) => arr(list).map(obj).some((e) => ["*", "ClusterRole", "ClusterRoleBinding"].includes(str(e.kind)));
        m.projects.set(r.name, {
          id: r.id, destinations: arr(spec.destinations).map((d) => str(obj(d).namespace)),
          sourceRepos: arr(spec.sourceRepos).map(str), clusterRbac: any(spec.clusterResourceWhitelist),
        });
        break;
      }
      case "Application": {
        const source = obj(spec.source);
        if (spec.sources) note("an application with several sources");
        const ns = str(obj(spec.destination).namespace);
        m.apps.push({
          id: r.id, name: r.name, project: str(spec.project), repo: repoName(str(source.repoURL)), ns,
          automated: Boolean(obj(spec.syncPolicy).automated),
        });
        if (ns) m.namespaces.add(ns);
        break;
      }
      case "DetectionRule": {
        const w = obj(b.without);
        if (!Object.keys(obj(b.match)).length) {
          note("a rule without match fields");
          break;
        }
        m.rules.push({
          id: r.name, title: str(b.title) || r.name, source: str(b.source), match: obj(b.match), unless: arr(b.unless).map(obj),
          without: b.without ? { source: str(w.source), match: obj(w.match), minutes: Number(w.minutes) || 5 } : undefined,
        });
        break;
      }
      case "LogCollection":
        for (const s of arr(b.sources)) m.logs.add(str(s));
        break;
      case "RequiredAccess":
        m.checks.push(...arr(b.checks).map(obj).map((c) => ({ label: str(c.label), who: str(c.who), can: str(c.can) })));
        break;
    }
  }

  for (const r of later) {
    const note = (what: string) => m.notes.push({ from: r.id, text: `${r.kind} ${r.name}: ${what} is not evaluated` });
    const role = m.roles.get(str(r.body.role));
    if (!role) {
      note(`a policy for a role that is not in the estate ("${str(r.body.role)}")`);
      continue;
    }
    const document = r.kind === "RolePolicy" ? r.body.policy : policies.get(str(r.body.policyArn));
    if (document === undefined) note(`the attached policy ${str(r.body.policyArn) || r.name}`);
    else role.identity.push(...statements(document, r.id, note));
  }
  blindSpots(m);
  return m;
}
