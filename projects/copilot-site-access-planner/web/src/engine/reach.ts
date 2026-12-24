import { ANYONE_LINK, covers, expand, isLink, NO_COPILOT, type File, type Grant, type Site, type Tenant } from "./tenant";

export type Reach = {
  site: Site;
  files: File[];
  /** The place whose permissions apply to a path: the nearest folder or file with its own, else the site. */
  scopeOf: (path: string) => string;
  /** Who can open a path, with the way in. */
  opens: (path: string) => ReadonlyMap<string, string>;
  copilotReads: (f: { label: string }) => boolean;
  links: Grant[];
};

const place = (scope: string) => (scope === "/" ? "the whole site" : scope);

export function reach(t: Tenant, siteName: string): Reach {
  const site = t.sites.find((s) => s.name === siteName)!;
  const rows = t.access.filter((g) => g.site === siteName);
  const grants = rows.filter((g) => !isLink(g)), links = rows.filter(isLink);
  const scopes = [...new Set(grants.map((g) => g.scope))].sort((a, b) => b.length - a.length);
  const scopeOf = (path: string) => scopes.find((s) => covers(s, path)) ?? "/";
  const allowed = site.restrictedTo ? expand(t, site.restrictedTo) : null;
  const cache = new Map<string, Map<string, string>>();

  const opens = (path: string) => {
    const scope = scopeOf(path), covering = links.filter((l) => covers(l.scope, path));
    const key = `${scope}\n${covering.map((l) => l.linkId).join()}`;
    let who = cache.get(key);
    if (who) return who;
    who = new Map();
    const add = (p: string, how: string) => { if (!who!.has(p) && (!allowed || allowed.has(p))) who!.set(p, how); };
    for (const g of grants) if (g.scope === scope) {
      const how = `${g.principal}${g.via ? ` in ${g.via}` : ""}, ${g.role} on ${place(scope)}`;
      for (const p of expand(t, g.principal)) add(p, how);
    }
    for (const l of covering) for (const p of l.redeemed) add(p, `an ${l.principal.toLowerCase()} they used on ${place(l.scope)}`);
    cache.set(key, who);
    return who;
  };
  return {
    site, files: t.files.filter((f) => f.site === siteName), scopeOf, opens,
    copilotReads: (f) => !site.hidden && f.label !== NO_COPILOT,
    links: allowed ? [] : links,
  };
}

export const linkText = (l: Grant) =>
  l.principal === ANYONE_LINK ? "opens for anyone who has the address, without sign-in" : "opens for any employee who gets the address";
