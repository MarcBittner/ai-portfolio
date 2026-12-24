import { glob } from "./glob";
import { arr, InputError, str, type Obj } from "./input";
import { actionMatches, holds, identityAllows, keyAllows, repoName, roleArn, rootArn, subjects, userArn, type Model, type Note, type Role } from "./model";
import type { Edge, LogEvent } from "./types";

const ARGO_USER = "system:serviceaccount:argocd:argocd-application-controller";
const GITHUB = "token.actions.githubusercontent.com";
const WORKLOAD_KINDS = ["pods", "jobs", "cronjobs", "deployments", "statefulsets", "daemonsets", "replicasets", "replicationcontrollers"];
const SHELLS: [string, string[]][] = [["pods/exec", ["create", "get"]], ["pods/attach", ["create", "get"]], ["pods/ephemeralcontainers", ["patch", "update"]]];
// Writing these can start or change a workload in ways the route search does not walk.
const INDIRECT = ["applications", "applicationsets", "appprojects", "workflows", "cronworkflows", "workflowtemplates", "mutatingwebhookconfigurations", "certificatesigningrequests/approval"];
const WRITE = ["create", "update", "patch"];
const MAX_WORK = 1_500_000;
const short = (node: string) => node.slice(node.indexOf(":") + 1);
export const kindOf = (node: string) => node.slice(0, node.indexOf(":"));

interface Grant { ns: string; resource: string; verb: string; via: "run" | "exec" | "token"; names: string[]; grants: string[] }

export function k8sGrants(m: Model, user: string, groups: string[], serviceAccount?: string): Grant[] {
  const out: Grant[] = [];
  // Whoever holds a login can also call the API without it.
  const all = [...groups, "system:authenticated", "system:unauthenticated"];
  for (const b of m.bindings) {
    const bound = b.subjects.some((s: Obj) => {
      const name = str(s.name);
      if (s.kind === "ServiceAccount") return serviceAccount === `${str(s.namespace) || b.ns}/${name}`;
      if (s.kind === "Group") return all.includes(name);
      return s.kind === "User" && (name === user || name === "system:anonymous");
    });
    if (!bound) continue;
    const role = m.rbac.get(b.roleKey);
    if (!role) continue;
    for (const rule of role.rules) {
      const verbs = arr(rule.verbs).map(str);
      const resources = arr(rule.resources).map(str);
      const names = arr(rule.resourceNames).map(str);
      const has = (list: string[], v: string) => list.includes(v) || list.includes("*") || (v.includes("/") && list.includes(`*/${v.split("/")[1]}`));
      if (has(resources, "secrets") && (has(verbs, "get") || has(verbs, "list")))
        m.notes.push({ from: b.id, text: `${b.roleKey.split("/")[1]} can read secrets, and what they open is not followed` });
      if (has(verbs, "impersonate") || has(verbs, "escalate") || has(verbs, "bind") || (resources.some((r) => r.endsWith("rolebindings")) && has(verbs, "create")))
        m.notes.push({ from: b.id, text: `${b.roleKey.split("/")[1]} can grant or borrow other roles, which is not followed` });
      for (const resource of INDIRECT)
        if (has(resources, resource) && WRITE.some((v) => has(verbs, v)))
          m.notes.push({ from: b.id, text: `${b.roleKey.split("/")[1]} can write ${resource}, and what that starts is not followed` });
      if (has(resources, "nodes/proxy")) m.notes.push({ from: b.id, text: `${b.roleKey.split("/")[1]} can use nodes/proxy, which reaches the pods of a node and is not followed` });
      if ((!b.ns || b.ns === "kube-system") && has(resources, "configmaps") && WRITE.some((v) => has(verbs, v)))
        m.notes.push({ from: b.id, text: `${b.roleKey.split("/")[1]} can write config maps in kube-system, where cluster access is mapped, which is not followed` });
      for (const ns of b.ns ? [b.ns] : [...m.namespaces]) {
        const add = (resource: string, verb: string, via: Grant["via"]) => out.push({ ns, resource, verb, via, names, grants: [b.id, role.id] });
        for (const resource of WORKLOAD_KINDS) {
          if (!has(resources, resource)) continue;
          // RBAC cannot limit create by name, so a create rule with resourceNames grants nothing.
          if (has(verbs, "create") && !names.length) add(resource, "create", "run");
          else if (resource !== "pods" && (has(verbs, "patch") || has(verbs, "update"))) add(resource, "patch", "run");
        }
        for (const [resource, by] of SHELLS) {
          const verb = by.find((v) => has(verbs, v));
          if (has(resources, resource) && verb) add(resource, verb, "exec");
        }
        if (has(resources, "serviceaccounts/token") && has(verbs, "create")) add("serviceaccounts/token", "create", "token");
      }
    }
  }
  return out;
}

function k8sEdges(m: Model, from: string, user: string, groups: string[], sa?: string): Edge[] {
  const out: Edge[] = [];
  for (const g of k8sGrants(m, user, groups, sa)) {
    for (const account of m.serviceAccounts) {
      const [ns, name] = account.split("/");
      if (ns !== g.ns || account === sa) continue;
      if (g.via === "exec" && !m.workloads.some((w) => w.ns === ns && w.sa === name)) continue;
      if (g.via === "token" && g.names.length && !g.names.includes(name)) continue;
      const one = g.resource.replace(/s$/, "");
      const text =
        g.via === "run" ? `can ${g.verb} a ${one} in ${ns} that runs as ${account}`
        : g.via === "exec" ? `can open a shell in a pod in ${ns} that runs as ${account}`
        : `can mint a token for ${account}`;
      out.push({
        from, to: `sa:${account}`, how: `k8s-${g.via}`, text, grants: g.grants,
        events: [{ source: "k8s-audit", verb: g.verb, resource: g.resource, namespace: ns, user, serviceAccountName: name }],
      });
    }
  }
  return out;
}

const assumeEvent = (name: string, role: string, extra: LogEvent): LogEvent => ({ source: "cloudtrail", eventName: name, roleName: role, ...extra });

/** Roles whose trust policy lets this web identity in. */
function federated(m: Model, provider: (p: string) => boolean, sub: string): { role: Role }[] {
  const note = (n: Note) => m.notes.push(n);
  return [...m.roles.values()]
    .filter((role) => role.trust.some((s) => s.allow && s.federated.some(provider) && actionMatches(s, "sts:AssumeRoleWithWebIdentity") && holds(s, { sub }, note)))
    .map((role) => ({ role }));
}

const trustsOpenly = (role: Role, principal: string) =>
  role.trust.some((s) => s.allow && (s.aws.includes(principal) || s.aws.includes("*")) && actionMatches(s, "sts:AssumeRole") && holds(s, { principalArn: principal }));

function signEdges(m: Model, from: string, principal: string, role: Role | undefined): Edge[] {
  const out: Edge[] = [];
  for (const key of m.keys.values()) {
    if (!key.movesFunds) continue;
    const who = role?.name ?? short(from);
    const sign: LogEvent = { source: "cloudtrail", eventName: "Sign", roleName: who, keyId: key.name };
    for (const [action, how, text] of [
      ["kms:Sign", "sign", `can sign with the ${key.name} key`],
      ["kms:PutKeyPolicy", "key-policy", `can rewrite the policy of the ${key.name} key, then sign`],
      ["kms:CreateGrant", "grant", `can grant itself use of the ${key.name} key, then sign`],
    ]) {
      const grants = keyAllows(m, key, principal, role, action);
      if (!grants) continue;
      const events = how === "sign" ? [sign] : [{ source: "cloudtrail", eventName: action.split(":")[1], roleName: who, keyId: key.name }, sign];
      out.push({ from, to: `sign:${key.name}`, how, text, grants, events });
      break;
    }
  }
  return out;
}

export function edges(m: Model, node: string): Edge[] {
  const id = short(node);
  switch (kindOf(node)) {
    case "user": {
      const teams = [...m.teams].filter(([, members]) => members.includes(id)).map(([name]) => name);
      const out = k8sEdges(m, node, id, teams);
      for (const repo of m.repos.values()) {
        const isAdmin = repo.admins.some((t) => teams.includes(t));
        if (!isAdmin && !repo.writers.some((t) => teams.includes(t))) continue;
        const event = (action: string, extra: LogEvent = {}): LogEvent => ({ source: "github-audit", action, repo: repo.name, actor: id, ...extra });
        out.push({ from: node, to: `push:${repo.name}`, how: "push", text: `can push any branch or tag of ${repo.name}`, grants: [repo.id], events: [event("git.push")] });
        const bypass = repo.bypass.includes(id) || repo.bypass.some((t) => teams.includes(t)) || (isAdmin && !repo.enforceAdmins);
        if (repo.approvals === 0 || bypass || isAdmin)
          out.push({
            from: node, to: `main:${repo.name}`, how: "merge", grants: [repo.id],
            text: repo.approvals === 0 || bypass ? `can put a commit on main of ${repo.name} with no second person` : `administers ${repo.name}, so can switch the review rule off and merge alone`,
            events: [event(bypass ? "protected_branch.policy_override" : repo.approvals === 0 ? "pull_request.merge" : "protected_branch.destroy", { approvals: 0 })],
          });
      }
      for (const role of m.roles.values())
        if (trustsOpenly(role, userArn(m, id)))
          out.push({ from: node, to: `role:${role.name}`, how: "assume", text: `is trusted to assume ${role.name}`, grants: [role.id], events: [assumeEvent("AssumeRole", role.name, { principal: id })] });
      return [...out, ...signEdges(m, node, userArn(m, id), undefined)];
    }
    case "sa": {
      const [ns, name] = id.split("/");
      const sub = `system:serviceaccount:${ns}:${name}`;
      const out = k8sEdges(m, node, sub, ["system:serviceaccounts", `system:serviceaccounts:${ns}`], id);
      for (const { role } of federated(m, (p) => !p.includes(GITHUB), sub))
        out.push({ from: node, to: `role:${role.name}`, how: "web-identity", text: `is accepted by the trust policy of ${role.name}`, grants: [role.id], events: [assumeEvent("AssumeRoleWithWebIdentity", role.name, { subject: sub })] });
      for (const role of m.roles.values())
        if (role.trust.some((s) => s.allow && s.aws.includes("*")) && trustsOpenly(role, "*"))
          out.push({ from: node, to: `role:${role.name}`, how: "assume", text: `is trusted to assume ${role.name}, which trusts anyone`, grants: [role.id], events: [assumeEvent("AssumeRole", role.name, { principal: id })] });
      return out;
    }
    case "push":
    case "main": {
      const main = `repo:${id}:ref:refs/heads/main`;
      const refs = `repo:${id}:ref:refs/`;
      const out: Edge[] = [];
      for (const role of m.roles.values()) {
        for (const s of role.trust) {
          if (!s.allow || !s.federated.some((p) => p.includes(GITHUB))) continue;
          // For a push, try names the pattern itself allows: "release/*" lets a writer create release/x.
          const tried = kindOf(node) === "main" ? [main] : [...subjects(s).map((p) => p.replaceAll("*", "x")), `${refs}heads/x`, `${refs}tags/x`, `repo:${id}:pull_request`];
          const sub = tried.find((t) => (kindOf(node) === "main" || (t !== main && (t.startsWith(refs) || t.endsWith(":pull_request")))) && holds(s, { sub: t }));
          if (sub && actionMatches(s, "sts:AssumeRoleWithWebIdentity"))
            out.push({ from: node, to: `role:${role.name}`, how: "oidc", text: `runs a workflow that GitHub lets assume ${role.name}`, grants: [role.id], events: [assumeEvent("AssumeRoleWithWebIdentity", role.name, { subject: sub })] });
        }
      }
      if (kindOf(node) === "push") return out;
      for (const app of m.apps) {
        if (app.repo !== id || !app.automated) continue;
        const project = m.projects.get(app.project);
        if (!project) {
          m.notes.push({ from: app.id, text: `${app.name}: its AppProject "${app.project}" is not in the estate` });
          continue;
        }
        if (project.sourceRepos.length && !project.sourceRepos.some((r) => glob(repoName(r), id))) continue;
        // Manifests in the repository may name any namespace the project allows, not only the app's own.
        for (const account of m.serviceAccounts) {
          const [ns, name] = account.split("/");
          if (!project.clusterRbac && !project.destinations.some((d) => glob(d, ns))) continue;
          out.push({
            from: node, to: `sa:${account}`, how: "argo-sync", grants: [app.id, project.id],
            text: `is synced by Argo CD (${app.name}), which may run a workload as ${account}`,
            events: [
              { source: "argocd", action: "sync", application: app.name, namespace: ns },
              { source: "k8s-audit", verb: "create", resource: "deployments", namespace: ns, user: ARGO_USER, serviceAccountName: name },
            ],
          });
        }
      }
      return out;
    }
    case "role": {
      const role = m.roles.get(id);
      if (!role) return [];
      const out = signEdges(m, node, roleArn(m, id), role);
      const ctx = { principalArn: roleArn(m, id) };
      for (const w of m.workloads) {
        for (const image of w.images) {
          const [, account, region, name, tag] = /^(\d{12})\.dkr\.ecr\.([a-z0-9-]+)\.amazonaws\.com\/([^:@]+)(.*)$/.exec(image) ?? [];
          // A digest names one exact image, so a push cannot replace it.
          if (!name || tag.includes("@sha256:")) continue;
          const can = identityAllows(m, role, "ecr:PutImage", `arn:aws:ecr:${region}:${account}:repository/${name}`);
          if (can)
            out.push({
              from: node, to: `sa:${w.ns}/${w.sa}`, how: "image", grants: [can.from, w.id],
              text: `can overwrite the image that ${w.ns}/${w.name} runs`,
              events: [{ source: "cloudtrail", eventName: "PutImage", roleName: id, repositoryName: name }],
            });
        }
      }
      for (const other of m.roles.values()) {
        const self = other === role;
        const step = (how: string, text: string, grants: string[], event: LogEvent) => out.push({ from: node, to: `role:${other.name}`, how, text, grants, events: [event] });
        const named = !self && other.trust.some((s) => s.allow && s.aws.includes(roleArn(m, id)) && actionMatches(s, "sts:AssumeRole") && holds(s, ctx));
        const delegated = !self && trustsOpenly(other, rootArn(m));
        const own = !self && identityAllows(m, role, "sts:AssumeRole", roleArn(m, other.name));
        if (named || (delegated && own))
          step("assume", `can assume ${other.name}`, [other.id, ...(own ? [own.from] : [])], assumeEvent("AssumeRole", other.name, { principal: id }));
        for (const [action, verb] of [["iam:UpdateAssumeRolePolicy", "rewrite the trust policy of"], ["iam:PutRolePolicy", "add permissions to"], ["iam:AttachRolePolicy", "add permissions to"]]) {
          const can = identityAllows(m, role, action, roleArn(m, other.name));
          if (!can) continue;
          const event = { source: "cloudtrail", eventName: action.split(":")[1], roleName: id, target: other.name };
          if (!self) step("rewrite", `can ${verb} ${other.name} and take it over`, [can.from, other.id], event);
          else if (action !== "iam:UpdateAssumeRolePolicy") {
            for (const key of m.keys.values())
              if (key.movesFunds && key.policy.some((s) => s.allow && s.aws.some((a) => a.endsWith(":root")) && actionMatches(s, "kms:Sign")))
                out.push({ from: node, to: `sign:${key.name}`, how: "self-grant", text: `can give itself kms:Sign on the ${key.name} key`, grants: [can.from, key.id], events: [event] });
          }
          break;
        }
      }
      return out;
    }
    default:
      return [];
  }
}

/** Every single identity an attacker might hold, apart from the services whose job is to sign. */
export function signerAccounts(m: Model): Set<string> {
  const names = m.checks.filter((c) => c.can === "kms:Sign" && c.who.startsWith("workload:")).map((c) => short(c.who));
  return new Set(m.workloads.filter((w) => names.includes(w.name)).map((w) => `${w.ns}/${w.sa}`));
}

export function startNodes(m: Model, signers: Set<string>): string[] {
  const users = new Set([...m.teams.values()].flat());
  for (const { trust } of [...[...m.roles.values()], ...[...m.keys.values()].map((k) => ({ trust: k.policy }))])
    for (const s of trust) for (const p of s.aws) if (p.startsWith(userArn(m, ""))) users.add(p.slice(userArn(m, "").length));
  const accounts = [...m.serviceAccounts].filter((a) => !signers.has(a));
  return [...[...users].sort().map((u) => `user:${u}`), ...[...accounts].sort().map((a) => `sa:${a}`)];
}

export const edgeKey = (e: Edge) => `${e.from}>${e.to}|${e.how}`;

export function explorer(m: Model) {
  const cache = new Map<string, Edge[]>();
  const perNode = m.roles.size + m.serviceAccounts.size + m.bindings.length;
  let work = 0;
  return (node: string) => {
    let found = cache.get(node);
    if (!found) {
      const unique = new Map<string, Edge>();
      const raw = edges(m, node);
      work += perNode + raw.length * 10; // making an edge costs about ten times a look at one: without this a too large estate froze the page for 5 s
      for (const e of raw) {
        const key = `${edgeKey(e)}|${e.events[0].resource ?? ""}`;
        if (!unique.has(key)) unique.set(key, e);
      }
      found = [...unique.values()].sort((a, b) => (a.to < b.to ? -1 : a.to > b.to ? 1 : 0));
      cache.set(node, found);
    }
    work += found.length;
    if (work > MAX_WORK) throw new InputError("This estate is too large to review in the browser. Leave out what is far from the key.");
    return found;
  };
}

/** The shortest way from start to a signature; with `known`, the shortest one that uses something not in it. */
export function shortest(next: (node: string) => Edge[], start: string, known?: Set<string>): Edge[] | undefined {
  const queue: { node: string; fresh: boolean; path: Edge[] }[] = [{ node: start, fresh: !known, path: [] }];
  const visited = new Set<string>([`${start}|${!known}`]);
  for (let i = 0; i < queue.length; i++) {
    const { node, fresh, path } = queue[i];
    for (const e of next(node)) {
      if (path.some((p) => p.from === e.to)) continue;
      const isFresh = fresh || !known!.has(edgeKey(e));
      if (e.to.startsWith("sign:")) {
        if (isFresh) return [...path, e];
        continue;
      }
      const mark = `${e.to}|${isFresh}`;
      if (visited.has(mark)) continue;
      visited.add(mark);
      queue.push({ node: e.to, fresh: isFresh, path: [...path, e] });
    }
  }
  return undefined;
}

export function allEdges(next: (node: string) => Edge[], starts: string[]): Set<string> {
  const seen = new Set(starts);
  const keys = new Set<string>();
  const queue = [...starts];
  for (let i = 0; i < queue.length; i++) {
    for (const e of next(queue[i])) {
      keys.add(edgeKey(e));
      if (!seen.has(e.to)) {
        seen.add(e.to);
        queue.push(e.to);
      }
    }
  }
  return keys;
}
