/** Who hears about a piece now, who waits, and who should not be texted. No database and no clock in here. */

export type Order = "ASKED_FIRST" | "BUYS_MOST";
export type OfferStatus = "HELD" | "YES" | "NO" | "LAPSED" | "MISSED" | "SORRY" | "BOUGHT";

export interface Piece { sku: string; name: string; size: string; priceCents: number }
export interface Client {
  id: number; name: string; spendCents: number; textsOk: boolean; stoppedOn: Date | null;
  lastText: Date | null; lastTextStore: string | null; openReturn: string | null;
}
export interface Wish { clientId: number; sku: string; kind: "ASKED" | "TASTE"; since: Date; why: string }
export interface Purchase { clientId: number; sku: string; at: Date; place: string }
export interface Offer { id: number; clientId: number; sku: string; status: OfferStatus; until: Date; arrives: Date | null; owesUpdate: boolean }
export interface Shop {
  now: Date; order: Order; pieces: Piece[]; clients: Client[]; wishes: Wish[]; purchases: Purchase[]; offers: Offer[];
  /** Pieces in this store by sku, without those still on the way. Can fall below the number promised, when a held piece is sold. */
  onHand: Record<string, number>;
  /** Pieces the other store has free. */
  elsewhere: Record<string, number>;
}

export type Group = "BROKEN" | "UPDATE" | "NOW" | "HELD" | "WAITS" | "NOT_NOW";
export interface Row { clientId: number; sku: string; group: Group; reason: string; offerId: number | null; arrives: Date | null }

export const QUIET_DAYS = 7;
const DAY = 86_400_000;
const days = ["Sun", "Mon", "Tue", "Wed", "Thu", "Fri", "Sat"];
const months = ["Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec"];
export const sayDay = (d: Date) => `${days[d.getUTCDay()]} ${d.getUTCDate()} ${months[d.getUTCMonth()]}`;
export const firstName = (name: string) => name.split(" ")[0] ?? name;

const isOpen = (o: Offer) => o.status === "HELD" || o.status === "YES";
/** The promised piece is still travelling, so it neither uses up nor misses the stock in the store. */
export const onTheWay = (shop: Shop, o: Offer) => isOpen(o) && o.arrives !== null && o.arrives > shop.now;

/** When more pieces are promised than there are, the newest promises are the broken ones. A yes outranks silence. */
export function brokenOffers(shop: Shop): Set<number> {
  const broken = new Set<number>();
  for (const { sku } of shop.pieces) {
    const open = shop.offers.filter((o) => o.sku === sku && isOpen(o) && !onTheWay(shop, o))
      .sort((a, b) => Number(b.status === "YES") - Number(a.status === "YES") || a.id - b.id);
    for (const o of open.slice(Math.max(0, shop.onHand[sku] ?? 0))) broken.add(o.id);
  }
  return broken;
}

/** A reason not to text this client about this piece today, whatever the stock says. */
export function reasonNotToText(shop: Shop, client: Client, wish: Wish): string | null {
  if (!client.textsOk) return client.stoppedOn ? `Replied STOP on ${sayDay(client.stoppedOn)}. Tell them in the store, not by text.` : "Has not agreed to texts. Tell them in the store.";
  const bought = shop.purchases.find((p) => p.clientId === client.id && p.sku === wish.sku && p.at >= wish.since);
  if (bought) return `Bought it ${bought.place} on ${sayDay(bought.at)}.`;
  if (client.openReturn) return `Has an open return: ${client.openReturn}. Settle that first.`;
  const last = shop.offers.filter((o) => o.clientId === client.id && o.sku === wish.sku).at(-1);
  if (last?.status === "NO") return "Was offered this piece and said no.";
  if (last?.status === "LAPSED") return "Was offered this piece and did not answer in time.";
  if (last?.status === "MISSED") return "Said yes and did not come in before the hold ended.";
  if (last?.status === "SORRY") return null; // The apology said "I will text you if one comes in".
  // Somebody who asked expects the answer, so the quiet days only protect people who did not ask.
  if (wish.kind === "TASTE" && client.lastText) {
    const free = new Date(client.lastText.getTime() + QUIET_DAYS * DAY);
    if (free > shop.now) return `${client.lastTextStore ?? "The store"} texted on ${sayDay(client.lastText)}, and this client did not ask for the piece. Wait until ${sayDay(free)}.`;
  }
  return null;
}

export function line(shop: Shop): Row[] {
  const client = new Map(shop.clients.map((c) => [c.id, c]));
  const broken = brokenOffers(shop);
  const rows: Row[] = [];
  const on = (d: Date | null) => (d ? ` Arrives ${sayDay(d)}.` : "");
  const busy = new Set<number>();
  const free: Record<string, number> = {};
  for (const { sku } of shop.pieces) free[sku] = shop.onHand[sku] ?? 0;

  for (const o of shop.offers.filter(isOpen)) {
    busy.add(o.clientId);
    if (!broken.has(o.id) && !onTheWay(shop, o)) free[o.sku] = (free[o.sku] ?? 0) - 1;
    const name = firstName(client.get(o.clientId)?.name ?? "");
    rows.push(broken.has(o.id)
      ? { clientId: o.clientId, sku: o.sku, group: "BROKEN", offerId: o.id, arrives: o.arrives, reason: `${name} was told a piece is on hold, and it has been sold.` }
      : o.owesUpdate
        ? { clientId: o.clientId, sku: o.sku, group: "UPDATE", offerId: o.id, arrives: o.arrives, reason: `Tell ${name} it now arrives on ${o.arrives ? sayDay(o.arrives) : "another day"}.` }
        : { clientId: o.clientId, sku: o.sku, group: "HELD", offerId: o.id, arrives: o.arrives, reason: (o.status === "YES" ? `Said yes. On hold until ${sayDay(o.until)}.` : `Texted. On hold until ${sayDay(o.until)}, no answer yet.`) + on(onTheWay(shop, o) ? o.arrives : null) });
  }

  const spend = (w: Wish) => client.get(w.clientId)?.spendCents ?? 0;
  const turn = [...shop.wishes].sort((a, b) =>
    Number(b.kind === "ASKED") - Number(a.kind === "ASKED")
    || (shop.order === "BUYS_MOST" ? spend(b) - spend(a) : 0)
    || a.since.getTime() - b.since.getTime() || a.clientId - b.clientId);
  const ahead: Record<string, string[]> = {};
  for (const o of shop.offers.filter(isOpen)) (ahead[o.sku] ??= []).push(firstName(client.get(o.clientId)?.name ?? ""));

  for (const wish of turn) {
    const c = client.get(wish.clientId);
    if (!c || shop.offers.some((o) => o.clientId === c.id && o.sku === wish.sku && isOpen(o))) continue;
    const row = { clientId: c.id, sku: wish.sku, offerId: null, arrives: null };
    const no = reasonNotToText(shop, c, wish);
    const queue = (ahead[wish.sku] ??= []);
    if (no) rows.push({ ...row, group: "NOT_NOW", reason: no });
    else if (busy.has(c.id)) rows.push({ ...row, group: "WAITS", reason: "Has another offer open. One at a time." });
    else if ((free[wish.sku] ?? 0) > 0) {
      free[wish.sku] = (free[wish.sku] ?? 0) - 1;
      busy.add(c.id);
      queue.push(firstName(c.name));
      rows.push({ ...row, group: "NOW", reason: `${wish.why}.` });
    } else {
      rows.push({ ...row, group: "WAITS", reason: queue.length ? `${wish.why}. Next after ${queue.join(" and ")}.` : `${wish.why}. None in the store.` });
      queue.push(firstName(c.name));
    }
  }
  const rank: Group[] = ["BROKEN", "UPDATE", "NOW", "HELD", "WAITS", "NOT_NOW"];
  return rows.sort((a, b) => rank.indexOf(a.group) - rank.indexOf(b.group));
}
