import { AREAS, HOMES, type Home, type Kind } from "./homes";

export interface Filters {
  kind: Kind;
  area?: string;
  minBeds?: number;
  maxMonthly?: number;
  pets?: boolean;
  parking?: boolean;
}

export interface Money {
  downPayment: number;
  ratePct: number;
}

export const DEFAULT_MONEY: Money = { downPayment: 60000, ratePct: 6.5 };

export interface Cost {
  total: number;
  parts: { label: string; amount: number }[];
}

/** 30-year fixed loan; tax 1.1% and insurance 0.4% of price per year are sample assumptions. */
export function monthlyCost(home: Home, money: Money): Cost {
  if (home.kind === "rent") return { total: home.price, parts: [{ label: "Rent", amount: home.price }] };
  const loan = Math.max(0, home.price - money.downPayment);
  const r = money.ratePct / 100 / 12;
  const n = 360;
  const payment = r === 0 ? loan / n : (loan * r) / (1 - Math.pow(1 + r, -n));
  const parts = [
    { label: "Loan payment", amount: Math.round(payment) },
    { label: "Property tax", amount: Math.round((home.price * 0.011) / 12) },
    { label: "Insurance", amount: Math.round((home.price * 0.004) / 12) },
    ...(home.hoa ? [{ label: "HOA dues", amount: home.hoa }] : []),
  ];
  return { total: parts.reduce((sum, p) => sum + p.amount, 0), parts };
}

export function search(filters: Filters, money: Money) {
  return HOMES.filter(
    (h) =>
      h.kind === filters.kind &&
      (!filters.area || h.area === filters.area) &&
      (!filters.minBeds || h.beds >= filters.minBeds) &&
      (!filters.pets || h.pets) &&
      (!filters.parking || h.parking),
  )
    .map((home) => ({ ...home, cost: monthlyCost(home, money) }))
    .filter((h) => !filters.maxMonthly || h.cost.total <= filters.maxMonthly)
    .sort((a, b) => a.cost.total - b.cost.total);
}

export function parseRules(text: string): Filters {
  const t = text.toLowerCase();
  const filters: Filters = { kind: /\b(buy|sale|purchase|own|mortgage)\b/.test(t) ? "buy" : "rent" };
  const beds = t.match(/(\d)\s*(?:\+\s*)?(?:bed|br\b|bd\b)/);
  if (beds) filters.minBeds = Number(beds[1]);
  const money = t.match(/(?:under|below|max|up to|less than)\s*\$?\s*([\d,]+(?:\.\d+)?)\s*(k)?/);
  if (money) filters.maxMonthly = Number(money[1].replace(/,/g, "")) * (money[2] ? 1000 : 1);
  const area = AREAS.find((a) => t.includes(a.toLowerCase()) || t.includes(a.toLowerCase().split(" ")[0]));
  if (area) filters.area = area;
  if (/\b(dog|cat|pet)s?\b/.test(t)) filters.pets = true;
  if (/\b(parking|garage|car)\b/.test(t)) filters.parking = true;
  return filters;
}

/** Keeps only known fields with sane values, so a model reply cannot widen what the search accepts. */
export function cleanFilters(raw: unknown): Filters | null {
  if (!raw || typeof raw !== "object") return null;
  const r = raw as Record<string, unknown>;
  if (r.kind !== "buy" && r.kind !== "rent") return null;
  const out: Filters = { kind: r.kind };
  if (typeof r.area === "string" && AREAS.includes(r.area)) out.area = r.area;
  if (typeof r.minBeds === "number" && r.minBeds >= 1 && r.minBeds <= 5) out.minBeds = Math.floor(r.minBeds);
  if (typeof r.maxMonthly === "number" && r.maxMonthly > 0 && r.maxMonthly < 1_000_000) out.maxMonthly = r.maxMonthly;
  if (r.pets === true) out.pets = true;
  if (r.parking === true) out.parking = true;
  return out;
}

export interface Reading {
  filters: Filters;
  readBy: "model" | "rules";
  note: string;
}

export async function readQuery(text: string, gateway: string | undefined, fetcher: typeof fetch = fetch): Promise<Reading> {
  const rules = parseRules(text);
  const fallback = (note: string): Reading => ({ filters: rules, readBy: "rules", note });
  if (!gateway) return fallback("No model is configured.");
  try {
    const res = await fetcher(`${gateway}/v1/chat/completions`, {
      method: "POST",
      headers: { "content-type": "application/json" },
      signal: AbortSignal.timeout(9000),
      body: JSON.stringify({
        max_tokens: 90,
        messages: [
          {
            role: "system",
            content: `Turn a home search into JSON. Keys: kind ("buy" or "rent"), area (one of ${AREAS.join(", ")}), minBeds, maxMonthly (dollars per month), pets (true), parking (true). Leave out what was not asked. JSON only.`,
          },
          { role: "user", content: text },
        ],
      }),
    });
    if (!res.ok) return fallback(`The model service answered ${res.status}.`);
    const body = (await res.json()) as { model?: string; choices?: { message?: { content?: string } }[] };
    const found = body.choices?.[0]?.message?.content?.match(/\{[\s\S]*\}/);
    const filters = found ? cleanFilters(JSON.parse(found[0])) : null;
    if (!filters) return fallback("The model reply was not usable.");
    // A small model tends to fill in limits nobody asked for.
    for (const key of ["area", "minBeds", "maxMonthly", "pets", "parking"] as const) {
      if (rules[key] === undefined) delete filters[key];
      else if (filters[key] === undefined) Object.assign(filters, { [key]: rules[key] });
    }
    return { filters, readBy: "model", note: body.model ?? "language model" };
  } catch {
    return fallback("The model did not answer in time.");
  }
}
