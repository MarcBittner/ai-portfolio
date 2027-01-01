// Decides whether a stolen identity may do one action. Wherever the files leave a doubt, it takes
// the attacker's side and records the doubt, so that a route is shown rather than missed.

export interface Statement {
  Effect?: string;
  Action?: unknown;
  NotAction?: unknown;
  Resource?: unknown;
  NotResource?: unknown;
  Principal?: unknown;
  Condition?: Record<string, Record<string, unknown>>;
}
export interface Policy { item: string; document: { Statement?: unknown } }
export interface Principal {
  key: string;
  kind: "role" | "user";
  name: string;
  arn: string;
  policies: Policy[];
  boundary?: Policy;
}
/** `needs`: each inner list is a set of policies of which any one is enough; all lists must hold. */
export interface Grant { needs: string[][]; assumed: string[] }
type Verdict = { match: boolean; assumed: string[] };

export const list = (v: unknown): string[] => (v === undefined || v === null ? [] : Array.isArray(v) ? v.map(String) : [String(v)]);
export const statements = (document: { Statement?: unknown } | undefined): Statement[] => {
  const s = document?.Statement;
  return (Array.isArray(s) ? s : s ? [s] : []) as Statement[];
};

/** Does the wildcard pattern cover this text? */
export function covers(pattern: string, text: string): boolean {
  let p = 0, t = 0, star = -1, mark = 0;
  while (t < text.length) {
    if (pattern[p] === "*") { star = p++; mark = t; }
    else if (p < pattern.length && (pattern[p] === "?" || pattern[p] === text[t])) { p++; t++; }
    else if (star >= 0) { p = star + 1; t = ++mark; }
    else return false;
  }
  while (pattern[p] === "*") p++;
  return p === pattern.length;
}

/** Is there any name that both wildcard patterns cover? */
export function overlap(a: string, b: string): boolean {
  let row: boolean[] = new Array(b.length + 1).fill(false);
  row[0] = true;
  for (let j = 1; j <= b.length; j++) row[j] = row[j - 1] && b[j - 1] === "*";
  for (let i = 1; i <= a.length; i++) {
    const next: boolean[] = [row[0] && a[i - 1] === "*"];
    for (let j = 1; j <= b.length; j++) {
      const x = a[i - 1], y = b[j - 1];
      next[j] = x === "*" || y === "*" ? row[j] || next[j - 1] || (x === "*" && y === "*" && row[j - 1])
        : row[j - 1] && (x === "?" || y === "?" || x === y);
    }
    row = next;
  }
  return row[b.length];
}

// A name no policy spells out: a pattern covers the whole store only when it covers this one too.
const wholeStore = (resource: string) => resource.replaceAll("*", "\u0001any-object\u0001");

function condition(c: Statement["Condition"], who: Principal): { holds: boolean | null; unknown: string[] } {
  const unknown: string[] = [];
  for (const [operator, tests] of Object.entries(c ?? {})) {
    for (const [key, value] of Object.entries(tests ?? {})) {
      const op = operator.toLowerCase(), k = key.toLowerCase();
      const wanted = list(value).map((v) => v.toLowerCase());
      if ((op === "bool" || op === "boolifexists") && (k === "aws:multifactorauthpresent" || k === "aws:securetransport")) {
        // A console session always carries the MFA key; a machine role's session has none.
        const actual = k === "aws:securetransport" ? "true" : who.kind === "user" ? "false" : undefined;
        const ok = actual === undefined ? op === "boolifexists" : wanted.includes(actual);
        if (!ok) return { holds: false, unknown: [] };
      } else unknown.push(key);
    }
  }
  return { holds: unknown.length ? null : true, unknown };
}

function applies(s: Statement, who: Principal, action: string, resource: string, effect: "Allow" | "Deny"): Verdict {
  const assumed: string[] = [];
  const a = action.toLowerCase();
  const hit = (patterns: string[]) => patterns.some((p) => covers(p.toLowerCase(), a));
  if (s.NotAction !== undefined ? hit(list(s.NotAction)) : !hit(list(s.Action))) return { match: false, assumed };

  const fill = (p: string) => p.replace(/\$\{([^}]*)\}/g, (_, v: string) => {
    if (v.toLowerCase() === "aws:username" && who.kind === "user") return who.name;
    assumed.push(`policy variable ${v}`);
    return effect === "Allow" ? "*" : "\u0002";
  });
  const whole = wholeStore(resource);
  const all = (patterns: string[]) => patterns.map(fill).some((p) => covers(p, whole));
  const part = (patterns: string[]) => patterns.map(fill).some((p) => overlap(p, resource));
  let match: boolean;
  if (s.NotResource !== undefined) match = effect === "Allow" ? !all(list(s.NotResource)) : !part(list(s.NotResource));
  else match = effect === "Allow" ? part(list(s.Resource)) : all(list(s.Resource));
  if (!match) return { match, assumed };

  const c = condition(s.Condition, who);
  if (c.holds === false) return { match: false, assumed: [] };
  for (const key of c.unknown) assumed.push(`condition ${key}`);
  return { match: effect === "Allow" ? true : c.holds === true && !assumed.length, assumed };
}

export function allowed(who: Principal, action: string, resource: string): Grant | null {
  const assumed = new Set<string>();
  const from: string[] = [];
  const sure: string[] = [];
  const doubts: string[] = [];
  const everything = who.boundary ? [...who.policies, who.boundary] : who.policies;
  for (const p of everything) {
    for (const s of statements(p.document)) {
      if (s.Effect !== "Deny") continue;
      const v = applies(s, who, action, resource, "Deny");
      if (v.match) return null;
      v.assumed.forEach((x) => assumed.add(`${x} on a deny in ${p.item} taken as not stopping it`));
    }
  }
  for (const p of who.policies) {
    for (const s of statements(p.document)) {
      if (s.Effect !== "Allow") continue;
      const v = applies(s, who, action, resource, "Allow");
      if (!v.match) continue;
      if (!from.includes(p.item)) from.push(p.item);
      if (!v.assumed.length) sure.push(p.item);
      v.assumed.forEach((x) => doubts.push(`${x} in ${p.item} taken as met`));
    }
  }
  if (!from.length) return null;
  if (!sure.length) doubts.forEach((x) => assumed.add(x));
  if (who.boundary) {
    const inside = statements(who.boundary.document).filter((s) => s.Effect === "Allow")
      .map((s) => applies(s, who, action, resource, "Allow")).filter((v) => v.match);
    if (!inside.length) return null;
    if (inside.every((v) => v.assumed.length)) inside.forEach((v) => v.assumed.forEach((x) => assumed.add(`${x} in the boundary taken as met`)));
  }
  return { needs: [from], assumed: [...assumed] };
}

/** May `who` take on a role with this trust policy? A role that names `who` directly needs no policy of its own. */
export function trusts(trust: { Statement?: unknown } | undefined, who: Principal, account: string): { direct: boolean; assumed: string[] } | null {
  let found: { direct: boolean; assumed: string[] } | null = null;
  for (const s of statements(trust)) {
    if (!list(s.Action).some((a) => covers(a.toLowerCase(), "sts:assumerole"))) continue;
    const p = s.Principal as unknown;
    const names = p === "*" ? ["*"] : list((p as { AWS?: unknown } | undefined)?.AWS);
    const direct = names.some((n) => n === who.arn || n === "*");
    const viaAccount = names.some((n) => n === account || n.endsWith(`:iam::${account}:root`));
    if (!direct && !viaAccount) continue;
    const c = condition(s.Condition, who);
    if (s.Effect === "Deny") { if (c.holds === true) return null; continue; }
    if (c.holds === false) continue;
    const assumed = c.unknown.map((k) => `condition ${k} in the trust policy taken as met`);
    if (!found || (direct && !found.direct)) found = { direct, assumed };
  }
  return found;
}
