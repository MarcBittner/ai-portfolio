import { type Canonical, type Doc, FeedError } from "./types.js";

export const SOURCES = ["feed-a", "feed-b", "feed-c"] as const;
export type Source = (typeof SOURCES)[number];

const need = (src: string, o: any, path: string): any => {
  const v = path.split(".").reduce((x, k) => (x == null ? undefined : x[k]), o);
  if (v === undefined || v === null || v === "") throw new FeedError(src, `schema drift: missing \`${path}\``);
  return v;
};
const num = (src: string, v: unknown, what: string) => {
  const n = Number(v);
  if (!Number.isFinite(n) || n < 0) throw new FeedError(src, `bad number in ${what}`);
  return n;
};
const KINDS = new Set(["paystub", "bank_statement", "id"]);
const kind = (src: string, k: string): Doc["kind"] => {
  const v = k.toLowerCase();
  if (!KINDS.has(v)) throw new FeedError(src, `unknown document kind \`${k}\``);
  return v as Doc["kind"];
};

// Feed A: JSON webhook, camel/snake mix, income per month.
function feedA(raw: string): Canonical {
  const o = JSON.parse(raw);
  need("feed-a", o, "event");
  return {
    source: "feed-a",
    externalId: String(need("feed-a", o, "id")),
    property: String(need("feed-a", o, "property.code")),
    unit: String(need("feed-a", o, "property.unit")),
    applicant: `${need("feed-a", o, "applicant.first")} ${need("feed-a", o, "applicant.last")}`,
    email: String(need("feed-a", o, "applicant.email")).toLowerCase(),
    monthlyIncome: num("feed-a", need("feed-a", o, "monthly_income"), "monthly_income"),
    docs: (o.documents ?? []).map((d: any) => ({
      kind: kind("feed-a", need("feed-a", d, "type")),
      hash: String(need("feed-a", d, "sha")),
      tool: String(d.producer ?? ""),
      created: String(need("feed-a", d, "created")),
      modified: String(d.modified ?? d.created),
      gross: d.fields?.gross, deductions: d.fields?.deductions, net: d.fields?.net,
    })),
  };
}

// Feed B: nested PascalCase envelope, annual income, property and unit in one string.
function feedB(raw: string): Canonical {
  const o = JSON.parse(raw);
  const a = need("feed-b", o, "LeaseApp");
  const [property, unit] = String(need("feed-b", a, "Prop")).split("/");
  if (!unit) throw new FeedError("feed-b", "schema drift: `Prop` is not PROPERTY/UNIT");
  return {
    source: "feed-b",
    externalId: String(need("feed-b", a, "AppId")),
    property, unit,
    applicant: String(need("feed-b", a, "Person.FullName")),
    email: String(need("feed-b", a, "Person.Mail")).toLowerCase(),
    monthlyIncome: Math.round(num("feed-b", need("feed-b", a, "IncomeAnnual"), "IncomeAnnual") / 12),
    docs: (a.Attachments ?? []).map((d: any) => ({
      kind: kind("feed-b", need("feed-b", d, "Kind")),
      hash: String(need("feed-b", d, "Hash")),
      tool: String(d.Tool ?? ""),
      created: String(need("feed-b", d, "Made")),
      modified: String(d.Edited ?? d.Made),
      gross: d.Gross, deductions: d.Ded, net: d.Net,
    })),
  };
}

// Feed C: one pipe-delimited line, documents as kind:hash:tool:created:modified:gross:ded:net joined by ';'.
function feedC(raw: string): Canonical {
  const f = raw.trim().split("|");
  if (f.length !== 7) throw new FeedError("feed-c", `schema drift: expected 7 fields, got ${f.length}`);
  const [id, property, unit, applicant, email, income, docs] = f;
  return {
    source: "feed-c",
    externalId: id, property, unit, applicant, email: email.toLowerCase(),
    monthlyIncome: num("feed-c", income, "income"),
    docs: docs.split(";").filter(Boolean).map((s) => {
      const [k, hash, tool, created, modified, gross, ded, net] = s.split(":");
      const n = (v?: string) => (v ? Number(v) : undefined);
      return { kind: kind("feed-c", k), hash, tool, created, modified: modified || created, gross: n(gross), deductions: n(ded), net: n(net) };
    }),
  };
}

export function parseFeed(source: string, raw: string): Canonical {
  try {
    if (source === "feed-a") return feedA(raw);
    if (source === "feed-b") return feedB(raw);
    if (source === "feed-c") return feedC(raw);
  } catch (e) {
    if (e instanceof SyntaxError) throw new FeedError(source, "payload is not valid JSON");
    if (e instanceof TypeError) throw new FeedError(source, "schema drift: unexpected shape");
    throw e;
  }
  throw new FeedError(source, "unknown feed");
}
