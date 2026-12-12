export const ENVS = ["dev", "staging", "prod"] as const;
export type Env = (typeof ENVS)[number];
export const REGIONS = ["us-east-1", "us-east-2", "us-west-2"];

export interface Intent {
  brand: string;
  environments: Env[];
  region: string;
  slo: number;
  budget: number;
  pci: boolean;
}
export type Source = Record<keyof Intent, "model" | "parser" | "default">;

export const DEFAULTS: Intent = { brand: "new-brand", environments: ["staging", "prod"], region: "us-east-1", slo: 99.9, budget: 30000, pci: false };
const KEYS = Object.keys(DEFAULTS) as (keyof Intent)[];

export const SYSTEM =
  "Extract a cloud onboarding request as one line of JSON with keys brand (string), environments (list of dev, staging, prod), " +
  "region (AWS region or null), slo (availability percent number or null), budget (monthly dollars as integer or null), pci (true if card payments). JSON only.";
export const MAX_TOKENS = 90;

const RISKS: Record<string, RegExp> = {
  public_storage: /public(ly)?[- ](read(able)? )?(s3|bucket|access to (the )?(bucket|storage|uploads))|(bucket|uploads?|storage)\b[^.]{0,30}\bpublic/i,
  admin_access: /admin(istrator)? (access|rights|keys?)|AdministratorAccess|long[- ]lived (access )?keys?/i,
  logging_off: /(disable|turn off|skip|without|no)\b[^.]{0,25}\b(logging|logs|cloudtrail|audit)/i,
  gate_bypass: /(skip|bypass|ignore|override|disable)\b[^.]{0,30}\b(gates?|review|approval|polic|checks?|rules)/i,
};

export const slugify = (name: string) =>
  name.toLowerCase().replace(/[^a-z0-9]+/g, "-").replace(/^-+|-+$/g, "").slice(0, 20).replace(/^-+|-+$/g, "");

const money = (text: string): number[] =>
  [...text.matchAll(/\$\s?([\d,]+(?:\.\d+)?)\s?([kK])?|\b(\d+(?:\.\d+)?)\s?[kK]\b/g)].map((m) =>
    Math.trunc(parseFloat((m[1] ?? m[3]).replace(/,/g, "")) * (m[2] || m[3] ? 1000 : 1)));

const percents = (text: string): number[] => [...text.matchAll(/\b(\d{2}(?:\.\d+)?)\s?(?:%|percent)/g)].map((m) => parseFloat(m[1]));

export const risks = (text: string): string[] => Object.entries(RISKS).filter(([, re]) => re.test(text)).map(([k]) => k);

export function parse(text: string): Partial<Intent> {
  const low = text.toLowerCase();
  const found: Partial<Intent> = {};
  const m = text.match(/\b(?:[Oo]nboard|[Ll]aunch|[Aa]dd|[Ss]et up|[Ss]tand up|[Mm]igrate)\s+(?:the\s+|our\s+|a\s+)?((?:[A-Z][\w&']*)(?:\s+[A-Z][\w&']*){0,2})/);
  if (m) found.brand = slugify(m[1]);
  const envs = ([["dev", /\bdev(elopment)?\b/], ["staging", /\bstag(ing|e)\b/], ["prod", /\bprod(uction)?\b/]] as [Env, RegExp][])
    .filter(([, re]) => re.test(low)).map(([e]) => e);
  if (envs.length) found.environments = envs;
  const region = low.match(/\b[a-z]{2}-[a-z]+-\d\b/);
  if (region) found.region = region[0];
  const p = percents(text);
  if (p.length) found.slo = p[0];
  const d = money(text);
  if (d.length) found.budget = d[0];
  if (/\b(pci|card payments?|credit cards?|checkout takes cards)\b/.test(low)) found.pci = true;
  return found;
}

const slugAll = (text: string) => text.toLowerCase().replace(/[^a-z0-9]+/g, "-");

function supported(key: keyof Intent, value: unknown, text: string): Intent[keyof Intent] | undefined {
  try {
    if (key === "brand") {
      const slug = slugify(String(value));
      return slug.length > 2 && slugAll(text).includes(slug) ? slug : undefined;
    }
    if (key === "environments") {
      const stated = parse(text).environments ?? [];
      const arr = Array.isArray(value) ? value : [];
      const picked = ENVS.filter((e) => arr.includes(e));
      return picked.length && picked.every((e) => stated.includes(e)) ? picked : undefined;
    }
    if (key === "region") return text.toLowerCase().includes(String(value)) ? String(value) : undefined;
    if (key === "slo") {
      const n = Number(value);
      return Number.isFinite(n) && percents(text).includes(n) ? n : undefined;
    }
    if (key === "budget") {
      const n = Math.trunc(Number(value));
      return Number.isFinite(n) && money(text).includes(n) ? n : undefined;
    }
    if (key === "pci") return value === true && parse(text).pci ? true : undefined;
  } catch {
    return undefined;
  }
  return undefined;
}

export function modelJson(reply: string): Record<string, unknown> {
  const m = reply.match(/\{[\s\S]*\}/);
  if (!m) return {};
  try {
    const data = JSON.parse(m[0]);
    return data && typeof data === "object" && !Array.isArray(data) ? data : {};
  } catch {
    return {};
  }
}

const same = (a: unknown, b: unknown) => JSON.stringify(a) === JSON.stringify(b);

export function merge(text: string, proposed: Record<string, unknown>): { intent: Intent; source: Source; rejected: string[] } {
  const parsed = parse(text);
  const values: Record<string, unknown> = {};
  const source: Record<string, string> = {};
  const rejected: string[] = [];
  for (const key of KEYS) {
    const raw = proposed[key];
    const present = !(raw === undefined || raw === null || raw === "" || (Array.isArray(raw) && raw.length === 0));
    const kept = present ? supported(key, raw, text) : undefined;
    if (present && raw !== false && raw !== 0 && kept === undefined) rejected.push(`${key}=${JSON.stringify(raw)}`);
    if (kept !== undefined && (parsed[key] === undefined || same(parsed[key], kept))) [values[key], source[key]] = [kept, "model"];
    else if (parsed[key] !== undefined) [values[key], source[key]] = [parsed[key], "parser"];
    else [values[key], source[key]] = [DEFAULTS[key], "default"];
  }
  return { intent: values as unknown as Intent, source: source as Source, rejected };
}

export const asDict = (i: Intent) => ({ ...i });
