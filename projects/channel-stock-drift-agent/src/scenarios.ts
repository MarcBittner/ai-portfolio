import { ChannelId, Order, Scenario } from "./sim";

export const SKUS: Record<string, number> = {
  "TEE-BLK-M": 40, "TEE-BLK-L": 25, "MUG-WHT-11": 60, "MUG-WHT-15": 30,
  "CAP-NVY-OS": 18, "TOTE-NAT": 12, "STK-PACK-6": 24, "POSTER-A2": 10,
};

export const o = (id: string, channel: ChannelId, sku: string, qty: number, t: number): Order => ({ id, channel, sku, qty, t });

const mk = (id: string, title: string, story: string, p: Partial<Scenario>): Scenario => ({
  id, title, story, initial: { ...SKUS }, orders: [], lost: [], dup: [], outages: [], edits: [], ...p,
});

const day: Order[] = [
  o("W-1001", "webstore", "TEE-BLK-M", 2, 10), o("A-5521", "marketplace-a", "MUG-WHT-11", 3, 35),
  o("B-7710", "marketplace-b", "CAP-NVY-OS", 1, 80), o("W-1002", "webstore", "TOTE-NAT", 2, 120),
  o("A-5522", "marketplace-a", "TEE-BLK-L", 1, 150),
];

export function scenarios(): Scenario[] {
  return [
    mk("clean-day", "A normal day", "Five orders arrive on three channels. Every update lands. The agent should find nothing.", { orders: day }),
    mk("flash-sale-rate-limit", "Flash sale: Marketplace B rate-limits the updates",
      "A burst of poster orders arrives while Marketplace B refuses updates for 40 seconds. Retries run out, so B keeps showing the old count.",
      {
        orders: [...day, o("W-1010", "webstore", "POSTER-A2", 2, 200), o("A-5530", "marketplace-a", "POSTER-A2", 2, 205), o("W-1011", "webstore", "POSTER-A2", 1, 211)],
        outages: [{ channel: "marketplace-b", from: 198, to: 240 }],
      }),
    mk("lost-and-duplicate-webhooks", "A webhook is lost, another arrives twice",
      "Marketplace A's webhook for one order never arrives. The webstore's retry sends a second copy of another order under a new event id.",
      { orders: [...day, o("A-5540", "marketplace-a", "TEE-BLK-M", 4, 90), o("W-1020", "webstore", "MUG-WHT-15", 3, 140)], lost: ["A-5540"], dup: ["W-1020"] }),
    mk("oversold-last-unit", "Two channels sell the last units",
      "Only 10 posters are in stock. The webstore and Marketplace A both sell them before either update lands.",
      { orders: [...day, o("W-1030", "webstore", "POSTER-A2", 6, 100), o("A-5550", "marketplace-a", "POSTER-A2", 5, 101)] }),
    mk("seller-edits", "Sellers change counts by hand",
      "One seller overrides a count on Marketplace A. On the webstore a listing was quietly switched to sell by the carton, and its count now means cartons.",
      {
        orders: day,
        edits: [
          { channel: "marketplace-a", sku: "MUG-WHT-15", setTo: 5, note: "Quantity edited manually by seller from 30 to 5 (promotion hold)" },
          { channel: "webstore", sku: "STK-PACK-6", setTo: 4, note: "Listing now sells by the carton of 6 after the supplier change; the quantity box counts cartons" },
        ],
      }),
  ];
}
