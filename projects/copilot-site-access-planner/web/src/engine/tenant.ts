export type Person = { name: string; email: string; kind: "member" | "guest" };
export type Group = { name: string; members: string[] };
export type Site = {
  name: string; url: string; kind: "site" | "onedrive"; team: string; items: number;
  ownerActive: boolean; holdsSensitive: boolean; hidden: boolean; restrictedTo: string | null;
};
export type File = { site: string; path: string; list: string; itemId: string; sensitive: string; label: string; audience: string };
export type Grant = {
  site: string; scope: string; via: string; principal: string; role: string; linkId: string; redeemed: string[];
};
export type Use = { person: string; site: string; path: string; daysAgo: number };
export type Tenant = { people: Person[]; groups: Group[]; sites: Site[]; files: File[]; access: Grant[]; activity: Use[] };

export const EEEU = "Everyone except external users";
export const EVERYONE = "Everyone";
export const ORG_LINK = "Organization link";
export const ANYONE_LINK = "Anyone link";
export const NO_COPILOT = "No Copilot";
export const ROLES = ["Read", "Contribute", "Edit", "Full Control"];

export const HEADERS = {
  people: "person,email,kind",
  groups: "group,member",
  sites: "site,url,kind,team,items,owner,holds_sensitive",
  files: "site,path,list,item_id,sensitive,label,audience",
  access: "site,scope,via,principal,role,link_id,redeemed",
  activity: "person,site,path,days_ago",
} as const;
export type Section = keyof typeof HEADERS;
const SECTIONS = Object.keys(HEADERS) as Section[];
export const LIMITS = { chars: 1_000_000, people: 1000, files: 500, sites: 60, pairs: 100_000 };

export const isLink = (g: Grant) => g.principal === ORG_LINK || g.principal === ANYONE_LINK;
export const covers = (scope: string, path: string) => scope === "/" || path === scope || path.startsWith(scope + "/");

const readable = (url: string) => { try { return !!decodeURIComponent(new URL(url).pathname); } catch { return false; } };

export function splitCsv(line: string): string[] {
  const out: string[] = [];
  let cell = "", quoted = false;
  for (let i = 0; i < line.length; i++) {
    const c = line[i];
    if (quoted && c === '"' && line[i + 1] === '"') { cell += '"'; i++; }
    else if (c === '"') quoted = !quoted;
    else if (c === "," && !quoted) { out.push(cell.trim()); cell = ""; }
    else cell += c;
  }
  out.push(cell.trim());
  return out;
}

type Row = { line: number; cells: string[] };

export function parseTenant(text: string): { tenant: Tenant | null; errors: string[] } {
  const errors: string[] = [];
  const err = (line: number, msg: string) => errors.push(`line ${line}: ${msg}`);
  if (text.length > LIMITS.chars) return { tenant: null, errors: ["The export is over 1 MB. Export fewer sites at a time."] };

  const rows: Partial<Record<Section, Row[]>> = {};
  let current: Section | null = null;
  let headerDue = false;
  text.replace(/^\uFEFF/, "").split(/\r\n|\n|\r/).forEach((raw, i) => {
    const line = i + 1, s = raw.trim();
    if (!s) return;
    const mark = /^\[(\w+)\]$/.exec(s);
    if (mark) {
      const name = mark[1].toLowerCase();
      if (!SECTIONS.includes(name as Section)) { err(line, `unknown section [${mark[1]}]`); current = null; return; }
      current = name as Section;
      rows[current] ??= [];
      headerDue = true;
      return;
    }
    if (!current) { if (!errors.length) err(line, "text before the first section, expected [people]"); return; }
    if (headerDue) {
      headerDue = false;
      if (splitCsv(s).join(",").toLowerCase() !== HEADERS[current]) err(line, `[${current}] needs the header ${HEADERS[current]}`);
      return;
    }
    const cells = splitCsv(s), want = HEADERS[current].split(",").length;
    if (cells.length !== want) { err(line, `[${current}] needs ${want} columns, this row has ${cells.length}`); return; }
    rows[current]!.push({ line, cells });
  });
  for (const s of SECTIONS) if (!rows[s]) errors.push(`section [${s}] is missing`);
  if (errors.length) return { tenant: null, errors };

  const get = (s: Section) => rows[s]!;
  const people: Person[] = [], names = new Set<string>();
  for (const { line, cells: [name, email, kind] } of get("people")) {
    if (!name) err(line, "person is empty");
    else if (names.has(name)) err(line, `person "${name}" is listed twice`);
    if (!email) err(line, `email of "${name}" is empty`);
    if (kind !== "member" && kind !== "guest") err(line, `kind must be member or guest, not "${kind}"`);
    names.add(name);
    people.push({ name, email, kind: kind as Person["kind"] });
  }

  const byGroup = new Map<string, string[]>();
  for (const { line, cells: [group, member] } of get("groups")) {
    if (!group || !member) { err(line, "group and member are both needed"); continue; }
    if (names.has(group)) err(line, `"${group}" is both a person and a group`);
    byGroup.set(group, [...(byGroup.get(group) ?? []), member]);
  }
  for (const { line, cells: [, member] } of get("groups"))
    if (member && !names.has(member) && !byGroup.has(member)) err(line, `member "${member}" is neither a person nor a group`);
  const groups = [...byGroup].map(([name, members]) => ({ name, members }));

  const sites: Site[] = [];
  const siteNames = new Set<string>();
  const yesNo = (line: number, col: string, v: string) => {
    if (v !== "yes" && v !== "no") err(line, `${col} must be yes or no, not "${v}"`);
    return v === "yes";
  };
  for (const { line, cells: [name, url, kind, team, items, owner, holds] } of get("sites")) {
    if (!name || siteNames.has(name)) err(line, name ? `site "${name}" is listed twice` : "site is empty");
    siteNames.add(name);
    if (!/^https:\/\/[^\s'"]+$/.test(url) || !readable(url)) err(line, `url must be a full address that starts with https:// and holds no spaces or quotes`);
    if (kind !== "site" && kind !== "onedrive") err(line, `kind must be site or onedrive, not "${kind}"`);
    if (!byGroup.has(team)) err(line, `team "${team}" is not a group in [groups]`);
    if (!/^\d+$/.test(items)) err(line, `items must be a whole number, not "${items}"`);
    sites.push({
      name, url, kind: kind as Site["kind"], team, items: Number(items), ownerActive: yesNo(line, "owner", owner),
      holdsSensitive: yesNo(line, "holds_sensitive", holds), hidden: false, restrictedTo: null,
    });
  }

  const needSite = (line: number, site: string) => { if (!siteNames.has(site)) err(line, `site "${site}" is not in [sites]`); };
  const files: File[] = [], paths = new Set<string>();
  for (const { line, cells: [site, path, list, itemId, sensitive, label, audience] } of get("files")) {
    needSite(line, site);
    if (!/^\/.*[^/]$/.test(path)) err(line, `path must start with / and name a file, not "${path}"`);
    if (paths.has(site + path)) err(line, `file "${path}" is listed twice`);
    paths.add(site + path);
    if (!/^\d+$/.test(itemId)) err(line, `item_id must be a whole number, not "${itemId}"`);
    if (audience && !byGroup.has(audience)) err(line, `audience "${audience}" is not a group in [groups]`);
    files.push({ site, path, list, itemId, sensitive, label, audience });
  }

  const access: Grant[] = [];
  for (const { line, cells: [site, scope, via, principal, role, linkId, redeemed] } of get("access")) {
    needSite(line, site);
    if (scope !== "/" && !/^\/.*[^/]$/.test(scope)) err(line, `scope must be / or a path, not "${scope}"`);
    if (!ROLES.includes(role)) err(line, `role must be one of ${ROLES.join(", ")}, not "${role}"`);
    const g: Grant = { site, scope, via, principal, role, linkId, redeemed: redeemed ? redeemed.split(";").map((x) => x.trim()).filter(Boolean) : [] };
    if (isLink(g)) {
      if (!linkId) err(line, "a sharing link needs a link_id");
      for (const p of g.redeemed) if (!names.has(p)) err(line, `redeemed by "${p}", who is not in [people]`);
    } else if (principal !== EEEU && principal !== EVERYONE && !names.has(principal) && !byGroup.has(principal))
      err(line, `principal "${principal}" is not a person, a group or one of the everyone entries`);
    access.push(g);
  }

  // Sharing gives a file or folder its own copy of the permissions it had. An export that lists only the link gets that copy here.
  const near = (site: string, scope: string) => access.filter((g) => g.site === site && !isLink(g) && covers(g.scope, scope)).reduce((m, g) => (g.scope.length > m.length ? g.scope : m), "/");
  for (const l of access.filter(isLink).sort((a, b) => a.scope.length - b.scope.length)) {
    const from = near(l.site, l.scope), on = (g: Grant) => g.site === l.site && !isLink(g);
    if (from !== l.scope && !access.some((g) => on(g) && g.scope === l.scope))
      access.push(...access.filter((g) => on(g) && g.scope === from).map((g) => ({ ...g, scope: l.scope })));
  }

  const activity: Use[] = [];
  for (const { line, cells: [person, site, path, daysAgo] } of get("activity")) {
    needSite(line, site);
    if (!names.has(person)) err(line, `person "${person}" is not in [people]`);
    if (siteNames.has(site) && !paths.has(site + path)) err(line, `file "${path}" is not in [files]`);
    if (!/^\d+$/.test(daysAgo)) err(line, `days_ago must be a whole number, not "${daysAgo}"`);
    activity.push({ person, site, path, daysAgo: Number(daysAgo) });
  }
  if (!people.length) errors.push("[people] has no rows");
  if (!sites.length) errors.push("[sites] has no rows");
  if (!groups.length) errors.push("[groups] has no rows");
  if (people.length > LIMITS.people || files.length > LIMITS.files || sites.length > LIMITS.sites)
    errors.push(`At most ${LIMITS.people} people, ${LIMITS.files} files and ${LIMITS.sites} sites fit in one plan.`);
  else if (people.length * files.length > LIMITS.pairs) errors.push("People times files may be at most 100,000 in one plan. Export fewer sites at a time.");
  return errors.length ? { tenant: null, errors } : { tenant: { people, groups, sites, files, access, activity }, errors };
}

const expanded = new WeakMap<Group[], Map<string, ReadonlySet<string>>>();

/** Everyone a principal stands for, following groups inside groups. */
export function expand(t: Tenant, principal: string): ReadonlySet<string> {
  let cache = expanded.get(t.groups);
  if (!cache) expanded.set(t.groups, (cache = new Map()));
  const hit = cache.get(principal);
  if (hit) return hit;
  const out = new Set<string>();
  if (principal === EVERYONE || principal === EEEU) {
    for (const p of t.people) if (principal === EVERYONE || p.kind === "member") out.add(p.name);
  } else {
    const byName = new Map(t.groups.map((g) => [g.name, g.members]));
    const seen = new Set<string>(), todo = [principal];
    while (todo.length) {
      const x = todo.pop()!;
      if (seen.has(x)) continue;
      seen.add(x);
      const members = byName.get(x);
      if (members) todo.push(...members); else out.add(x);
    }
  }
  cache.set(principal, out);
  return out;
}
