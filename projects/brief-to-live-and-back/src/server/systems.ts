import type { DatabaseSync } from "node:sqlite";
import { ROUTES, type System } from "../shared/types";

export class Down extends Error {}
export type Data = Record<string, unknown>;

/** Lets through only what the routing table names for that system. */
export function only(system: System, data: Data): Data {
  return Object.fromEntries(Object.entries(data).filter(([k]) => ROUTES[system].includes(k)));
}

/**
 * Stand-ins for a card processor, a CRM, an email sender and a data warehouse. They keep what they were sent, answer a
 * repeated key with the first result, and can be switched off, which is all the rest of the code relies on.
 */
export class Systems {
  constructor(private db: DatabaseSync) {
    db.exec(`
      CREATE TABLE IF NOT EXISTS received (
        id INTEGER PRIMARY KEY, ws TEXT NOT NULL REFERENCES workspace(id) ON DELETE CASCADE, system TEXT NOT NULL,
        key TEXT NOT NULL, data TEXT NOT NULL, UNIQUE (ws, system, key));
      CREATE TABLE IF NOT EXISTS down (
        ws TEXT NOT NULL REFERENCES workspace(id) ON DELETE CASCADE, system TEXT NOT NULL, PRIMARY KEY (ws, system));
      CREATE INDEX IF NOT EXISTS received_to ON received (ws, json_extract(data, '$.to')) WHERE system = 'email';
    `);
  }

  isDown(ws: string, system: System): boolean {
    return !!this.db.prepare("SELECT 1 FROM down WHERE ws = ? AND system = ?").get(ws, system);
  }
  setDown(ws: string, system: System, down: boolean): void {
    if (down) this.db.prepare("INSERT OR IGNORE INTO down VALUES (?, ?)").run(ws, system);
    else this.db.prepare("DELETE FROM down WHERE ws = ? AND system = ?").run(ws, system);
  }
  list(ws: string, system: System, limit = -1): Data[] {
    const rows = this.db.prepare("SELECT data FROM received WHERE ws = ? AND system = ? ORDER BY id DESC LIMIT ?").all(ws, system, limit);
    return rows.map((r) => JSON.parse(String(r.data)) as Data).reverse();
  }
  count(ws: string, system: System): number {
    return Number(this.db.prepare("SELECT count(*) n FROM received WHERE ws = ? AND system = ?").get(ws, system)!.n);
  }

  private answer(ws: string, system: System): void {
    if (this.isDown(ws, system)) throw new Down(`${system} did not answer`);
  }
  private find(ws: string, system: System, key: string): Data | null {
    const r = this.db.prepare("SELECT data FROM received WHERE ws = ? AND system = ? AND key = ?").get(ws, system, key);
    return r ? (JSON.parse(String(r.data)) as Data) : null;
  }
  private put(ws: string, system: System, key: string, data: Data): void {
    this.db.prepare("INSERT INTO received (ws, system, key, data) VALUES (?, ?, ?, ?) ON CONFLICT (ws, system, key) DO UPDATE SET data = excluded.data")
      .run(ws, system, key, JSON.stringify(only(system, data)));
  }

  /** The charge call itself answers even when confirmations are held back: that is how a card processor fails. */
  charge(ws: string, key: string, kind: "charge" | "hold", d: { name: string; email: string; amount: number; card: string }): boolean {
    if (d.card === "declined") return false;
    if (!this.find(ws, "payments", key)) this.put(ws, "payments", key, { kind, ...d });
    return true;
  }
  /** False when the bank sends the money back because the card is closed. */
  giveBack(ws: string, key: string, chargeKey: string): boolean {
    this.answer(ws, "payments");
    const paid = this.find(ws, "payments", chargeKey);
    if (!paid) throw new Error("there is no such payment");
    const kind = paid.kind === "hold" ? "release" : "refund";
    if (kind === "refund" && paid.card === "closes") return false;
    if (!this.find(ws, "payments", key)) this.put(ws, "payments", key, { kind, amount: paid.amount, email: paid.email });
    return true;
  }

  contact(ws: string, d: { email: string; name: string; phone: string; optIn: boolean; tag: string }): void {
    this.answer(ws, "crm");
    const was = this.find(ws, "crm", d.email);
    const tags = [...new Set([...((was?.tags as string[] | undefined) ?? []), d.tag])];
    const now = { email: d.email, name: d.name, phone: d.phone || (was?.phone ?? ""), optIn: d.optIn || !!was?.optIn, tags };
    this.put(ws, "crm", d.email, now);
  }
  /** Takes the idea off a contact. Someone who never asked for more news is removed altogether. */
  leave(ws: string, email: string, tag: string): void {
    this.answer(ws, "crm");
    const was = this.find(ws, "crm", email);
    if (!was) return;
    if (was.optIn) this.put(ws, "crm", email, { ...was, tags: (was.tags as string[]).filter((t) => t !== tag) });
    else this.db.prepare("DELETE FROM received WHERE ws = ? AND system = 'crm' AND key = ?").run(ws, email);
  }

  send(ws: string, key: string, to: string, subject: string, text: string): void {
    this.answer(ws, "email");
    if (!this.find(ws, "email", key)) this.put(ws, "email", key, { to, subject, text });
  }
  forget(ws: string, email: string): void {
    this.answer(ws, "email");
    this.db.prepare("UPDATE received SET data = json_set(data, '$.to', 'erased') WHERE ws = ? AND system = 'email' AND json_extract(data, '$.to') = ?").run(ws, email);
  }

  record(ws: string, key: string, d: { person: string; event: string; amount: number; day: string }): void {
    this.answer(ws, "warehouse");
    if (!this.find(ws, "warehouse", key)) this.put(ws, "warehouse", key, d);
  }
}
