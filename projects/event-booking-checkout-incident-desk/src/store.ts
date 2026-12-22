import { DatabaseSync } from "node:sqlite";
import type { Booking } from "./types";

export class Store {
  private db = new DatabaseSync(":memory:");

  constructor() {
    this.db.exec(`CREATE TABLE booking (
      id TEXT PRIMARY KEY, kind TEXT NOT NULL, title TEXT NOT NULL, travellers INTEGER NOT NULL CHECK (travellers > 0),
      provider TEXT NOT NULL, release TEXT NOT NULL, total_cents REAL NOT NULL, unit_cents INTEGER NOT NULL,
      status TEXT NOT NULL CHECK (status IN ('confirmed','failed','unknown')), error TEXT, attempts INTEGER NOT NULL)`);
  }

  clear(): void {
    this.db.exec("DELETE FROM booking");
  }

  insert(b: Booking, unitCents: number): void {
    this.db
      .prepare("INSERT INTO booking VALUES (?,?,?,?,?,?,?,?,?,?,?)")
      .run(b.id, b.kind, b.title, b.travellers, b.provider, b.release, b.totalCents, unitCents, b.status, b.error, b.attempts);
  }

  update(b: Booking): void {
    this.db
      .prepare("UPDATE booking SET provider=?, release=?, total_cents=?, status=?, error=?, attempts=? WHERE id=?")
      .run(b.provider, b.release, b.totalCents, b.status, b.error, b.attempts, b.id);
  }

  all(): Booking[] {
    return this.db
      .prepare('SELECT id, kind, title, travellers, provider, release, total_cents AS "totalCents", status, error, attempts FROM booking ORDER BY id')
      .all()
      .map((r) => ({ ...r }) as unknown as Booking);
  }

  unitCents(id: string): number {
    return (this.db.prepare("SELECT unit_cents AS u FROM booking WHERE id=?").get(id) as { u: number }).u;
  }
}
