import { randomUUID } from "node:crypto";
import type pg from "pg";
import { HERE, readShop, reset, stamp, transaction, type Tx } from "./db";
import { brokenOffers, firstName, line, sayDay, type Offer, type Order, type Row, type Shop } from "./turns";
import { check, write, type Draft, type Facts, type Flag, type Model } from "./wording";

export interface Outcome { ok: boolean; message: string; flags: Flag[] }
type FullShop = Awaited<ReturnType<typeof readShop>>;

/** Said to the person on the page. Everything the transaction did is rolled back. */
export class Refusal extends Error {
  constructor(message: string, readonly flags: Flag[] = []) { super(message); }
}

const DAY = 86_400_000;
const CLOSING = 18;
const MAX_CLIENTS = 40;
const closing = (from: Date, daysAhead: number) => {
  const d = new Date(from.getTime() + daysAhead * DAY);
  return new Date(Date.UTC(d.getUTCFullYear(), d.getUTCMonth(), d.getUTCDate(), CLOSING));
};
const place = (n: string) => n.replace(/\s+/g, " ").trim();

/** At most 60 AI texts an hour for all desks together, because the model costs money and the page is public. */
export class AiBudget {
  private calls: number[] = [];
  take(): boolean {
    this.calls = this.calls.filter((t) => t > Date.now() - 3_600_000);
    if (this.calls.length >= 60) return false;
    this.calls.push(Date.now());
    return true;
  }
}

export class Desk {
  /** Set when the tables were given to another visitor. Work that was still waiting must not touch them. */
  closed = false;
  constructor(private readonly pool: pg.Pool, private readonly model: Model | null, readonly schema = "callback_desk", private readonly budget = new AiBudget()) {}

  async reset(): Promise<Outcome> {
    this.mustBeOpen();
    await reset(this.pool, this.schema);
    return { ok: true, message: "The sample data is back.", flags: [] };
  }

  private read<T>(work: (tx: Tx, shop: FullShop) => Promise<T> | T): Promise<T> {
    return transaction(this.pool, this.schema, "read", async (tx) => { this.mustBeOpen(); return work(tx, await readShop(tx)); });
  }

  view() {
    return this.read(async (tx, shop) => {
      const last = await tx.query<{ client_id: number; body: string }>("SELECT DISTINCT ON (client_id) client_id, body FROM message ORDER BY client_id, id DESC");
      const log = await tx.query<{ what: string }>("SELECT what FROM log ORDER BY id DESC LIMIT 20");
      const bought = shop.offers.filter((o) => o.status === "BOUGHT");
      const price = (sku: string) => shop.pieces.find((p) => p.sku === sku)?.priceCents ?? 0;
      const result = { offers: shop.offers.length, bought: bought.length, boughtCents: bought.reduce((sum, o) => sum + price(o.sku), 0) };
      return { shop, rows: line(shop), sent: new Map(last.rows.map((m) => [m.client_id, m.body])), log: log.rows.map((r) => r.what), result };
    });
  }

  async draft(clientId: number, sku: string, useModel: boolean): Promise<Draft> {
    const facts = await this.read((_, shop) => this.facts(shop, this.row(shop, clientId, sku)));
    if (!useModel) return { ...(await write(facts, null)), note: "The store's standard text. You can change it." };
    if (this.model && !this.budget.take()) return { ...(await write(facts, null)), note: "The hourly limit for AI texts is reached, so this is the store's standard text." };
    return write(facts, this.model);
  }

  check(clientId: number, sku: string, text: string): Promise<Flag[]> {
    return this.read((_, shop) => check(text, this.facts(shop, this.row(shop, clientId, sku))));
  }

  send(clientId: number, sku: string, text: string): Promise<Outcome> {
    return this.change(async (tx, shop) => {
      const row = this.row(shop, clientId, sku);
      const name = firstName(shop.clients.find((c) => c.id === clientId)?.name ?? "");
      if (row.group === "HELD") throw new Refusal(`Not sent. ${name} was texted a moment ago and the piece is on hold.`);
      if (row.group === "WAITS" || row.group === "NOT_NOW") throw new Refusal(`Not sent. ${row.reason}`);
      const facts = this.facts(shop, row);
      const flags = check(text, facts);
      if (flags.length) throw new Refusal(`Not sent. ${flags.length === 1 ? "One statement is" : `${flags.length} statements are`} not backed by the store's facts.`, flags);

      await tx.query("INSERT INTO message (client_id, at, body) VALUES ($1, $2, $3)", [clientId, stamp(shop.now), text.trim()]);
      await tx.query("UPDATE client SET last_text = $2, last_text_store = $3 WHERE id = $1", [clientId, stamp(shop.now), HERE]);
      if (row.group === "NOW") {
        await tx.query("INSERT INTO offer (client_id, store_id, sku, status, until, sent) VALUES ($1, $2, $3, 'HELD', $4, $5)", [clientId, HERE, sku, stamp(facts.until), stamp(shop.now)]);
        return `Sent. One ${facts.piece.name}, size ${facts.piece.size}, is on hold for ${name} until ${sayDay(facts.until)}, 18:00.`;
      }
      if (row.group === "UPDATE") {
        await tx.query("UPDATE offer SET owes_update = false, arrives = CASE WHEN arrives > $2 THEN arrives END WHERE id = $1", [row.offerId, stamp(shop.now)]);
        return `Sent. ${name} knows about the new day.`;
      }
      await tx.query("UPDATE offer SET status = 'SORRY' WHERE id = $1", [row.offerId]);
      return `Sent. The promise to ${name} is closed with an apology.`;
    });
  }

  move(offerId: number): Promise<Outcome> {
    return this.change(async (tx, shop) => {
      const row = line(shop).find((r) => r.offerId === offerId);
      if (row?.group !== "BROKEN") throw new Refusal("This promise is not broken any more. Nothing was moved.");
      if (!shop.elsewhere[row.sku]) throw new Refusal(`${shop.otherStore} has none free either. An apology is what is left.`);
      const id = `move-${randomUUID()}`;
      const arrives = new Date(closing(shop.now, 2).getTime() - 8 * 3_600_000);
      await tx.query("INSERT INTO stock_event VALUES ($1, (SELECT id FROM store WHERE id <> $3), $4, -1, 'moved out', $5), ($2, $3, $4, 1, 'moved in', $6)",
        [`${id}-out`, `${id}-in`, HERE, row.sku, stamp(shop.now), stamp(arrives)]);
      await tx.query("UPDATE offer SET arrives = $2, until = $3, owes_update = true WHERE id = $1", [offerId, stamp(arrives), stamp(closing(shop.now, 4))]);
      const name = firstName(shop.clients.find((c) => c.id === row.clientId)?.name ?? "");
      return `${shop.otherStore} sends one for ${name}. It arrives ${sayDay(arrives)}. ${name} does not know yet.`;
    });
  }

  reply(offerId: number, answer: "YES" | "NO" | "STOP" | "BOUGHT"): Promise<Outcome> {
    return this.change(async (tx, shop) => {
      const offer = shop.offers.find((o: Offer) => o.id === offerId && (o.status === "HELD" || o.status === "YES"));
      if (!offer) throw new Refusal("This offer is closed already.");
      const name = firstName(shop.clients.find((c) => c.id === offer.clientId)?.name ?? "");
      if (answer === "BOUGHT") {
        const row = line(shop).find((r) => r.offerId === offerId);
        const piece = shop.pieces.find((p) => p.sku === offer.sku);
        if (row?.group !== "HELD" || row.arrives || !piece) throw new Refusal(`The piece for ${name} is not in the store.`);
        await tx.query("UPDATE offer SET status = 'BOUGHT' WHERE id = $1", [offerId]);
        await tx.query("INSERT INTO stock_event VALUES ($1, $2, $3, -1, 'bought by the client', $4)", [`bought-${offerId}`, HERE, offer.sku, stamp(shop.now)]);
        await tx.query("INSERT INTO purchase VALUES ($1, $2, $3, 'in the store')", [offer.clientId, offer.sku, stamp(shop.now)]);
        await tx.query("UPDATE client SET spend_cents = spend_cents + $2 WHERE id = $1", [offer.clientId, piece.priceCents]);
        return `${name} bought the ${piece.name}, size ${piece.size}. The hold is closed.`;
      }
      await tx.query("UPDATE offer SET status = $2 WHERE id = $1", [offerId, answer === "YES" ? "YES" : "NO"]);
      if (answer === "STOP") await tx.query("UPDATE client SET texts_ok = false, stopped_on = $2 WHERE id = $1", [offer.clientId, stamp(shop.now)]);
      return { YES: `${name} said yes. The piece stays on hold.`, NO: `${name} said no. The piece is free for the next client.`, STOP: `${name} replied STOP. No more texts, and the piece is free for the next client.` }[answer];
    });
  }

  /** The source gives each report its own id. The same report twice changes the stock once. */
  reportStock(sourceId: string, sku: string, change: number): Promise<Outcome> {
    return this.change(async (tx, shop) => {
      const piece = shop.pieces.find((p) => p.sku === sku);
      if (!piece) throw new Refusal("That piece is not in the catalogue.");
      if (!Number.isInteger(change) || change === 0 || Math.abs(change) > 50) throw new Refusal("A report changes the stock by 1 to 50 pieces.");
      if (!sourceId || sourceId.length > 80) throw new Refusal("The report needs an id of 1 to 80 characters.");
      const { rowCount } = await tx.query("INSERT INTO stock_event VALUES ($1, $2, $3, $4, $5, $6) ON CONFLICT (source_id) DO NOTHING",
        [sourceId, HERE, sku, change, change < 0 ? "sold at the till" : "delivery", stamp(shop.now)]);
      if (!rowCount) return `Report ${sourceId} was counted already. The stock did not change.`;
      const n = Math.abs(change);
      return `${change < 0 ? "Sold" : "Delivered"}: ${n} ${piece.name}, size ${piece.size}.`;
    });
  }

  nextDay(): Promise<Outcome> {
    return this.change(async (tx, shop) => {
      const now = closing(shop.now, 1);
      await tx.query("UPDATE clock SET now = $1", [stamp(now)]);
      // A broken promise, or a new day the client was not told, is the store's debt. Time does not close it.
      const lapsed = await tx.query<{ client_id: number }>("UPDATE offer SET status = CASE status WHEN 'YES' THEN 'MISSED' ELSE 'LAPSED' END WHERE status IN ('HELD', 'YES') AND until <= $1 AND NOT owes_update AND id <> ALL ($2) RETURNING client_id",
        [stamp(now), [...brokenOffers(shop)]]);
      await tx.query("UPDATE offer SET until = $2 WHERE owes_update AND until <= $1", [stamp(now), stamp(closing(now, 1))]);
      await tx.query("UPDATE offer SET arrives = NULL WHERE status IN ('HELD', 'YES') AND arrives <= $1 AND NOT owes_update", [stamp(now)]);
      const names = lapsed.rows.map((r) => firstName(shop.clients.find((c) => c.id === r.client_id)?.name ?? ""));
      return `It is ${sayDay(now)}, 18:00. ${names.length ? `The hold for ${names.join(" and ")} ran out.` : "No hold ran out."}`;
    });
  }

  setOrder(order: Order): Promise<Outcome> {
    return this.change(async (tx) => {
      await tx.query("UPDATE clock SET turn_order = $1", [order]);
      return order === "ASKED_FIRST" ? "Turns go to whoever asked first." : "Turns go to whoever buys most.";
    });
  }

  addRequest(input: { name: string; sku: string; askedOn: string; textsOk: boolean; spend: number }): Promise<Outcome> {
    return this.change(async (tx, shop) => {
      const name = place(input.name);
      if (name.length < 2 || name.length > 60) throw new Refusal("Give a name of 2 to 60 characters.");
      const piece = shop.pieces.find((p) => p.sku === input.sku);
      if (!piece) throw new Refusal("Choose a piece from the list.");
      const asked = /^\d{4}-\d{2}-\d{2}$/.test(input.askedOn) ? new Date(`${input.askedOn}T09:00:00Z`) : new Date(NaN);
      if (Number.isNaN(asked.getTime()) || asked.toISOString().slice(0, 10) !== input.askedOn) throw new Refusal("The day they asked is not a date.");
      if (asked > shop.now || asked.getTime() < shop.now.getTime() - 400 * DAY) throw new Refusal(`The day they asked must be within the last year, up to ${sayDay(shop.now)}.`);
      if (!Number.isFinite(input.spend) || input.spend < 0 || input.spend > 1_000_000) throw new Refusal("Yearly spend must be from 0 to 1,000,000 dollars.");
      let clientId = shop.clients.find((c) => c.name.toLowerCase() === name.toLowerCase())?.id;
      if (!clientId) {
        if (shop.clients.length >= MAX_CLIENTS) throw new Refusal(`The desk holds ${MAX_CLIENTS} clients. Reset the sample data to start again.`);
        const { rows } = await tx.query<{ id: number }>("INSERT INTO client (name, spend_cents, texts_ok) VALUES ($1, $2, $3) RETURNING id",
          [name, Math.round(input.spend * 100), input.textsOk]);
        clientId = rows[0]?.id;
      }
      const { rowCount } = await tx.query("INSERT INTO wish VALUES ($1, $2, 'ASKED', $3, $4) ON CONFLICT DO NOTHING", [clientId, piece.sku, stamp(asked), `Asked on ${sayDay(asked).slice(4)}`]);
      if (!rowCount) throw new Refusal(`${name} is on the list for this piece already.`);
      return `${name} is on the list for the ${piece.name}, size ${piece.size}.`;
    });
  }

  private mustBeOpen(): void {
    if (this.closed) throw new Refusal("This desk was cleared after a long pause. Reload the page for a fresh one.");
  }

  private row(shop: Shop, clientId: number, sku: string): Row {
    const row = line(shop).find((r) => r.clientId === clientId && r.sku === sku);
    if (!row) throw new Refusal("This client is not in line for that piece any more.");
    return row;
  }

  private facts(shop: FullShop, row: Row): Facts {
    const client = shop.clients.find((c) => c.id === row.clientId);
    const piece = shop.pieces.find((p) => p.sku === row.sku);
    if (!client || !piece) throw new Refusal("This client is not in line for that piece any more.");
    const offer = shop.offers.find((o) => o.id === row.offerId);
    return {
      now: shop.now, purpose: row.group === "BROKEN" ? "SORRY" : row.group === "UPDATE" ? "UPDATE" : "OFFER",
      client, piece, store: shop.store, onHand: Math.max(0, shop.onHand[piece.sku] ?? 0),
      asked: shop.wishes.some((w) => w.clientId === client.id && w.sku === piece.sku && w.kind === "ASKED"),
      until: offer?.until ?? closing(shop.now, 1), arrives: offer?.arrives ?? null, catalogue: shop.pieces,
    };
  }

  private async change(work: (tx: Tx, shop: FullShop) => Promise<string>): Promise<Outcome> {
    try {
      const message = await transaction(this.pool, this.schema, "change", async (tx) => {
        this.mustBeOpen();
        const shop = await readShop(tx);
        const said = await work(tx, shop);
        await tx.query("INSERT INTO log (at, what) VALUES ($1, $2)", [stamp(shop.now), said]);
        return said;
      });
      return { ok: true, message, flags: [] };
    } catch (e) {
      if (e instanceof Refusal) return { ok: false, message: e.message, flags: e.flags };
      if ((e as { constraint?: string }).constraint === "offer_one_open") return { ok: false, message: "Not sent. This client has another offer open.", flags: [] };
      throw e;
    }
  }
}
