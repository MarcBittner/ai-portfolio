import type { Offer } from "./data";
import { ACCESS, AGREEMENTS, type Access, type Agreement, type Lot, type Use } from "./engine";

const COLUMNS = ["id", "collection", "years", "articles", "agreement", "access", "partner", "partner_share", "partner_consent", "third_party_figures", "subscription_revenue"];
const NEEDED = ["collection", "articles", "agreement", "access"];
const MAX_ROWS = 200;

export function toCsv(lots: Lot[]): string {
  const cell = (v: string | number | boolean) => {
    const s = typeof v === "boolean" ? (v ? "yes" : "no") : String(v);
    return /[",\n\t]/.test(s) ? `"${s.replaceAll('"', '""')}"` : s;
  };
  const rows = lots.map((l) =>
    [l.id, l.collection, l.years, l.articles, l.agreement, l.access, l.partner, l.partnerShare, l.partnerConsent, l.thirdPartyFigures, l.subscriptionRevenue].map(cell).join(","));
  return [COLUMNS.join(","), ...rows].join("\n");
}

function cells(text: string): string[][] | null {
  const first = text.split("\n", 1)[0];
  const sep = first.includes("\t") ? "\t" : first.includes(";") && !first.includes(",") ? ";" : ",";
  const rows: string[][] = [[""]];
  let quoted = false;
  for (let i = 0; i < text.length; i++) {
    const c = text[i];
    const row = rows[rows.length - 1];
    if (quoted) {
      if (c !== '"') row[row.length - 1] += c;
      else if (text[i + 1] === '"') { row[row.length - 1] += '"'; i++; }
      else quoted = false;
    } else if (c === '"' && row[row.length - 1].trim() === "") { row[row.length - 1] = ""; quoted = true; }
    else if (c === sep) row.push("");
    else if (c === "\n") rows.push([""]);
    else if (c !== "\r") row[row.length - 1] += c;
  }
  return quoted ? null : rows;
}

export function parseLedger(raw: string): { lots: Lot[]; errors: string[] } {
  const text = raw.replace(/^\uFEFF/, "").trim();
  const fail = (...errors: string[]) => ({ lots: [], errors });
  if (!text) return fail("Paste at least a heading row and one block of articles.");
  const rows = cells(text);
  if (!rows) return fail("A quote is opened and never closed. Check the cells with quotation marks.");
  const head = rows[0].map((h) => h.trim().toLowerCase().replace(/[\s-]+/g, "_"));
  const lacks = NEEDED.filter((c) => !head.includes(c));
  if (lacks.length) return fail(`The first row must name these columns: ${NEEDED.join(", ")}. Missing: ${lacks.join(", ")}.`);
  const body = rows.slice(1).map((r, i) => ({ r, n: i + 2 })).filter(({ r }) => r.some((c) => c.trim()));
  if (!body.length) return fail("There is a heading row but no block of articles under it.");
  if (body.length > MAX_ROWS) return fail(`${body.length} rows. The desk takes up to ${MAX_ROWS}: group articles that share the same rights into one row.`);

  const errors: string[] = [];
  const seen = new Set<string>();
  const lots = body.map(({ r, n }): Lot => {
    const get = (c: string) => (head.includes(c) ? (r[head.indexOf(c)] ?? "").trim() : "");
    const bad = (why: string) => errors.push(`Row ${n}: ${why}`);
    const num = (c: string, max: number, needed = false) => {
      const s = get(c).replace(/[$,%\s]/g, "");
      if (!s && !needed) return 0;
      const v = Number(s);
      if (!s || !Number.isFinite(v) || v < 0 || v > max) { bad(`${c} must be a number from 0 to ${max.toLocaleString("en-US")}, not "${get(c)}".`); return 0; }
      return v;
    };
    const oneOf = <T extends string>(c: string, all: readonly T[]) => {
      const v = get(c).toLowerCase() as T;
      if (!all.includes(v)) bad(`${c} must be one of ${all.join(", ")}, not "${get(c)}".`);
      return v;
    };
    const yes = (c: string) => {
      const v = get(c).toLowerCase();
      if (!["", "yes", "no", "true", "false", "1", "0"].includes(v)) bad(`${c} must be yes or no, not "${get(c)}".`);
      return ["yes", "true", "1"].includes(v);
    };
    const id = get("id").slice(0, 40) || `row-${n}`;
    if (seen.has(id)) bad(`the id "${id}" is used twice.`);
    seen.add(id);
    const collection = get("collection").slice(0, 120);
    if (!collection) bad("collection is empty.");
    return {
      id, collection, years: get("years").slice(0, 40) || "all years", articles: Math.round(num("articles", 50_000_000, true)),
      agreement: oneOf<Agreement>("agreement", AGREEMENTS), access: oneOf<Access>("access", ACCESS),
      partner: get("partner").slice(0, 80), partnerShare: num("partner_share", 100), partnerConsent: yes("partner_consent"),
      thirdPartyFigures: yes("third_party_figures"), subscriptionRevenue: num("subscription_revenue", 10_000_000_000),
    };
  });
  return errors.length ? { lots: [], errors } : { lots, errors };
}

/** An offer that names blocks the new ledger lacks now asks for every block, for the same uses. */
export function rescope(offer: Offer, lots: Lot[]): Offer {
  const known = new Set(lots.map((l) => l.id));
  const ids = Object.keys(offer.asked.scope);
  if (ids.every((id) => known.has(id))) return offer;
  const uses = [...new Set(ids.flatMap((id) => offer.asked.scope[id]))] as Use[];
  return { ...offer, asked: { ...offer.asked, scope: Object.fromEntries(lots.map((l) => [l.id, [...uses]])), clear: [] } };
}
