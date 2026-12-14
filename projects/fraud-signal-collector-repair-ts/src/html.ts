export interface El {
  tag: string;
  attrs: Record<string, string>;
  children: El[];
  parent: El | null;
  own: string;
}

const VOID = new Set(["img", "br", "meta", "input", "link", "hr"]);
const TOKEN = /<!--[\s\S]*?-->|<(\/?)([a-zA-Z][\w-]*)([^>]*?)(\/?)>|([^<]+)/g;
const ATTR = /([\w:-]+)(?:\s*=\s*(?:"([^"]*)"|'([^']*)'))?/g;

const unescape = (s: string): string => s.replaceAll("&amp;", "&");

export function parse(html: string): El {
  const root: El = { tag: "#root", attrs: {}, children: [], parent: null, own: "" };
  let cur = root;
  for (const m of html.matchAll(TOKEN)) {
    if (m[5] !== undefined) {
      cur.own += unescape(m[5]);
    } else if (m[2]) {
      const tag = m[2].toLowerCase();
      if (m[1]) {
        for (let e: El | null = cur; e && e !== root; e = e.parent) {
          if (e.tag === tag) {
            cur = e.parent ?? root;
            break;
          }
        }
        continue;
      }
      const attrs: Record<string, string> = {};
      for (const a of m[3].matchAll(ATTR)) attrs[a[1]] = unescape(a[2] ?? a[3] ?? "");
      const el: El = { tag, attrs, children: [], parent: cur, own: "" };
      cur.children.push(el);
      if (!VOID.has(tag) && !m[4]) cur = el;
    }
  }
  return root;
}

export const text = (e: El): string => (e.own + e.children.map(text).join(" ")).replace(/\s+/g, " ").trim();

export function descendants(e: El): El[] {
  return e.children.flatMap((c) => [c, ...descendants(c)]);
}

const classes = (e: El): string[] => (e.attrs.class ?? "").split(/\s+/).filter(Boolean);

function matchesPart(e: El, part: string): boolean {
  const m = /^([a-zA-Z][\w-]*)?((?:\.[\w-]+)*)((?:\[[^\]]+\])*)$/.exec(part);
  if (!m) return false;
  if (m[1] && e.tag !== m[1].toLowerCase()) return false;
  const have = classes(e);
  for (const c of m[2].split(".").filter(Boolean)) if (!have.includes(c)) return false;
  for (const a of m[3].matchAll(/\[([\w:-]+)(?:=([^\]]*))?\]/g)) {
    if (!(a[1] in e.attrs)) return false;
    if (a[2] !== undefined && e.attrs[a[1]] !== a[2]) return false;
  }
  return true;
}

export function select(scope: El, selector: string): El[] {
  const parts = selector.trim().split(/\s+/);
  return descendants(scope).filter((e) => {
    if (!matchesPart(e, parts[parts.length - 1])) return false;
    let i = parts.length - 2;
    for (let a = e.parent; i >= 0 && a && a !== scope.parent; a = a.parent) if (matchesPart(a, parts[i])) i--;
    return i < 0;
  });
}
