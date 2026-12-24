import yaml from "js-yaml";
import { alerts, matches } from "./detect";
import type { Hop, LogEvent, Route, Rule } from "./types";

const WORKLOADS = ["pods", "jobs", "cronjobs", "deployments", "statefulsets", "daemonsets", "replicasets", "replicationcontrollers"];
const CONTROLLERS = [{ user: "system:serviceaccount:argocd:argocd-application-controller" }, { user: "system:serviceaccount:kube-system:cronjob-controller" }];
export const NOISE_LIMIT = 5;

export interface Suggestion { rule: Rule; yaml: string; hop: number; noise: number; fires: boolean; usable: boolean }

function candidate(event: LogEvent, history: LogEvent[]): Omit<Rule, "id"> | undefined {
  const name = String(event.eventName ?? "");
  const rule = (title: string, match: Rule["match"], unless: Rule["unless"] = [], without?: Rule["without"]) => ({ title, source: String(event.source), match, unless, without });
  switch (event.source) {
    case "k8s-audit":
      if (String(event.resource).includes("/"))
        return rule(`${event.resource} in ${event.namespace}`, { resource: event.resource, namespace: event.namespace });
      return rule(`Workload created by hand in ${event.namespace}`, { verb: ["create", "patch"], resource: WORKLOADS, namespace: event.namespace }, CONTROLLERS);
    case "github-audit":
      return event.approvals === 0
        ? rule(`Change on main of ${event.repo} with no review`, { action: event.action, repo: event.repo, approvals: 0 })
        : rule(`Push to ${event.repo}`, { action: event.action, repo: event.repo });
    case "argocd":
      return rule(`Argo CD sync into ${event.namespace}`, { action: "sync", namespace: event.namespace });
    case "cloudtrail": {
      if (name === "Sign")
        return rule("Signature with no approved request", { eventName: "Sign", keyId: event.keyId }, [], { source: "app", match: { action: ["mint.approved", "drill.approved"] }, minutes: 5 });
      if (name === "AssumeRoleWithWebIdentity") {
        // Whoever used this role last week is taken as normal, so an attacker who is one of them stays unseen.
        const usual = [...new Set(history.filter((e) => e.eventName === name && e.roleName === event.roleName).map((e) => String(e.subject)))];
        return rule(`Unfamiliar identity takes ${event.roleName}`, { eventName: name, roleName: event.roleName }, usual.map((subject) => ({ subject })));
      }
      if (name === "PutImage") return rule(`Image pushed to ${event.repositoryName}`, { eventName: name, repositoryName: event.repositoryName });
      if (name === "AssumeRole") return rule(`A person takes ${event.roleName}`, { eventName: name, roleName: event.roleName });
      return rule(`${name} on a role or key`, { eventName: name });
    }
  }
}

function toYaml(rule: Rule): string {
  const { unless, without, ...rest } = rule;
  return yaml.dump({ kind: "DetectionRule", ...rest, ...(unless.length ? { unless } : {}), ...(without ? { without } : {}) }, { lineWidth: 100, flowLevel: 2 });
}

/** One candidate rule per hop, each replayed against the route's event and last week's log. */
export function suggest(route: Route, history: LogEvent[], logs: Set<string>): Suggestion[] {
  const now = history.reduce((n, e) => Math.max(n, Number(e.minute) || 0), 0) + 1;
  const out: Suggestion[] = [];
  route.hops.forEach((hop: Hop, i) => {
    for (const raw of hop.events) {
      const made = candidate(raw, history);
      if (!made) continue;
      const event: LogEvent = { ...raw, minute: now };
      const slug = made.title.toLowerCase().replace(/[^a-z0-9]+/g, "-").replace(/^-|-$/g, "");
      const rule: Rule = { id: slug, ...made };
      const collected = logs.has(rule.source) && (!rule.without || logs.has(rule.without.source));
      const fires = collected && matches(event, rule.match) && alerts(rule, [...history, event]).includes(event);
      const noise = alerts(rule, history).length;
      if (!out.some((s) => s.rule.id === rule.id)) out.push({ rule, yaml: toYaml(rule), hop: i, noise, fires, usable: fires && noise <= NOISE_LIMIT });
    }
  });
  return out.sort((a, b) => Number(b.usable) - Number(a.usable) || a.noise - b.noise || a.hop - b.hop);
}
