// Stand-ins for the Shopify Admin API and two ad platforms. Each answers in its own platform's shape.

export const PAGE_SIZE = 50;
const DAY = 86_400_000;

export interface ShopOrder {
  id: string;
  created_at: string;
  total_price: string;
  customer: { id: string };
  landing_site: string;
  line_items: { product_id: string; quantity: number }[];
}

export interface Product {
  id: string;
  title: string;
  priceCents: number;
  costCents: number;
  stock: number;
}

export const PRODUCTS: Product[] = [
  { id: "p-sheet", title: "Percale sheet set", priceCents: 12900, costCents: 5200, stock: 340 },
  { id: "p-duvet", title: "Linen duvet cover", priceCents: 18900, costCents: 8100, stock: 120 },
  { id: "p-towel", title: "Bath towel pair", priceCents: 4800, costCents: 2400, stock: 510 },
  { id: "p-throw", title: "Waffle throw", priceCents: 8900, costCents: 4300, stock: 0 },
];

interface Campaign {
  platform: "social" | "search";
  id: string;
  name: string;
  productId: string;
  tag: string | null;
  dailyCents: number;
  newOrders: number;
}

export const CAMPAIGNS: Campaign[] = [
  { platform: "social", id: "S-101", name: "Sheets: new customers", productId: "p-sheet", tag: "sheets-new", dailyCents: 6000, newOrders: 52 },
  { platform: "social", id: "S-102", name: "Towels: broad audience", productId: "p-towel", tag: "towels-broad", dailyCents: 5500, newOrders: 21 },
  { platform: "social", id: "S-103", name: "Throw: cold weather", productId: "p-throw", tag: "throw-cold", dailyCents: 2500, newOrders: 9 },
  { platform: "search", id: "G-201", name: "Duvet cover keywords", productId: "p-duvet", tag: "duvet-search", dailyCents: 4000, newOrders: 34 },
  { platform: "search", id: "G-202", name: "Brand name keywords", productId: "p-sheet", tag: null, dailyCents: 2000, newOrders: 0 },
];

export const linkFor = (c: Campaign) =>
  `https://juniper-loft.example/products/${c.productId}` + (c.tag ? `?utm_campaign=${c.tag}` : "");

/** Deterministic history for the invented store: 90 days ending yesterday. */
export function shopOrders(now: number): ShopOrder[] {
  const out: ShopOrder[] = [];
  const add = (customer: string, daysAgo: number, productId: string, quantity: number, tag: string | null) => {
    const product = PRODUCTS.find((p) => p.id === productId)!;
    out.push({
      id: `gid://shopify/Order/${5000 + out.length}`,
      created_at: new Date(now - daysAgo * DAY).toISOString(),
      total_price: ((product.priceCents * quantity) / 100).toFixed(2),
      customer: { id: customer },
      landing_site: tag ? `/products/${productId}?utm_campaign=${tag}` : "/",
      line_items: [{ product_id: productId, quantity }],
    });
  };
  for (const c of CAMPAIGNS) {
    for (let i = 0; i < c.newOrders; i++) add(`c-${c.id}-${i}`, 1 + ((i * 7) % 28), c.productId, 1, c.tag);
  }
  // Earlier buyers: some came back this month, the rest have not ordered in 45 days or more.
  for (let i = 0; i < 64; i++) add(`c-old-${i}`, 46 + ((i * 5) % 43), PRODUCTS[i % 3]!.id, 1, null);
  for (let i = 0; i < 18; i++) add(`c-old-${i * 3}`, 2 + (i % 25), PRODUCTS[i % 3]!.id, 1, null);
  return out.sort((a, b) => a.created_at.localeCompare(b.created_at));
}

export class RateLimited extends Error {
  constructor(readonly retryAfterMs: number) {
    super("429 Too Many Requests");
  }
}

/** Cursor-paginated like the Admin API; answers 429 once on the third page. */
export class ShopStub {
  private limited = false;
  constructor(private readonly now: () => number) {}

  async orders(cursor: string | null): Promise<{ orders: ShopOrder[]; next: string | null }> {
    const all = shopOrders(this.now());
    const start = cursor ? Number(cursor) : 0;
    if (start === PAGE_SIZE * 2 && !this.limited) {
      this.limited = true;
      throw new RateLimited(200);
    }
    const end = start + PAGE_SIZE;
    return { orders: all.slice(start, end), next: end < all.length ? String(end) : null };
  }
}

export interface SocialRow {
  campaign_id: string;
  name: string;
  date: string;
  spend: string;
  destination_url: string;
}

export interface SearchRow {
  campaign: { id: string; name: string; finalUrl: string };
  segments: { date: string };
  metrics: { costMicros: string };
}

/** The last two days are restated upwards on every pull after the first, as ad platforms do. */
export class AdsStub {
  private pulls = { social: 0, search: 0 };
  private tags = new Map<string, string>();
  private paused = new Set<string>();

  constructor(private readonly now: () => number) {}

  private days(c: Campaign, pull: number) {
    return Array.from({ length: 30 }, (_, i) => {
      const daysAgo = 30 - i;
      const late = daysAgo <= 2 && pull > 1 ? 1.1 : 1;
      return { date: new Date(this.now() - daysAgo * DAY).toISOString().slice(0, 10), cents: Math.round(c.dailyCents * late) };
    });
  }

  async social(): Promise<SocialRow[]> {
    const pull = ++this.pulls.social;
    return CAMPAIGNS.filter((c) => c.platform === "social").flatMap((c) =>
      this.days(c, pull).map((d) => ({
        campaign_id: c.id, name: c.name, date: d.date, spend: (d.cents / 100).toFixed(2), destination_url: this.url(c),
      })),
    );
  }

  async search(): Promise<SearchRow[]> {
    const pull = ++this.pulls.search;
    return CAMPAIGNS.filter((c) => c.platform === "search").flatMap((c) =>
      this.days(c, pull).map((d) => ({
        campaign: { id: c.id, name: c.name, finalUrl: this.url(c) },
        segments: { date: d.date },
        metrics: { costMicros: String(d.cents * 10_000) },
      })),
    );
  }

  private url(c: Campaign) {
    return this.tags.get(c.id) ?? linkFor(c);
  }

  async pause(id: string): Promise<{ id: string; status: "PAUSED" }> {
    this.paused.add(id);
    return { id, status: "PAUSED" };
  }

  status(id: string) {
    return this.paused.has(id) ? "paused" : "active";
  }

  async setUrl(id: string, url: string) {
    this.tags.set(id, url);
    return { id, url };
  }
}
