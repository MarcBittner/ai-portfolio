export const CHANNELS = ["webstore", "marketplace-a", "marketplace-b", "accounting"] as const;
export type ChannelId = (typeof CHANNELS)[number];
export const LABEL: Record<ChannelId, string> = {
  webstore: "Webstore", "marketplace-a": "Marketplace A", "marketplace-b": "Marketplace B", accounting: "Accounting ledger",
};

export interface Order { id: string; channel: ChannelId; sku: string; qty: number; t: number }
export interface Outage { channel: ChannelId; from: number; to: number }
export interface ManualEdit { channel: ChannelId; sku: string; setTo: number; note?: string }
export interface Scenario {
  id: string; title: string; story: string;
  initial: Record<string, number>;
  orders: Order[]; lost: string[]; dup: string[]; outages: Outage[]; edits: ManualEdit[];
}
export interface LedgerEntry { eventId: string; orderId: string; sku: string; qty: number; t: number; source: "webhook" | "repair" }
export interface Attempt { t: number; channel: ChannelId; sku: string; qty: number; attempt: number; status: "ok" | "429" }
export interface Note { channel: ChannelId; sku: string; t: number; text: string }
export interface World {
  scenario: Scenario;
  ledger: LedgerEntry[];
  channelQty: Record<ChannelId, Record<string, number>>;
  attempts: Attempt[];
  notes: Note[];
  clock: number;
}

export const RETRY_OFFSETS = [0, 1, 3, 7];

const down = (w: World, ch: ChannelId, t: number) => w.scenario.outages.some((o) => o.channel === ch && t >= o.from && t < o.to);

export function masterQty(w: World, sku: string): number {
  return w.scenario.initial[sku] - w.ledger.filter((e) => e.sku === sku).reduce((a, e) => a + e.qty, 0);
}

export function truthQty(sc: Scenario, sku: string): number {
  return sc.initial[sku] - sc.orders.filter((o) => o.sku === sku).reduce((a, o) => a + o.qty, 0);
}

// Absolute "set available" call with bounded retries on a simulated clock; idempotent by construction.
export function push(w: World, ch: ChannelId, sku: string, qty: number, t0: number): boolean {
  for (let i = 0; i < RETRY_OFFSETS.length; i++) {
    const t = t0 + RETRY_OFFSETS[i];
    const ok = !down(w, ch, t);
    w.attempts.push({ t, channel: ch, sku, qty, attempt: i + 1, status: ok ? "ok" : "429" });
    if (ok) { w.channelQty[ch][sku] = qty; return true; }
  }
  return false;
}

export function pushAll(w: World, sku: string, t: number) {
  for (const ch of CHANNELS) push(w, ch, sku, Math.max(0, masterQty(w, sku)), t);
}

export function run(sc: Scenario): World {
  const w: World = {
    scenario: sc, ledger: [], attempts: [], notes: [], clock: 0,
    channelQty: Object.fromEntries(CHANNELS.map((c) => [c, { ...sc.initial }])) as World["channelQty"],
  };
  const deliveries: LedgerEntry[] = [];
  for (const o of sc.orders) {
    if (sc.lost.includes(o.id)) continue;
    deliveries.push({ eventId: `evt-${o.id}`, orderId: o.id, sku: o.sku, qty: o.qty, t: o.t, source: "webhook" });
    if (sc.dup.includes(o.id)) deliveries.push({ eventId: `evt-${o.id}-retry`, orderId: o.id, sku: o.sku, qty: o.qty, t: o.t + 30, source: "webhook" });
  }
  deliveries.sort((a, b) => a.t - b.t || a.eventId.localeCompare(b.eventId));
  const seen = new Set<string>();
  for (const d of deliveries) {
    if (seen.has(d.eventId)) continue;
    seen.add(d.eventId);
    w.ledger.push(d);
    pushAll(w, d.sku, d.t);
  }
  const end = Math.max(0, ...sc.orders.map((o) => o.t), ...sc.outages.map((o) => o.to)) + 60;
  for (const e of sc.edits) {
    w.channelQty[e.channel][e.sku] = e.setTo;
    if (e.note) w.notes.push({ channel: e.channel, sku: e.sku, t: end - 30, text: e.note });
  }
  w.clock = end;
  return w;
}
