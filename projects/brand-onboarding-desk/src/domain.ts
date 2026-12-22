import type { SearchRow, ShopOrder, SocialRow } from "./connectors.js";

export interface SpendRow {
  platform: "social" | "search";
  campaignId: string;
  name: string;
  linkUrl: string;
  day: string;
  cents: number;
}

export function cents(amount: string): number {
  const match = /^(\d+)(?:\.(\d{1,2}))?$/.exec(amount);
  if (!match) throw new Error(`Not a money amount: ${amount}`);
  return Number(match[1]) * 100 + Number((match[2] ?? "").padEnd(2, "0"));
}

export const fromSocial = (r: SocialRow): SpendRow => ({
  platform: "social", campaignId: r.campaign_id, name: r.name, linkUrl: r.destination_url, day: r.date, cents: cents(r.spend),
});

export const fromSearch = (r: SearchRow): SpendRow => ({
  platform: "search", campaignId: r.campaign.id, name: r.campaign.name, linkUrl: r.campaign.finalUrl, day: r.segments.date,
  cents: Math.round(Number(r.metrics.costMicros) / 10_000),
});

export function utmCampaign(url: string): string | null {
  return new URL(url, "https://store.example").searchParams.get("utm_campaign");
}

export function parseOrder(o: ShopOrder) {
  return {
    id: o.id,
    customerId: o.customer.id,
    placedAt: o.created_at,
    totalCents: cents(o.total_price),
    utm: utmCampaign(o.landing_site),
    lines: o.line_items.map((l) => ({ productId: l.product_id, quantity: l.quantity })),
  };
}

export interface CampaignFacts {
  platform: "social" | "search";
  id: string;
  name: string;
  status: string;
  linkUrl: string;
  tagged: boolean;
  product: string;
  stock: number;
  spendCents: number;
  newCustomers: number;
  /** Sales minus product cost on those customers' first orders. */
  firstProfitCents: number;
}

export type Verdict = "keep" | "paused" | "out-of-stock" | "untracked" | "waiting" | "losing";

export function judge(c: CampaignFacts) {
  const costPerNew = c.newCustomers ? Math.round(c.spendCents / c.newCustomers) : null;
  const profitPerNew = c.newCustomers ? Math.round(c.firstProfitCents / c.newCustomers) : null;
  const verdict: Verdict =
    c.status === "paused" ? "paused"
    : c.stock === 0 ? "out-of-stock"
    : !utmCampaign(c.linkUrl) ? "untracked"
    // A tag added just now has no orders behind it yet, so zero is not evidence.
    : c.tagged && !c.newCustomers ? "waiting"
    : costPerNew === null || costPerNew > profitPerNew! ? "losing"
    : "keep";
  return { ...c, costPerNew, profitPerNew, verdict };
}

export type Judged = ReturnType<typeof judge>;

export interface Action {
  id: string;
  kind: "pause" | "tag" | "winback";
  title: string;
  why: string;
  button: string;
}

export const usd = (c: number) => `$${(c / 100).toLocaleString("en-US", { maximumFractionDigits: 0 })}`;

export function actions(campaigns: Judged[], lapsed: number, drafted: boolean): Action[] {
  const out: Action[] = [];
  for (const c of campaigns) {
    if (c.verdict === "out-of-stock") {
      out.push({ id: c.id, kind: "pause", button: "Pause campaign",
        title: `Pause “${c.name}”`,
        why: `${c.product} has 0 in stock, and this campaign spent ${usd(c.spendCents)} in 30 days sending people to it.` });
    } else if (c.verdict === "losing") {
      out.push({ id: c.id, kind: "pause", button: "Pause campaign",
        title: `Pause “${c.name}”`,
        why: c.costPerNew === null
          ? `It spent ${usd(c.spendCents)} in 30 days and brought no new customers.`
          : `Each new customer costs ${usd(c.costPerNew)} and the first order earns ${usd(c.profitPerNew!)} after product cost.` });
    } else if (c.verdict === "untracked") {
      out.push({ id: c.id, kind: "tag", button: "Add tracking tag",
        title: `Fix the link on “${c.name}”`,
        why: `Its link has no campaign tag, so no order can be credited to its ${usd(c.spendCents)} of spend. Fix this before judging it.` });
    }
  }
  if (lapsed > 0 && !drafted) {
    out.push({ id: "winback", kind: "winback", button: "Create win-back draft",
      title: `Win back ${lapsed} past customers`,
      why: `They bought 45 to 90 days ago and have not ordered since.` });
  }
  return out;
}
