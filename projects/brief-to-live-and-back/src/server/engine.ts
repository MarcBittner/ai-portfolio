import { createHmac, randomBytes, timingSafeEqual } from "node:crypto";
import { DatabaseSync } from "node:sqlite";
import { cash, type Decisions, type Facts, feesLost, isPast, monthName, openQuestions, readBrief, SAMPLES, type Settings, settle } from "../shared/brief";
import type { Cell, Copy, DeskState, Look, OrderState, OrderView, Plan, Receipt, System, Traffic } from "../shared/types";
import { MAX_ORDERS, SYSTEMS } from "../shared/types";
import { person } from "./people";
import { type Data, Down, Systems } from "./systems";

/** Something the person asking can put right. Its text is shown as it is. */
export class Refused extends Error {}

export interface OrderInput {
  key: string;
  name: string;
  email: string;
  phone: string;
  optIn: boolean;
  card: "works" | "declined" | "closes";
}
export type Outcome = "done" | "waiting" | "declined" | "sold out" | "closed";

interface IdeaRow {
  id: number;
  ws: string;
  slug: string;
  state: "draft" | "live" | "closing" | "closed";
  brief: string;
  facts: Facts;
  decisions: Decisions;
  copy: Copy;
  look: Look;
  secret: string | null;
  note: string;
  sent: number;
}
interface OrderRow {
  id: number;
  idea: number;
  key: string;
  attempt: number;
  state: OrderState;
  name: string | null;
  email: string | null;
  phone: string | null;
  opt_in: number;
  bonus: number;
  charge: string;
  reference: string;
}
type Action = "contact" | "leave" | "receipt" | "closing" | "forget" | "sale" | "return" | "giveBack";
const TO: Record<Action, System> = {
  contact: "crm", leave: "crm", receipt: "email", closing: "email", forget: "email", sale: "warehouse", return: "warehouse", giveBack: "payments",
};
const MAX_DESKS = 80;

export interface PublicPage {
  live: boolean;
  slug: string;
  facts: Facts;
  settings: Settings;
  copy: Copy;
  look: Look;
  left: number | null;
  bonusLeft: number | null;
  note: string;
}

export function ownWords(facts: Facts): Copy {
  return { headline: facts.name, lead: facts.points[0] ?? "", points: facts.points.slice(1), source: "brief", note: "" };
}

export class Desk {
  private db: DatabaseSync;
  private sys: Systems;
  private secret: string;

  constructor(path: string, private opts: { now?: () => number; afterCall?: () => void } = {}) {
    const db = (this.db = new DatabaseSync(path));
    db.exec(`
      PRAGMA journal_mode = WAL; PRAGMA synchronous = NORMAL; PRAGMA foreign_keys = ON;
      CREATE TABLE IF NOT EXISTS setting (key TEXT PRIMARY KEY, value TEXT NOT NULL);
      CREATE TABLE IF NOT EXISTS workspace (id TEXT PRIMARY KEY, seen INTEGER NOT NULL);
      CREATE TABLE IF NOT EXISTS idea (
        id INTEGER PRIMARY KEY, ws TEXT NOT NULL REFERENCES workspace(id) ON DELETE CASCADE, slug TEXT NOT NULL UNIQUE,
        state TEXT NOT NULL DEFAULT 'draft', brief TEXT NOT NULL, facts TEXT NOT NULL, decisions TEXT NOT NULL DEFAULT '{}',
        copy TEXT NOT NULL, look TEXT NOT NULL DEFAULT 'ember', secret TEXT, note TEXT NOT NULL DEFAULT '', sent INTEGER NOT NULL DEFAULT 0);
      CREATE INDEX IF NOT EXISTS idea_ws ON idea (ws, id);
      CREATE TABLE IF NOT EXISTS orders (
        id INTEGER PRIMARY KEY AUTOINCREMENT, idea INTEGER NOT NULL REFERENCES idea(id) ON DELETE CASCADE, key TEXT NOT NULL,
        attempt INTEGER NOT NULL DEFAULT 1, state TEXT NOT NULL, name TEXT, email TEXT, phone TEXT, opt_in INTEGER NOT NULL,
        bonus INTEGER NOT NULL DEFAULT 0, charge TEXT NOT NULL, reference TEXT NOT NULL DEFAULT '', UNIQUE (idea, key));
      CREATE INDEX IF NOT EXISTS orders_person ON orders (idea, email);
      CREATE TABLE IF NOT EXISTS event (
        id TEXT PRIMARY KEY, ws TEXT NOT NULL REFERENCES workspace(id) ON DELETE CASCADE, body TEXT NOT NULL,
        signature TEXT NOT NULL, sent INTEGER NOT NULL DEFAULT 0, seen INTEGER NOT NULL DEFAULT 0);
      CREATE INDEX IF NOT EXISTS event_open ON event (ws) WHERE sent = 0;
      CREATE TABLE IF NOT EXISTS task (
        id INTEGER PRIMARY KEY AUTOINCREMENT, ws TEXT NOT NULL REFERENCES workspace(id) ON DELETE CASCADE,
        orders INTEGER NOT NULL REFERENCES orders(id) ON DELETE CASCADE, system TEXT NOT NULL, action TEXT NOT NULL,
        done INTEGER NOT NULL DEFAULT 0, tries INTEGER NOT NULL DEFAULT 0, next_at INTEGER NOT NULL DEFAULT 0,
        UNIQUE (orders, action));
      CREATE INDEX IF NOT EXISTS task_open ON task (next_at) WHERE done = 0;
    `);
    this.sys = new Systems(db);
    db.prepare("INSERT OR IGNORE INTO setting VALUES ('events', ?)").run(randomBytes(24).toString("hex"));
    this.secret = String(db.prepare("SELECT value FROM setting WHERE key = 'events'").get()!.value);
  }

  close(): void {
    this.db.close();
  }
  private now(): number {
    return this.opts.now?.() ?? Date.now();
  }
  private tx<T>(work: () => T): T {
    this.db.exec("BEGIN IMMEDIATE");
    try {
      const out = work();
      this.db.exec("COMMIT");
      return out;
    } catch (e) {
      this.db.exec("ROLLBACK");
      throw e;
    }
  }

  // --- The desk of one browser --------------------------------------------------------------------------------------

  open(ws: string): void {
    const known = this.db.prepare("UPDATE workspace SET seen = ? WHERE id = ?").run(this.now(), ws).changes;
    if (known) return;
    this.tx(() => {
      this.db.prepare("INSERT INTO workspace VALUES (?, ?)").run(ws, this.now());
      this.db.prepare("DELETE FROM workspace WHERE id NOT IN (SELECT id FROM workspace ORDER BY seen DESC LIMIT ?)").run(MAX_DESKS);
      this.blank(ws, SAMPLES[0]!.text);
    });
  }
  reset(ws: string): void {
    this.db.prepare("DELETE FROM workspace WHERE id = ?").run(ws);
    this.open(ws);
  }
  private blank(ws: string, brief: string): void {
    const facts = readBrief(brief, new Date(this.now()));
    this.db.prepare("INSERT INTO idea (ws, slug, brief, facts, copy) VALUES (?, ?, ?, ?, ?)")
      .run(ws, randomBytes(6).toString("hex"), brief, JSON.stringify(facts), JSON.stringify(ownWords(facts)));
  }
  /** Moves on once an idea is closed. Contacts who asked for more news are still in the CRM. */
  next(ws: string): void {
    if (this.idea(ws).state !== "closed") throw new Refused("The current idea is still open. Close it first.");
    this.blank(ws, SAMPLES[1]!.text);
  }

  private read(r: Record<string, unknown> | undefined): IdeaRow | null {
    if (!r) return null;
    return { ...r, facts: JSON.parse(String(r.facts)), decisions: JSON.parse(String(r.decisions)), copy: JSON.parse(String(r.copy)) } as unknown as IdeaRow;
  }
  private idea(ws: string): IdeaRow {
    const row = this.read(this.db.prepare("SELECT * FROM idea WHERE ws = ? ORDER BY id DESC LIMIT 1").get(ws));
    if (!row) throw new Refused("This desk is not open.");
    return row;
  }
  private draft(ws: string): IdeaRow {
    const i = this.idea(ws);
    if (i.state !== "draft") throw new Refused("The page is out, so its brief is locked.");
    return i;
  }

  setBrief(ws: string, brief: string): void {
    const i = this.draft(ws);
    const facts = readBrief(brief, new Date(this.now()));
    this.db.prepare("UPDATE idea SET brief = ?, facts = ?, copy = ? WHERE id = ?").run(brief, JSON.stringify(facts), JSON.stringify(ownWords(facts)), i.id);
  }
  /** Copy written for an earlier wording of the brief is dropped, not mixed in. */
  setCopy(ws: string, brief: string, copy: Copy): boolean {
    const i = this.draft(ws);
    if (i.brief !== brief) return false;
    this.db.prepare("UPDATE idea SET copy = ? WHERE id = ?").run(JSON.stringify(copy), i.id);
    return true;
  }
  decide(ws: string, d: Decisions): void {
    const i = this.draft(ws);
    if (d.ship && isPast(d.ship, new Date(this.now()))) throw new Refused("That month has passed. Choose this month or a later one.");
    const all = Object.fromEntries(Object.entries({ ...i.decisions, ...d }).filter(([, v]) => v !== undefined && v !== null));
    this.db.prepare("UPDATE idea SET decisions = ? WHERE id = ?").run(JSON.stringify(all), i.id);
  }
  clearDecision(ws: string, which: keyof Decisions): void {
    const i = this.draft(ws);
    const { [which]: _, ...rest } = i.decisions;
    this.db.prepare("UPDATE idea SET decisions = ? WHERE id = ?").run(JSON.stringify(rest), i.id);
  }
  setLook(ws: string, look: Look): void {
    this.db.prepare("UPDATE idea SET look = ? WHERE id = ?").run(look, this.draft(ws).id);
  }

  goLive(ws: string): { slug: string } {
    const i = this.draft(ws);
    const open = openQuestions(i.facts, i.decisions);
    if (open.length) throw new Refused(`The page cannot go out while ${open.length === 1 ? "a question is" : "questions are"} still open.`);
    if (!i.facts.name) throw new Refused("The brief does not say what this is. Its first line becomes the headline.");
    this.db.prepare("UPDATE idea SET state = 'live', secret = ? WHERE id = ?").run(randomBytes(24).toString("hex"), i.id);
    return { slug: i.slug };
  }

  // --- The public page ----------------------------------------------------------------------------------------------

  private counts(i: IdeaRow): { sold: number; left: number | null; bonusLeft: number | null } {
    const sold = Number(this.db.prepare("SELECT count(*) n FROM orders WHERE idea = ? AND state <> 'declined'").get(i.id)!.n);
    const { units } = settle(i.facts, i.decisions);
    return {
      sold, left: units === null ? null : Math.max(0, units - sold),
      bonusLeft: i.facts.bonus ? Math.max(0, Math.min(i.facts.bonus.count, units ?? Infinity) - sold) : null,
    };
  }
  private view(i: IdeaRow): PublicPage {
    const { left, bonusLeft } = this.counts(i);
    return { live: i.state === "live" || i.state === "draft", slug: i.slug, facts: i.facts, settings: settle(i.facts, i.decisions), copy: i.copy, look: i.look, left, bonusLeft, note: i.note };
  }
  preview(ws: string): PublicPage {
    return this.view(this.idea(ws));
  }
  page(slug: string): PublicPage | null {
    const i = this.read(this.db.prepare("SELECT * FROM idea WHERE slug = ? AND state <> 'draft'").get(slug));
    return i && this.view(i);
  }

  order(slug: string, input: OrderInput): { outcome: Outcome } {
    const i = this.read(this.db.prepare("SELECT * FROM idea WHERE slug = ?").get(slug));
    if (!i || i.state !== "live") return { outcome: "closed" };
    const s = settle(i.facts, i.decisions);
    const email = input.email.trim().toLowerCase();
    // The place is taken before the card is touched, so the last one cannot be sold twice.
    const taken = this.tx((): Outcome | OrderRow => {
      const was = this.db.prepare("SELECT * FROM orders WHERE idea = ? AND key = ?").get(i.id, input.key) as unknown as OrderRow | undefined;
      if (was && was.state !== "declined") return was.state === "waiting for payment" ? "waiting" : "done";
      const { sold, left, bonusLeft } = this.counts(i);
      if (left === 0 || sold >= MAX_ORDERS) return "sold out";
      this.db.prepare(`
        INSERT INTO orders (idea, key, state, name, email, phone, opt_in, bonus, charge) VALUES (?, ?, 'waiting for payment', ?, ?, ?, ?, ?, ?)
        ON CONFLICT (idea, key) DO UPDATE SET attempt = attempt + 1, state = excluded.state, name = excluded.name, email = excluded.email,
          phone = excluded.phone, opt_in = excluded.opt_in, bonus = excluded.bonus`)
        .run(i.id, input.key, input.name.trim(), email, s.phone === "optional" ? input.phone.trim() : "", input.optIn ? 1 : 0, bonusLeft ? 1 : 0, s.charge);
      return this.db.prepare("SELECT * FROM orders WHERE idea = ? AND key = ?").get(i.id, input.key) as unknown as OrderRow;
    });
    if (typeof taken === "string") return { outcome: taken };
    if (s.charge === "none") {
      this.tx(() => this.accept(i, taken));
    } else {
      const amount = i.facts.price!;
      const ok = this.sys.charge(i.ws, this.chargeKey(taken), s.charge === "ship" ? "hold" : "charge", { name: taken.name!, email, amount, card: input.card });
      if (!ok) {
        this.db.prepare("UPDATE orders SET state = 'declined', name = NULL, email = NULL, phone = NULL, bonus = 0 WHERE id = ?").run(taken.id);
        return { outcome: "declined" };
      }
      const body = JSON.stringify({ id: `evt-${taken.id}-${taken.attempt}`, order: taken.id, amount });
      this.db.prepare("INSERT OR IGNORE INTO event (id, ws, body, signature) VALUES (?, ?, ?, ?)").run(`evt-${taken.id}-${taken.attempt}`, i.ws, body, this.sign(body));
    }
    this.drain(i.ws);
    const now = this.db.prepare("SELECT state FROM orders WHERE id = ?").get(taken.id)!.state;
    return { outcome: now === "waiting for payment" ? "waiting" : "done" };
  }
  private chargeKey(o: OrderRow): string {
    return `charge-${o.id}-${o.attempt}`;
  }

  // --- Payment confirmations ----------------------------------------------------------------------------------------

  private sign(body: string): string {
    return createHmac("sha256", this.secret).update(body).digest("hex");
  }
  events(ws: string): { body: string; signature: string }[] {
    return this.db.prepare("SELECT body, signature FROM event WHERE ws = ? ORDER BY rowid").all(ws) as { body: string; signature: string }[];
  }
  /** Card processors repeat events and send them late. The first copy counts, whenever it comes. */
  webhook(body: string, signature: string): "taken" | "seen before" {
    const good = Buffer.from(this.sign(body));
    const given = Buffer.from(signature);
    if (given.length !== good.length || !timingSafeEqual(given, good)) throw new Refused("The event's signature is wrong.");
    const e = JSON.parse(body) as { id: string; order: number };
    return this.tx(() => {
      if (!this.db.prepare("UPDATE event SET seen = 1 WHERE id = ? AND seen = 0").run(e.id).changes) return "seen before";
      const o = this.db.prepare("SELECT * FROM orders WHERE id = ?").get(e.order) as unknown as OrderRow | undefined;
      if (o?.state === "waiting for payment") this.accept(this.byId(o.idea), o);
      return "taken";
    });
  }
  private byId(id: number): IdeaRow {
    return this.read(this.db.prepare("SELECT * FROM idea WHERE id = ?").get(id))!;
  }
  private accept(i: IdeaRow, o: OrderRow): void {
    this.db.prepare("UPDATE orders SET state = 'done' WHERE id = ?").run(o.id);
    for (const a of ["contact", "receipt", "sale"] as const) this.add(i.ws, o.id, a);
    if (i.state !== "live") this.unwind(i, { ...o, state: "done" });
  }

  // --- Work for the other systems -----------------------------------------------------------------------------------

  private add(ws: string, order: number, action: Action): void {
    this.db.prepare("INSERT OR IGNORE INTO task (ws, orders, system, action) VALUES (?, ?, ?, ?)").run(ws, order, TO[action], action);
  }

  setDown(ws: string, system: System, down: boolean): void {
    this.sys.setDown(ws, system, down);
    if (!down) {
      this.db.prepare("UPDATE task SET next_at = 0 WHERE ws = ? AND system = ? AND done = 0").run(ws, system);
      this.drain(ws);
    }
  }

  /**
   * Does everything that is due. A task runs only after the earlier tasks of the same order for the same system, so a
   * contact is never removed before it was added. A system that is down is asked again after 1, 2, 4 and then 8 seconds.
   */
  drain(only?: string): void {
    const events = this.db.prepare(`
      SELECT rowid, * FROM event WHERE sent = 0 AND (?1 IS NULL OR ws = ?1)
        AND NOT EXISTS (SELECT 1 FROM down d WHERE d.ws = event.ws AND d.system = 'payments') ORDER BY rowid`).all(only ?? null);
    for (const e of events) {
      this.webhook(String(e.body), String(e.signature));
      this.db.prepare("UPDATE event SET sent = 1 WHERE id = ?").run(String(e.id));
    }
    const due = this.db.prepare(`
      SELECT t.* FROM task t WHERE t.done = 0 AND t.next_at <= ?1 AND (?2 IS NULL OR t.ws = ?2)
        AND NOT EXISTS (SELECT 1 FROM task e WHERE e.orders = t.orders AND e.system = t.system AND e.done = 0 AND e.id < t.id)
      ORDER BY t.id LIMIT 200`);
    for (;;) {
      const tasks = due.all(this.now(), only ?? null);
      if (!tasks.length) return;
      for (const t of tasks) this.run(t as unknown as { id: number; ws: string; orders: number; action: Action; tries: number });
    }
  }

  private run(t: { id: number; ws: string; orders: number; action: Action; tries: number }): void {
    const o = this.db.prepare("SELECT * FROM orders WHERE id = ?").get(t.orders) as unknown as OrderRow;
    const i = this.byId(o.idea);
    let bounced = false;
    try {
      bounced = !this.call(i, o, t.action);
      this.opts.afterCall?.();
    } catch (e) {
      if (!(e instanceof Down)) throw e;
      const wait = Math.min(8, 2 ** Math.min(t.tries, 3)) * 1000;
      this.db.prepare("UPDATE task SET tries = tries + 1, next_at = ? WHERE id = ?").run(this.now() + wait, t.id);
      return;
    }
    this.tx(() => {
      this.db.prepare("UPDATE task SET done = 1 WHERE id = ?").run(t.id);
      this.then(i, o, t.action, bounced);
    });
  }

  /** One call to one system. False means that a refund bounced. */
  private call(i: IdeaRow, o: OrderRow, a: Action): boolean {
    const { ws } = i;
    const email = o.email!;
    // The last of a person's orders to reach this step does it. An order is passed once its own step is done, not once it
    // is erased: that waits for the other systems too, and then each order would leave the step to the other.
    const alone = () => !this.db.prepare(`
      SELECT 1 FROM orders o WHERE idea = ? AND email = ? AND id <> ? AND state NOT IN ('erased', 'declined')
        AND NOT EXISTS (SELECT 1 FROM task t WHERE t.orders = o.id AND t.action = ? AND t.done = 1)`).get(o.idea, email, o.id, a);
    const amount = o.charge === "now" ? i.facts.price! : 0;
    const row = (event: string, cents: number) =>
      this.sys.record(ws, `${event}-${o.id}`, {
        person: createHmac("sha256", i.secret!).update(email).digest("hex").slice(0, 16), event, amount: cents, day: new Date(this.now()).toISOString().slice(0, 10),
      });
    if (a === "giveBack") return this.sys.giveBack(ws, `back-${o.id}`, this.chargeKey(o));
    if (a === "contact") this.sys.contact(ws, { email, name: o.name!, phone: o.phone ?? "", optIn: !!o.opt_in, tag: i.facts.name });
    if (a === "receipt") this.sys.send(ws, `receipt-${o.id}`, email, ...receipt(i, o));
    if (a === "closing") this.sys.send(ws, `closing-${o.id}`, email, ...closing(i, o));
    if (a === "sale") row(o.charge === "none" ? "signup" : "order", amount);
    if (a === "return") row("closed", -amount);
    // Someone with a second order that is still open keeps their contact until that one is settled too.
    if (a === "leave" && alone()) this.sys.leave(ws, email, i.facts.name);
    if (a === "forget" && alone()) this.sys.forget(ws, email);
    return true;
  }

  private then(i: IdeaRow, o: OrderRow, a: Action, bounced: boolean): void {
    if (a === "giveBack") {
      if (bounced) this.setState(o.id, "refund failed");
      else this.moneyBack(i, o);
    }
    if (a === "closing") {
      this.add(i.ws, o.id, "leave");
      this.add(i.ws, o.id, "forget");
    }
    if (a !== "leave" && a !== "forget" && a !== "return") return;
    const left = this.db.prepare("SELECT count(*) n FROM task WHERE orders = ? AND (done = 0)").get(o.id)!.n;
    const finished = this.db.prepare("SELECT count(*) n FROM task WHERE orders = ? AND action IN ('leave', 'forget', 'return')").get(o.id)!.n;
    if (left === 0 && finished === 3) {
      this.db.prepare("UPDATE orders SET state = 'erased', name = NULL, email = NULL, phone = NULL WHERE id = ?").run(o.id);
      this.finish(i.id);
    }
  }
  private setState(id: number, state: OrderState): void {
    this.db.prepare("UPDATE orders SET state = ? WHERE id = ?").run(state, id);
  }

  // --- Taking an idea down ------------------------------------------------------------------------------------------

  drop(ws: string, note: string): void {
    const i = this.idea(ws);
    if (i.state === "draft") throw new Refused("This idea was never live, so there is nothing to take down.");
    if (i.state !== "live") return;
    this.tx(() => {
      this.db.prepare("UPDATE idea SET state = 'closing', note = ? WHERE id = ?").run(note.trim(), i.id);
      const open = this.db.prepare("SELECT * FROM orders WHERE idea = ? AND state = 'done' ORDER BY id").all(i.id) as unknown as OrderRow[];
      for (const o of open) this.unwind(i, o);
      this.finish(i.id);
    });
    this.drain(ws);
  }
  /** Money first, then the message, then the erasing: each step needs what the next one removes. */
  private unwind(i: IdeaRow, o: OrderRow): void {
    if (o.charge === "none") return this.moneyBack(i, o);
    this.setState(o.id, "returning money");
    this.add(i.ws, o.id, "giveBack");
  }
  private moneyBack(i: IdeaRow, o: OrderRow): void {
    this.setState(o.id, "money back");
    this.add(i.ws, o.id, "closing");
    this.add(i.ws, o.id, "return");
  }
  settle(ws: string, order: number, reference: string): void {
    const i = this.idea(ws);
    const o = this.db.prepare("SELECT * FROM orders WHERE id = ? AND idea = ?").get(order, i.id) as unknown as OrderRow | undefined;
    if (o?.state !== "refund failed") throw new Refused("This order is not waiting for a payment by hand.");
    if (!reference.trim()) throw new Refused("Type the payment reference, so that the books show how the money went back.");
    this.tx(() => {
      this.db.prepare("UPDATE orders SET reference = ? WHERE id = ?").run(reference.trim().slice(0, 80), o.id);
      this.moneyBack(i, o);
    });
    this.drain(ws);
  }
  private finish(id: number): void {
    const open = this.db.prepare("SELECT 1 FROM orders WHERE idea = ? AND state NOT IN ('erased', 'declined') LIMIT 1").get(id);
    // Without the key, the codes in the warehouse can no longer be matched to an address.
    if (!open) this.db.prepare("UPDATE idea SET state = 'closed', secret = NULL WHERE id = ? AND state = 'closing'").run(id);
  }

  // --- What the screen shows ----------------------------------------------------------------------------------------

  received(ws: string, system: System): Data[] {
    return this.sys.list(ws, system);
  }

  state(ws: string): DeskState {
    const i = this.idea(ws);
    const rows = this.db.prepare("SELECT * FROM orders WHERE idea = ? ORDER BY id").all(i.id) as unknown as OrderRow[];
    const tasks = this.db.prepare("SELECT t.orders, t.system, t.done, t.tries FROM task t JOIN orders o ON o.id = t.orders WHERE o.idea = ?").all(i.id);
    const cells = new Map<number, Partial<Record<System, Cell>>>();
    const waiting: Partial<Record<System, number>> = {};
    const tries: Partial<Record<System, number>> = {};
    for (const t of tasks) {
      const sys = t.system as System;
      const c = cells.get(Number(t.orders)) ?? {};
      c[sys] = t.done && c[sys] !== "waiting" ? "done" : "waiting";
      cells.set(Number(t.orders), c);
      if (!t.done) {
        waiting[sys] = (waiting[sys] ?? 0) + 1;
        tries[sys] = Math.max(tries[sys] ?? 0, Number(t.tries));
      }
    }
    const unconfirmed = rows.filter((o) => o.state === "waiting for payment").length;
    waiting.payments = (waiting.payments ?? 0) + unconfirmed;
    const orders = rows.map((o): OrderView => {
      const c = cells.get(o.id) ?? {};
      const paid: Cell = o.charge === "none" || o.state === "declined" ? "none" : ["waiting for payment", "refund failed"].includes(o.state) ? "waiting" : "done";
      return {
        id: o.id, state: o.state, name: o.name, email: o.email, phone: o.phone || null, optIn: !!o.opt_in, bonus: !!o.bonus, reference: o.reference,
        cells: { payments: c.payments === "waiting" ? "waiting" : paid, crm: c.crm ?? "none", email: c.email ?? "none", warehouse: c.warehouse ?? "none" },
      };
    });
    return {
      idea: {
        slug: i.slug, state: i.state, brief: i.brief, facts: i.facts, decisions: i.decisions, settings: settle(i.facts, i.decisions),
        open: openQuestions(i.facts, i.decisions), copy: i.copy, look: i.look, note: i.note, ...this.counts(i),
      },
      orders,
      systems: Object.fromEntries(SYSTEMS.map((s) => [s, {
        down: this.sys.isDown(ws, s), waiting: waiting[s] ?? 0, tries: tries[s] ?? 0, count: this.sys.count(ws, s), latest: this.sys.list(ws, s, 3).reverse(),
      }])) as unknown as DeskState["systems"],
      plan: i.state === "live" ? this.plan(i, rows) : null,
      receipt: i.state === "closing" || i.state === "closed" ? this.receipt(i, rows) : null,
    };
  }

  private plan(i: IdeaRow, rows: OrderRow[]): Plan {
    const s = settle(i.facts, i.decisions);
    const open = rows.filter((o) => o.state === "done" || o.state === "waiting for payment");
    const asked = new Set(this.sys.list(i.ws, "crm").filter((c) => c.optIn).map((c) => c.email));
    const people = new Map<string, boolean>();
    for (const o of open) people.set(o.email!, !!o.opt_in || asked.has(o.email) || (people.get(o.email!) ?? false));
    const stay = [...people.values()].filter(Boolean).length;
    const n = open.length;
    return {
      refunds: s.charge === "now" ? n : 0, refundTotal: s.charge === "now" ? n * i.facts.price! : 0, feesLost: feesLost(i.facts.price ?? 0, n, s.charge),
      releases: s.charge === "ship" ? n : 0, signups: s.charge === "none" ? n : 0, unconfirmed: rows.filter((o) => o.state === "waiting for payment").length,
      stay, erase: people.size - stay,
    };
  }
  private receipt(i: IdeaRow, rows: OrderRow[]): Receipt {
    const back = rows.filter((o) => o.state === "erased" || o.state === "money back");
    return {
      refunded: back.filter((o) => o.charge === "now" && !o.reference).length, released: back.filter((o) => o.charge === "ship").length,
      byHand: back.filter((o) => o.reference).length,
      told: Number(this.db.prepare("SELECT count(*) n FROM task t JOIN orders o ON o.id = t.orders WHERE o.idea = ? AND t.action = 'closing' AND t.done = 1").get(i.id)!.n),
      stayed: this.sys.list(i.ws, "crm").filter((c) => c.optIn && !(c.tags as string[]).includes(i.facts.name)).length,
      erased: rows.filter((o) => o.state === "erased").length, personalLeft: rows.filter((o) => o.email !== null).length,
    };
  }

  /** Sixty invented people press the button on the public page. Some press twice, some have a bad card. */
  traffic(ws: string): Traffic {
    const i = this.idea(ws);
    if (i.state !== "live") throw new Refused("The page is not out, so nobody can order.");
    const out: Traffic = { people: 60, presses: 0, orders: 0, declined: 0, soldOut: 0 };
    const phone = settle(i.facts, i.decisions).phone === "optional";
    for (let k = 0; k < 60; k++) {
      const p = person(i.sent + k);
      const input: OrderInput = {
        key: `sent-${i.sent + k}`, name: p.name, email: p.email, phone: phone && k % 3 === 0 ? p.phone : "", optIn: k % 5 < 2,
        card: k % 15 === 7 ? "declined" : i.sent + k === 11 ? "closes" : "works",
      };
      let r: Outcome = "closed";
      for (let press = 0; press < (k % 10 === 3 ? 2 : 1); press++) {
        r = this.order(i.slug, input).outcome;
        out.presses += 1;
      }
      if (r === "declined") out.declined += 1;
      else if (r === "sold out") out.soldOut += 1;
      else out.orders += 1;
    }
    this.db.prepare("UPDATE idea SET sent = sent + 60 WHERE id = ?").run(i.id);
    return out;
  }
}

function receipt(i: IdeaRow, o: OrderRow): [string, string] {
  const s = settle(i.facts, i.decisions);
  const name = i.facts.name;
  if (o.charge === "none") return ["You are on the list", `You are on the list for: ${name}. We write once when there is news, and not for anything else unless you asked.`];
  const paid = o.charge === "now" ? `You paid ${cash(i.facts.price!, i.facts.sign)}.` : `Your card is not charged until it ships.`;
  return ["Your order is in", `${name}. ${paid} It ships in ${monthName(s.ship!)}.${o.bonus ? ` You get ${i.facts.bonus!.what}.` : ""}`];
}
function closing(i: IdeaRow, o: OrderRow): [string, string] {
  const why = i.note || "We decided not to go ahead with this.";
  if (o.charge === "none") return ["We are not going ahead", `${why} We removed you from the list for: ${i.facts.name}.`];
  if (o.charge === "ship") return ["Your order is cancelled and nothing was charged", `${why} Your card was not charged for: ${i.facts.name}.`];
  return [o.reference ? "Your money is back" : "Your money is on its way back", `${why} We returned ${cash(i.facts.price!, i.facts.sign)} for: ${i.facts.name}.`];
}
