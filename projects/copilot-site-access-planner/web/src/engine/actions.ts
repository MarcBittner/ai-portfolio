import { covers, EEEU, EVERYONE, expand, isLink, NO_COPILOT, ROLES, type Grant, type Tenant } from "./tenant";
import { reach, type Reach } from "./reach";
import type { Context, Control } from "./plan";

export type Action =
  | { type: "grant"; site: string; scope: string; principal: string; role: string }
  | { type: "revoke"; site: string; grant: Grant }
  | { type: "hide"; site: string }
  | { type: "restrict"; site: string; group: string }
  | { type: "label"; site: string; path: string; old: string }
  | { type: "unlink"; site: string; grant: Grant };

export const answerKey = (site: string, scope: string, person: string) => `${site}|${scope}|${person}`;

export type Rules = {
  audience: (f: { audience: string }) => string;
  isKept: (scope: string, person: string) => boolean;
  /** People who are meant to reach the sensitive files that live in a scope. */
  meant: (scope: string) => Set<string>;
  isOwner: (person: string) => boolean;
  /** Full Control given at this very place, so losing it is a real loss and not a side door closing. */
  ownsScope: (scope: string, person: string) => boolean;
  sensitiveScopes: string[];
};

const everyoneEntry = (g: Grant) => g.principal === EEEU || g.principal === EVERYONE;

export function rules(t: Tenant, r: Reach, c: Context): Rules {
  const site = r.site.name;
  const audience = (f: { audience: string }) => f.audience || r.site.team;
  const owners = new Set<string>(), ownerAt = new Map<string, Set<string>>();
  for (const g of t.access)
    if (g.site === site && g.role === "Full Control" && !isLink(g) && !everyoneEntry(g))
      for (const p of expand(t, g.principal)) { owners.add(p); ownerAt.set(g.scope, (ownerAt.get(g.scope) ?? new Set()).add(p)); }
  const keptAt = new Map<string, Set<string>>();
  const isKept = (scope: string, person: string) => {
    let s = keptAt.get(scope);
    if (!s) keptAt.set(scope, (s = new Set(t.people.map((p) => p.name).filter((p) => c.answers[answerKey(site, scope, p)] === "keep"))));
    return s.has(person);
  };
  const sensitive = r.files.filter((f) => f.sensitive);
  const cache = new Map<string, Set<string>>();
  const meant = (scope: string) => {
    let s = cache.get(scope);
    if (!s) {
      s = new Set(owners);
      for (const f of sensitive) if (r.scopeOf(f.path) === scope) for (const p of expand(t, audience(f))) s.add(p);
      for (const p of t.people) if (isKept(scope, p.name)) s.add(p.name);
      cache.set(scope, s);
    }
    return s;
  };
  return { audience, isKept, meant, isOwner: (p) => owners.has(p), ownsScope: (s, p) => !!ownerAt.get(s)?.has(p), sensitiveScopes: [...new Set(sensitive.map((f) => r.scopeOf(f.path)))].sort() };
}

const ORDER: Action["type"][] = ["grant", "revoke", "hide", "restrict", "label", "unlink"];

export const inOrder = (a: Action[]) => a.sort((x, y) => ORDER.indexOf(x.type) - ORDER.indexOf(y.type));

/** Turns the controls chosen for a site into single steps: people in first, wide access out, links last. */
export function buildActions(t: Tenant, site: string, controls: Control[], c: Context): Action[] {
  const r = reach(t, site), q = rules(t, r, c), has = (x: Control) => controls.includes(x);
  const out: Action[] = [];
  const rows = t.access.filter((g) => g.site === site);
  const sensitive = r.files.filter((f) => f.sensitive);
  const tooWide = (g: Grant) =>
    !isLink(g) && q.sensitiveScopes.includes(g.scope) && (everyoneEntry(g) || g.role !== "Full Control") &&
    [...expand(t, g.principal)].some((p) => !q.meant(g.scope).has(p));
  const wideLinks = rows.filter((g) => isLink(g) && sensitive.some((f) => covers(g.scope, f.path)));

  if (has("grant")) for (const scope of q.sensitiveScopes) {
    const here = rows.filter((g) => g.scope === scope && !isLink(g));
    const going = [...here.filter(tooWide), ...wideLinks.filter((l) => sensitive.some((f) => covers(l.scope, f.path) && r.scopeOf(f.path) === scope))];
    if (!going.length) continue;
    const staying = new Set(here.filter((g) => !tooWide(g)).flatMap((g) => [...expand(t, g.principal)]));
    const role = ROLES[Math.min(2, Math.max(...going.map((g) => ROLES.indexOf(g.role))))];
    const groups = new Set(sensitive.filter((f) => r.scopeOf(f.path) === scope).map(q.audience));
    for (const g of groups) if ([...expand(t, g)].some((p) => !staying.has(p))) {
      out.push({ type: "grant", site, scope, principal: g, role });
      for (const p of expand(t, g)) staying.add(p);
    }
    for (const p of t.people) if (q.isKept(scope, p.name) && !staying.has(p.name)) out.push({ type: "grant", site, scope, principal: p.name, role: "Read" });
  }
  // An entry in a SharePoint group is taken out once. That counts as a site level step when the group is used there.
  const goingWide = rows.filter(tooWide);
  const once = (g: Grant) => !g.via || g === (goingWide.find((x) => x.via === g.via && x.principal === g.principal && x.scope === "/")
    ?? goingWide.find((x) => x.via === g.via && x.principal === g.principal));
  for (const g of goingWide) if (once(g) && has(g.scope === "/" ? "root" : "folders")) out.push({ type: "revoke", site, grant: g });
  if (has("folders")) for (const g of wideLinks) out.push({ type: "unlink", site, grant: g });
  if (has("hide") && r.site.kind === "site") out.push({ type: "hide", site });
  if (has("restrict")) out.push({ type: "restrict", site, group: r.site.team });
  if (has("label")) for (const f of sensitive) if (f.label !== NO_COPILOT) out.push({ type: "label", site, path: f.path, old: f.label });
  return inOrder(out);
}

const same = (a: Grant, b: Grant) => a.scope === b.scope && a.via === b.via && a.principal === b.principal && a.role === b.role && a.linkId === b.linkId;

/** Returns the tenant after one step, and whether the step found anything to change. */
export function apply(t: Tenant, a: Action): { tenant: Tenant; changed: boolean } {
  const onSite = (g: Grant) => g.site === a.site;
  const swapSite = (patch: object) => ({ ...t, sites: t.sites.map((s) => (s.name === a.site ? { ...s, ...patch } : s)) });
  switch (a.type) {
    case "grant": {
      const g: Grant = { site: a.site, scope: a.scope, via: "", principal: a.principal, role: a.role, linkId: "", redeemed: [] };
      if (t.access.some((x) => onSite(x) && same(x, g))) return { tenant: t, changed: false };
      return { tenant: { ...t, access: [...t.access, g] }, changed: true };
    }
    case "revoke":
    case "unlink": {
      // A person or group sits in a SharePoint group once, so taking it out removes it wherever that group is used.
      const gone = (g: Grant) => onSite(g) && (a.grant.via ? g.via === a.grant.via && g.principal === a.grant.principal : same(g, a.grant));
      const access = t.access.filter((g) => !gone(g));
      return { tenant: { ...t, access }, changed: access.length < t.access.length };
    }
    case "hide": return { tenant: swapSite({ hidden: true }), changed: true };
    case "restrict": return { tenant: swapSite({ restrictedTo: a.group }), changed: true };
    case "label": {
      const hit = t.files.some((f) => f.site === a.site && f.path === a.path);
      return { tenant: { ...t, files: t.files.map((f) => (f.site === a.site && f.path === a.path ? { ...f, label: NO_COPILOT } : f)) }, changed: hit };
    }
  }
}

const at = (scope: string) => (scope === "/" ? "the whole site" : scope);
export function describe(a: Action): string {
  switch (a.type) {
    case "grant": return `Give ${a.principal} ${a.role} on ${at(a.scope)}`;
    case "revoke": return a.grant.via
      ? `Take ${a.grant.principal} out of the SharePoint group ${a.grant.via}`
      : `Remove ${a.grant.principal} (${a.grant.role}) from ${at(a.grant.scope)}`;
    case "hide": return "Hide the site from Copilot and organization-wide search";
    case "restrict": return `Limit the site to the group ${a.group}`;
    case "label": return `Label ${a.path} "${NO_COPILOT}"${a.old ? ` (was "${a.old}")` : ""}`;
    case "unlink": return `Delete the ${a.grant.principal.toLowerCase()} on ${at(a.grant.scope)}`;
  }
}
