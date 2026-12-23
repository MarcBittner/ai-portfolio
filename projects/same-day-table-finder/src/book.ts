import { PGlite } from "@electric-sql/pglite";
import { ingest, type Slot } from "./ingest.js";
import type { Filters } from "./ask.js";

export const DEPOSIT_CENTS = 2500;

export interface Table extends Slot { id: number }
export interface Event { at: string; text: string }

export class Book {
  private listeners = new Set<() => void>();
  private feed: ReturnType<typeof ingest> = ingest();
  events: Event[] = [];
  private constructor(private db: PGlite) {}

  static async open(): Promise<Book> {
    const db = new PGlite();
    await db.exec(`
      CREATE TABLE slot (id serial PRIMARY KEY, key text NOT NULL, time int NOT NULL, data jsonb NOT NULL,
        open boolean NOT NULL DEFAULT true, UNIQUE (key, time));
      CREATE TABLE reservation (id serial PRIMARY KEY, slot_id int NOT NULL REFERENCES slot(id), guest text NOT NULL,
        party int NOT NULL, request_key text NOT NULL UNIQUE, deposit_cents int NOT NULL, cancelled boolean NOT NULL DEFAULT false);
      CREATE UNIQUE INDEX one_live_booking_per_table ON reservation (slot_id) WHERE NOT cancelled;
      CREATE TABLE hidden (key text PRIMARY KEY);
    `);
    const book = new Book(db);
    await book.reset();
    return book;
  }

  async reset() {
    this.feed = ingest();
    await this.db.exec("TRUNCATE reservation, slot, hidden RESTART IDENTITY CASCADE");
    for (const s of this.feed.slots) {
      await this.db.query("INSERT INTO slot (key, time, data) VALUES ($1, $2, $3)", [s.key, s.time, JSON.stringify(s)]);
    }
    this.events = [];
    this.note("Three feeds imported");
  }

  subscribe(fn: () => void) {
    this.listeners.add(fn);
    return () => void this.listeners.delete(fn);
  }

  private note(text: string) {
    this.events = [{ at: new Date().toISOString(), text }, ...this.events].slice(0, 12);
    for (const fn of this.listeners) fn();
  }

  async search(f: Filters): Promise<Table[]> {
    const { rows } = await this.db.query<{ id: number; data: Slot }>(
      "SELECT id, data FROM slot WHERE open AND key NOT IN (SELECT key FROM hidden) AND id NOT IN (SELECT slot_id FROM reservation WHERE NOT cancelled) ORDER BY time, key",
    );
    return rows
      .map((r) => ({ ...r.data, id: r.id }))
      .filter(
        (s) =>
          s.seats >= f.party &&
          (f.area === null || s.area === f.area) &&
          (f.cuisine === null || s.cuisine === f.cuisine) &&
          (f.maxPrice === null || s.price <= f.maxPrice) &&
          (f.quiet === null || s.quiet === f.quiet) &&
          (f.after === null || s.time >= f.after),
      );
  }

  async reserve(slotId: number, guest: string, party: number, requestKey: string): Promise<{ status: number; message: string }> {
    const prior = await this.db.query<{ guest: string; slot_id: number }>("SELECT guest, slot_id FROM reservation WHERE request_key = $1", [requestKey]);
    if (prior.rows[0]) {
      return prior.rows[0].slot_id === slotId
        ? { status: 200, message: `Already booked for ${prior.rows[0].guest}. No second deposit taken.` }
        : { status: 409, message: "That request key was used for another table." };
    }
    const slot = (await this.db.query<{ open: boolean; data: Slot }>("SELECT open, data FROM slot WHERE id = $1", [slotId])).rows[0];
    if (!slot || !slot.open) return { status: 404, message: "That table is no longer offered." };
    if (!Number.isInteger(party) || party < 1 || party > slot.data.seats) return { status: 400, message: `This table seats up to ${slot.data.seats}.` };
    try {
      await this.db.query("INSERT INTO reservation (slot_id, guest, party, request_key, deposit_cents) VALUES ($1,$2,$3,$4,$5)", [slotId, guest, party, requestKey, DEPOSIT_CENTS * party]);
    } catch (e) {
      if ((e as { code?: string }).code !== "23505") throw e;
      this.note(`Refused a second booking of ${slot.data.name} at ${label(slot.data.time)}`);
      return { status: 409, message: "Someone else just took that table." };
    }
    this.note(`${guest} booked ${slot.data.name} at ${label(slot.data.time)}`);
    return { status: 201, message: `Booked ${slot.data.name} at ${label(slot.data.time)}. Test deposit $${(DEPOSIT_CENTS * party) / 100}.` };
  }

  async cancel(reservationId: number) {
    const { rows } = await this.db.query<{ slot_id: number }>("UPDATE reservation SET cancelled = true WHERE id = $1 AND NOT cancelled RETURNING slot_id", [reservationId]);
    if (!rows[0]) return false;
    const s = (await this.db.query<{ data: Slot }>("SELECT data FROM slot WHERE id = $1", [rows[0].slot_id])).rows[0].data;
    this.note(`Cancellation: ${s.name} at ${label(s.time)} is open again, deposit returned`);
    return true;
  }

  async setHidden(key: string, hide: boolean) {
    if (!this.feed.slots.some((s) => s.key === key)) return false;
    await this.db.query(hide ? "INSERT INTO hidden VALUES ($1) ON CONFLICT DO NOTHING" : "DELETE FROM hidden WHERE key = $1", [key]);
    this.note(`Editor ${hide ? "hid" : "restored"} ${this.feed.slots.find((s) => s.key === key)!.name}`);
    return true;
  }

  async state() {
    const reservations = (await this.db.query<{ id: number; guest: string; party: number; deposit_cents: number; data: Slot }>(
      "SELECT r.id, r.guest, r.party, r.deposit_cents, s.data FROM reservation r JOIN slot s ON s.id = r.slot_id WHERE NOT r.cancelled ORDER BY r.id",
    )).rows.map((r) => ({ id: r.id, guest: r.guest, party: r.party, deposit: r.deposit_cents / 100, name: r.data.name, time: r.data.time }));
    const hidden = new Set((await this.db.query<{ key: string }>("SELECT key FROM hidden")).rows.map((r) => r.key));
    const venues = [...new Map(this.feed.slots.map((s) => [s.key, s])).values()].map((s) => ({ key: s.key, name: s.name, area: s.area, hidden: hidden.has(s.key) }));
    const { read, duplicates, rejected, slots } = this.feed;
    return { reservations, venues, events: this.events, feeds: { read, duplicates, tables: slots.length, rejected } };
  }
}

export const label = (t: number) => `${((Math.floor(t / 60) + 11) % 12) + 1}:${String(t % 60).padStart(2, "0")} ${t >= 720 ? "PM" : "AM"}`;
