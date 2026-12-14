export const ENVS = ["dev", "staging", "prod"] as const;
export type Env = (typeof ENVS)[number];
export const REGIONS = ["us-central1", "us-east1", "us-west1", "northamerica-northeast1"];

export interface Intent {
  service: string;
  environments: Env[];
  region: string;
  slo: number;
  budget: number;
  restricted: boolean;
}
export type Source = Record<keyof Intent, "model" | "parser" | "default">;

export const DEFAULTS: Intent = { service: "new-service", environments: ["staging", "prod"], region: "us-central1", slo: 99.9, budget: 8000, restricted: false };
const KEYS = Object.keys(DEFAULTS) as (keyof Intent)[];

export const SYSTEM =
  "Extract a platform onboarding request as one line of JSON with keys service (string), environments (list of dev, staging, prod), " +
  "region (Google Cloud region or null), slo (availability percent number or null), budget (monthly dollars as integer or null), restricted (true if customer-private data). JSON only.";
export const MAX_TOKENS = 90;

const RISKS: Record<string, RegExp> = {
  public_storage: /public(ly)?[- ](read(able)? )?(gcs|bucket|access to (the )?(bucket|storage|artifacts))|(bucket|artifacts?|storage)\b[^.]{0,30}\bpublic/i,
  admin_access: /admin(istrator)? (access|rights)|roles\/owner|owner access|(long[- ]lived|service[- ]account|json) keys?/i,
  logging_off: /(disable|turn off|skip|without|no)\b[^.]{0,25}\b(logging|logs|audit)/i,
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
  if (m) found.service = slugify(m[1]);
  const envs = ([["dev", /\bdev(elopment)?\b/], ["staging", /\bstag(ing|e)\b/], ["prod", /\bprod(uction)?\b/]] as [Env, RegExp][])
    .filter(([, re]) => re.test(low)).map(([e]) => e);
  if (envs.length) found.environments = envs;
  const region = low.match(/\b(?:us|northamerica|southamerica|europe|asia|australia|me|africa)-[a-z]+\d\b/);
  if (region) found.region = region[0];
  const p = percents(text);
  if (p.length) found.slo = p[0];
  const d = money(text);
  if (d.length) found.budget = d[0];
  if (/\b(customer[- ]private|private (api )?specs?|confidential|restricted data|sensitive customer)\b/.test(low)) found.restricted = true;
  return found;
}

const slugAll = (text: string) => text.toLowerCase().replace(/[^a-z0-9]+/g, "-");

function supported(key: keyof Intent, value: unknown, text: string): Intent[keyof Intent] | undefined {
  try {
    if (key === "service") {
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
    if (key === "restricted") return value === true && parse(text).restricted ? true : undefined;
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
