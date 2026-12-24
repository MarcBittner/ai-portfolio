import { cover, alerts } from "./detect";
import { allEdges, edgeKey, explorer, kindOf, k8sGrants, shortest, signerAccounts, startNodes } from "./graph";
import { apply, parse } from "./input";
import { actionMatches, build, keyAllows, roleArn, type Model } from "./model";
import type { Check, Edge, LogEvent, Route } from "./types";

export interface Blinded { ruleId: string; start: string; text: string }
export interface Change { id: string; action: "added" | "changed" | "removed" }

export interface Review {
  verdict: "block" | "hold" | "approve";
  changes: Change[];
  newRoutes: Route[];
  openRoutes: Route[];
  closedRoutes: Route[];
  broken: Check[];
  unmet: Check[];
  kept: Check[];
  blinded: Blinded[];
  unread: string[];
  notes: string[];
  ruleNoise: Record<string, number>;
}

/** Can this principal do this, by the shortest legitimate means? */
export function satisfied(m: Model, check: Check): boolean {
  const [whoKind, who] = [kindOf(check.who), check.who.slice(check.who.indexOf(":") + 1)];
  const next = explorer(m);
  if (check.can.startsWith("run:")) {
    const job = m.workloads.find((w) => w.name === check.can.slice(4));
    return !!job && k8sGrants(m, "", [who]).some((g) => g.via === "run" && g.ns === job.ns && (g.resource === "jobs" || g.resource === "pods"));
  }
  if (check.can.startsWith("merge:")) return (m.teams.get(who) ?? []).some((u) => next(`user:${u}`).some((e) => e.to === `main:${check.can.slice(6)}`));
  const starts =
    whoKind === "workload" ? m.workloads.filter((w) => w.name === who).map((w) => `sa:${w.ns}/${w.sa}`)
    : whoKind === "branch" ? [`push:${who}`]
    : (m.teams.get(who) ?? []).map((u) => `user:${u}`);
  const roles = starts.flatMap((s) => next(s)).filter((e) => e.to.startsWith("role:")).map((e) => m.roles.get(e.to.slice(5))!);
  return roles.some((role) => {
    if (check.can.startsWith("kms:"))
      return [...m.keys.values()].some((k) => k.movesFunds && keyAllows(m, k, roleArn(role.name), role, check.can));
    const hits = role.identity.filter((s) => actionMatches(s, check.can));
    return hits.some((s) => s.allow) && !hits.some((s) => !s.allow && s.resources.includes("*"));
  });
}

export function review(estateText: string, changeText: string, history: LogEvent[], needs: Check[] = [], skip = ""): Review {
  const estate = parse(estateText);
  const change = parse(changeText);
  change.items = change.items.filter((r) => r.id !== skip);
  const baseItems = apply([], estate.items);

  const first = build(baseItems);
  const second = build(apply(baseItems, change.items));
  // Who signs, what must work and which keys guard funds are what was true before. A change cannot redefine them.
  const standing = first.checks;
  const signers = signerAccounts(first);
  for (const [name, key] of second.keys) if (first.keys.get(name)?.movesFunds) key.movesFunds = true;
  if (change.items.some((r) => r.kind === "RequiredAccess"))
    second.notes.push({ from: "RequiredAccess", text: "The change rewrites the required access list, which is ignored" });
  const signerNames = standing.filter((c) => c.can === "kms:Sign").map((c) => c.who.replace("workload:", ""));
  for (const w of second.workloads)
    if (signers.has(`${w.ns}/${w.sa}`) && !signerNames.includes(w.name))
      second.notes.push({ from: w.id, text: `${w.kind} ${w.name} runs as ${w.ns}/${w.sa}, the identity that signs` });

  const world = (model: Model) => ({ model, next: explorer(model), starts: startNodes(model, signers) });
  const before = world(first);
  const after = world(second);

  const covered = (w: typeof after, start: string, path: Edge[]): Route => {
    const hops = path.map((e) => cover(e, w.model.rules, w.model.logs, history));
    return { start, hops, seen: hops.some((h) => h.coverage.status === "fires") };
  };
  const routes = (w: typeof after, known?: Set<string>) =>
    w.starts.flatMap((start) => {
      const path = shortest(w.next, start, known);
      return path ? [covered(w, start, path)] : [];
    });

  const openRoutes = routes(before);
  const newRoutes = routes(after, allEdges(before.next, before.starts));
  const stillOpen = new Set(routes(after).map((r) => r.start));
  const closedRoutes = openRoutes.filter((r) => !stillOpen.has(r.start));

  // A rule change or a lost log source must not silence a hop that pages today.
  const blinded: Blinded[] = [];
  for (const route of openRoutes) {
    for (const hop of route.hops) {
      if (hop.coverage.status !== "fires") continue;
      const now = after.next(hop.from).find((e) => edgeKey(e) === edgeKey(hop));
      if (now && cover(now, after.model.rules, after.model.logs, history).coverage.status !== "fires")
        for (const ruleId of hop.coverage.ruleIds)
          if (!blinded.some((b) => b.ruleId === ruleId)) blinded.push({ ruleId, start: route.start, text: hop.text });
    }
  }

  const broken = standing.filter((c) => satisfied(before.model, c) && !satisfied(after.model, c));
  const unmet = needs.filter((c) => !satisfied(after.model, c));
  const kept = [...standing, ...needs].filter((c) => satisfied(after.model, c));

  const old = new Map(baseItems.map((r) => [r.id, JSON.stringify(r.body)]));
  const changes: Change[] = change.items.flatMap((r): Change[] => {
    if (r.deleted) return old.has(r.id) ? [{ id: r.id, action: "removed" }] : [];
    if (!old.has(r.id)) return [{ id: r.id, action: "added" }];
    return old.get(r.id) === JSON.stringify(r.body) ? [] : [{ id: r.id, action: "changed" }];
  });

  // What was not understood in the change, or in anything a new route runs through, stops an approval.
  const touched = new Set([...change.items.map((r) => r.id), ...newRoutes.flatMap((r) => r.hops.flatMap((h) => h.grants))]);
  const beforeNotes = new Set([...before.model.notes.map((n) => n.text), ...estate.unread]);
  const afterNotes = after.model.notes;
  const unread = [...new Set([...change.unread, ...afterNotes.filter((n) => touched.has(n.from) || !beforeNotes.has(n.text)).map((n) => n.text)])];
  const notes = [...new Set([...estate.unread, ...afterNotes.map((n) => n.text)])].filter((t) => !unread.includes(t));

  const ruleNoise = Object.fromEntries(after.model.rules.map((r) => [r.id, after.model.logs.has(r.source) ? alerts(r, history).length : 0]));
  const verdict = newRoutes.length || broken.length || unmet.length || blinded.length ? "block" : unread.length ? "hold" : "approve";
  return { verdict, changes, newRoutes, openRoutes, closedRoutes, broken, unmet, kept, blinded, unread, notes, ruleNoise };
}
