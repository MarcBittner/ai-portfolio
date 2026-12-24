import { glob } from "./glob";
import { arr, obj, str, type Obj } from "./input";
import type { Check, Resource, Rule } from "./types";

/** The AWS account and region an estate is written for. */
export interface Place { account: string; region: string }
export const roleArn = (m: Place, name: string) => `arn:aws:iam::${m.account}:role/${name}`;
export const userArn = (m: Place, name: string) => `arn:aws:iam::${m.account}:user/${name}`;
export const rootArn = (m: Place) => `arn:aws:iam::${m.account}:root`;

export function placeOf(estate: string): Place {
  const seen = new Map<string, number>();
  for (const [, id] of estate.matchAll(/arn:aws:[a-z]+:[a-z0-9-]*:(\d{12}):/g)) seen.set(id, (seen.get(id) ?? 0) + 1);
  const account = [...seen].sort((a, b) => b[1] - a[1])[0]?.[0] ?? "000000000000";
  return { account, region: /arn:aws:kms:([a-z0-9-]+):/.exec(estate)?.[1] ?? "us-east-1" };
}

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
export interface Key { name: string; id: string; arn: string; movesFunds: boolean; policy: Statement[] }
export interface Binding { id: string; ns: string; roleKey: string; subjects: Obj[] }
export interface Workload { id: string; kind: string; ns: string; name: string; sa: string; images: string[] }
export interface Repo { name: string; id: string; writers: string[]; admins: string[]; bypass: string[]; approvals: number; enforceAdmins: boolean }
export interface Project { id: string; destinations: string[]; sourceRepos: string[]; clusterRbac: boolean }
export interface App { id: string; name: string; project: string; repo: string; ns: string; automated: boolean }
export interface Note { from: string; text: string }

export interface Model extends Place {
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

function statements(policy: unknown, from: string, place: Place, note: (text: string) => void): Statement[] {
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
      aws: arr(principal.AWS).map(str).map((p) => (p === place.account ? rootArn(place) : p)),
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
  const ctx = { principalArn: roleArn(model, role.name) };
  const note = (n: Note) => model.notes.push(n);
  const hits = role.identity.filter((s) => actionMatches(s, action) && resourceMatches(s, arn) && holds(s, ctx, note));
  return hits.some((s) => !s.allow) ? undefined : hits.find((s) => s.allow);
}

const namesPrincipal = (s: Statement, arn: string) => s.aws.includes("*") || s.aws.includes(arn);

/** AWS key authorisation: an explicit deny wins, then the key policy names you or delegates to IAM. */
export function keyAllows(model: Model, key: Key, principal: string, role: Role | undefined, action: string): string[] | undefined {
  const arn = key.arn;
  const root = rootArn(model);
  const note = (n: Note) => model.notes.push(n);
  const on = key.policy.filter((s) => actionMatches(s, action) && holds(s, { principalArn: principal }, note));
  if (on.some((s) => !s.allow && (namesPrincipal(s, principal) || s.aws.includes(root)))) return undefined;
  if (role?.identity.some((s) => !s.allow && actionMatches(s, action) && resourceMatches(s, arn) && holds(s, { principalArn: principal }, note))) return undefined;
  if (on.some((s) => s.allow && namesPrincipal(s, principal))) return [key.id];
  const own = role && identityAllows(model, role, action, arn);
  if (own && on.some((s) => s.allow && s.aws.includes(root))) return [own.from, key.id];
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

const SIGN_ACTIONS = ["kms:Sign", "kms:PutKeyPolicy", "kms:CreateGrant"];
const GITHUB = "token.actions.githubusercontent.com";

export const subjects = (s: Statement) =>
  Object.entries(s.condition).filter(([op]) => !op.includes("Not"))
    .flatMap(([, pairs]) => Object.entries(obj(pairs)).filter(([k]) => k.endsWith(":sub")).flatMap(([, v]) => arr(v).map(str)));

/** Which part of a GitHub trust the route search cannot follow, if any. */
function githubGap(m: Model, pattern: string): string | undefined {
  const [, repo, rest] = /^repo:([^:]*):(.*)$/.exec(pattern) ?? [];
  if (!repo || !m.repos.has(repo)) return `accepts GitHub workflows from "${pattern}", which is not a repository in the estate`;
  const read = /^ref:refs\/(heads|tags)\//.test(rest) || glob(rest, "ref:refs/heads/x") || glob(rest, "pull_request");
  return read ? undefined : `accepts GitHub workflows for "${rest}" of ${repo}, a condition that is not evaluated`;
}

/** Grants that point outside what is in front of us, where "no route" would only mean "did not look". */
function blindSpots(m: Model) {
  const add = (from: string, text: string) => m.notes.push({ from, text });
  const people = new Set([...m.teams.values()].flat());
  const root = rootArn(m);
  const outside = (p: string) => {
    if (p === "*" || p === root || p.startsWith(userArn(m, ""))) return undefined;
    if (!p.startsWith(roleArn(m, ""))) return `${p}, which is outside what is reviewed`;
    return m.roles.has(p.slice(roleArn(m, "").length)) ? undefined : `${p}, a role that is not in the estate`;
  };
  for (const b of m.bindings) {
    const name = b.id.split("/").pop();
    if (!m.rbac.has(b.roleKey)) add(b.id, `Binding ${name} names the role "${b.roleKey.split("/")[1]}", which is not in the estate`);
    for (const s of b.subjects) {
      const who = str(s.name);
      if (s.kind === "Group" && !who.startsWith("system:") && !m.teams.has(who)) add(b.id, `Binding ${name} grants to the group "${who}", whose members are not known`);
      const account = `${str(s.namespace) || b.ns}/${who}`;
      if (s.kind === "ServiceAccount" && !m.serviceAccounts.has(account)) add(b.id, `Binding ${name} grants to the service account "${account}", which is not in the estate`);
      if (s.kind === "User" && !who.startsWith("system:") && !people.has(who)) add(b.id, `Binding ${name} grants to the user "${who}", who is not in any team`);
    }
  }
  for (const role of m.roles.values()) {
    for (const s of role.trust.filter((t) => t.allow)) {
      for (const p of s.aws) {
        if (outside(p)) add(s.from, `${role.name} trusts ${outside(p)}`);
        if (p === root) add(s.from, `${role.name} trusts the whole account, and the policies of IAM users are not followed`);
      }
      if (s.federated.some((p) => p.includes(GITHUB))) {
        const patterns = subjects(s);
        if (!patterns.length) add(s.from, `${role.name} accepts GitHub workflows without naming a repository`);
        for (const p of patterns) {
          const gap = githubGap(m, p);
          if (gap) add(s.from, `${role.name} ${gap}`);
        }
      }
      for (const service of s.services) add(s.from, `${role.name} trusts the AWS service ${service}, and what controls that service is not followed`);
    }
    for (const s of role.identity.filter((t) => t.allow)) {
      // Whoever may change every role is already followed to the key by that route.
      const followed = s.resources.includes("*") && actionMatches(s, "iam:PutRolePolicy");
      for (const a of s.actions)
        if (!followed && NOT_FOLLOWED.some((n) => glob(a.toLowerCase(), n))) add(s.from, `${role.name} is given ${a}, an escalation that is not followed`);
      if (!SIGN_ACTIONS.some((a) => actionMatches(s, a))) continue;
      for (const r of s.resources)
        if (r.startsWith("arn:aws:kms:") && !r.includes("*") && ![...m.keys.values()].some((k) => k.arn === r))
          add(s.from, `${role.name} may sign with ${r}, a key that is not in the estate`);
    }
  }
  for (const key of m.keys.values()) {
    if (!key.movesFunds) continue;
    for (const s of key.policy.filter((t) => t.allow && SIGN_ACTIONS.some((a) => actionMatches(t, a)))) {
      for (const p of s.aws) if (outside(p)) add(key.id, `The policy of ${key.name} allows ${outside(p)}`);
      for (const service of s.services) add(key.id, `The policy of ${key.name} allows the AWS service ${service}, and what controls it is not followed`);
    }
  }
  for (const app of m.apps)
    if (app.automated && !m.repos.has(app.repo)) add(app.id, `${app.name} syncs from ${app.repo}, whose review rules are not known`);
}

/** A pod that owns its node can take the token of any pod on it. */
function reachesNode(pod: Obj): boolean {
  const privileged = [...arr(pod.containers), ...arr(pod.initContainers)].map((c) => obj(obj(c).securityContext))
    .some((c) => c.privileged === true || arr(obj(c.capabilities).add).some((a) => ["ALL", "SYS_ADMIN", "CAP_SYS_ADMIN"].includes(str(a))));
  return privileged || pod.hostPID === true || pod.hostNetwork === true || arr(pod.volumes).some((v) => obj(v).hostPath !== undefined);
}

export function build(items: Resource[], place: Place): Model {
  const m: Model = {
    ...place,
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
        if (r.id.startsWith("aws/")) {
          for (const arn of arr(b.managedPolicyArns)) later.push({ ...r, kind: "Attachment", body: { role: r.name, policyArn: arn } });
          m.roles.set(r.name, { name: r.name, id: r.id, trust: statements(b.assumeRolePolicy, r.id, place, note), identity: arr(b.inlinePolicies).flatMap((p) => statements(obj(p).policy, r.id, place, note)) });
        } else m.rbac.set(`${r.ns}/${r.name}`, { id: r.id, rules: arr(b.rules).map(obj) });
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
        m.workloads.push({ id: r.id, kind: r.kind, ns: r.ns, name: r.name, sa, images: [...arr(pod.containers), ...arr(pod.initContainers)].map((c) => str(obj(c).image)) });
        if (reachesNode(pod)) m.notes.push({ from: r.id, text: `${r.kind} ${r.name} can reach its node and so the other pods there, which is not followed` });
        account(r.ns, sa);
        break;
      }
      case "Key":
        m.keys.set(r.name, { name: r.name, id: r.id, arn: r.arn ?? `arn:aws:kms:${place.region}:${place.account}:key/${r.name}`, movesFunds: str(obj(b.tags)["moves-funds"]) === "true", policy: statements(b.policy, r.id, place, note) });
        break;
      case "Policy":
        policies.set(r.arn ?? `arn:aws:iam::${place.account}:policy/${r.name}`, b.policy);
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
    else role.identity.push(...statements(document, r.id, place, note));
  }
  blindSpots(m);
  return m;
}
