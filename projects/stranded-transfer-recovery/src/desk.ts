import { DatabaseSync } from "node:sqlite";
import { PartnerTimeout, Partners, WorkerCrash, type Answer } from "./partners.js";
import { refusal } from "./rules.js";
import { DROP, SCHEMA } from "./store.js";
import type { Account, Action, Behaviour, HistoryEvent, Partner, Posting, Status, Transfer } from "./types.js";

export class Refused extends Error {
  constructor(message: string, readonly status: 404 | 409 | 410 | 422 = 409) {
    super(message);
  }
}

export interface NewTransfer {
  recipient: string;
  cents: number;
  behaviour: Behaviour;
  idempotencyKey: string;
}

interface Row {
  id: string;
  recipient: string;
  cents: number;
  behaviour: Behaviour;
  partner: Partner;
  status: Status;
}

type Move = [from: Account, to: Account];

const MAX_TRANSFERS = 40;
const MAX_EVENTS = 200;
const payoutStep = (partner: Partner) => `pay the bank through partner ${partner}`;
const payoutKey = (id: string, partner: Partner) => `${id}:payout:${partner}`;
const account = (partner: Partner): Account => (partner === "A" ? "partnerA" : "partnerB");

export class Desk {
  readonly db: DatabaseSync;
  private partners: Partners;
  private queues = new Map<string, Promise<unknown>>();

  constructor(path: string) {
    this.db = new DatabaseSync(path);
    this.db.exec(SCHEMA);
    this.partners = new Partners(this.db);
  }

  create(input: NewTransfer): Promise<Transfer> {
    const same = this.db.prepare("SELECT * FROM transfers WHERE idempotency_key = ?").get(input.idempotencyKey) as
      | Row
      | undefined;
    if (same) {
      if (same.cents !== input.cents || same.recipient !== input.recipient || same.behaviour !== input.behaviour) {
        return Promise.reject(new Refused("This idempotency key was already used for a different transfer.", 422));
      }
      return this.inOrder(same.id, async () => this.get(same.id));
    }
    const { n } = this.db.prepare("SELECT COUNT(*) AS n FROM transfers").get() as { n: number };
    if (n >= MAX_TRANSFERS) return Promise.reject(new Refused("The demo is full. Press Reset sample data."));
    const id = `TR-${1001 + n}`;
    this.db
      .prepare("INSERT INTO transfers (id, idempotency_key, recipient, cents, behaviour) VALUES (?, ?, ?, ?, ?)")
      .run(id, input.idempotencyKey, input.recipient, input.cents, input.behaviour);
    return this.inOrder(id, async () => {
      await this.run(id);
      return this.get(id);
    });
  }

  act(id: string, action: Action): Promise<Transfer> {
    return this.inOrder(id, async () => {
      const t = this.row(id);
      const { n } = this.db.prepare("SELECT COUNT(*) AS n FROM history WHERE transfer_id = ?").get(id) as { n: number };
      if (n >= MAX_EVENTS) throw new Refused("This transfer's history is full. Press Reset sample data.");
      const why = refusal(t.status, t.partner, action);
      if (why) {
        this.note(id, "refused", action, why);
        throw new Refused(why);
      }
      this.note(id, "decision", action, "requested by an operator");
      if (action === "check") await this.check(t);
      else if (action === "resend") await this.run(id);
      else if (action === "restart") await this.run(id, true);
      else if (action === "reroute") {
        this.db.prepare("UPDATE transfers SET partner = 'B', status = 'stopped' WHERE id = ?").run(id);
        await this.run(id);
      } else await this.refund(t);
      return this.get(id);
    });
  }

  /** The workflow. It can be run again at any point: a step with a recorded result is not repeated. */
  private async run(id: string, replay = false): Promise<void> {
    const t = this.row(id);
    const step = (name: string, move: Move | null, detail: string) =>
      this.step(t, name, move, async () => detail, replay);

    await step("screen the recipient", null, "no sanctions match (simulated provider)");
    await step("hold the customer's dollars", ["customer", "onramp"], "debited once");
    await step("convert USD to USDC", ["onramp", "wallet"], "on-ramp confirmed (simulated)");
    if (t.partner === "B") {
      await step("recall USDC from partner A", ["partnerA", "wallet"], "returned after the rejection");
    }
    await step(`send USDC to partner ${t.partner}`, ["wallet", account(t.partner)], "confirmed on chain (simulated)");

    const name = payoutStep(t.partner);
    if (this.result(id, name) === undefined) {
      this.schedule(id, name, `idempotency key ${payoutKey(id, t.partner)}`);
      try {
        const answer = await this.partners.submit(t.partner, id, payoutKey(id, t.partner), t.behaviour);
        this.settle(t, answer, "partner answered");
      } catch (e) {
        if (e instanceof PartnerTimeout) {
          this.note(id, "timed_out", name, "no answer in time. The request may or may not have arrived.");
          this.setStatus(id, "unknown");
        } else if (e instanceof WorkerCrash) {
          this.note(id, "crashed", name, "the worker stopped before it could record the answer");
          this.setStatus(id, "stopped");
        } else throw e;
      }
    }
  }

  private async check(t: Row): Promise<void> {
    const answer = await this.partners.status(payoutKey(t.id, t.partner));
    if (answer === "not_found") {
      // Not proof of failure: the request can still be on its way.
      this.note(t.id, "no_record", payoutStep(t.partner),
        `partner ${t.partner} has no record of it yet. The request may still be on its way.`);
    } else this.settle(t, answer, "partner answered the status request");
  }

  private settle(t: Row, answer: Answer, how: string): void {
    const paid = answer === "paid";
    this.complete(t, payoutStep(t.partner), paid ? [account(t.partner), "recipient"] : null, `${how}: ${answer}`,
      paid ? "completed" : "rejected");
  }

  private async refund(t: Row): Promise<void> {
    const step = (name: string, move: Move) => this.step(t, name, move, async () => "done", false);
    await step(`recall USDC from partner ${t.partner}`, [account(t.partner), "wallet"]);
    await step("convert USDC back to USD", ["wallet", "onramp"]);
    await step("release the dollars to the customer", ["onramp", "customer"]);
    this.setStatus(t.id, "refunded");
  }

  private async step(t: Row, name: string, move: Move | null, work: () => Promise<string>, replay: boolean) {
    const done = this.result(t.id, name);
    if (done !== undefined) {
      if (replay) this.note(t.id, "replayed", name, "recorded result reused, not run again");
      return;
    }
    this.schedule(t.id, name, "");
    this.complete(t, name, move, await work());
  }

  /** The result, its ledger posting and the new status are saved together or not at all. */
  private complete(t: Row, step: string, move: Move | null, detail: string, status?: Status): void {
    this.db.exec("BEGIN");
    try {
      this.note(t.id, "completed", step, detail);
      if (move) {
        this.db
          .prepare("INSERT INTO postings (transfer_id, step, src, dst, cents) VALUES (?, ?, ?, ?, ?)")
          .run(t.id, step, move[0], move[1], t.cents);
      }
      if (status) this.setStatus(t.id, status);
      this.db.exec("COMMIT");
    } catch (e) {
      this.db.exec("ROLLBACK");
      throw e;
    }
  }

  private schedule(id: string, step: string, detail: string): void {
    const seen = this.db
      .prepare("SELECT 1 FROM history WHERE transfer_id = ? AND step = ? AND type = 'scheduled'")
      .get(id, step);
    if (!seen) this.note(id, "scheduled", step, detail);
  }

  private result(id: string, step: string): string | undefined {
    const row = this.db
      .prepare("SELECT detail FROM history WHERE transfer_id = ? AND step = ? AND type = 'completed'")
      .get(id, step) as { detail: string } | undefined;
    return row?.detail;
  }

  private note(id: string, type: HistoryEvent["type"], step: string, detail: string): void {
    this.db.prepare("INSERT INTO history (transfer_id, type, step, detail) VALUES (?, ?, ?, ?)").run(id, type, step, detail);
  }

  private setStatus(id: string, status: Status): void {
    this.db.prepare("UPDATE transfers SET status = ? WHERE id = ?").run(status, id);
  }

  /** One thing at a time per transfer, so that a double click cannot run two decisions side by side. */
  private inOrder<T>(id: string, job: () => Promise<T>): Promise<T> {
    const next = (this.queues.get(id) ?? Promise.resolve()).then(job);
    this.queues.set(id, next.catch(() => undefined));
    return next;
  }

  private row(id: string): Row {
    const row = this.db.prepare("SELECT * FROM transfers WHERE id = ?").get(id) as Row | undefined;
    if (!row) throw new Refused(`There is no transfer ${id}.`, 404);
    return row;
  }

  get(id: string): Transfer {
    const t = this.row(id);
    const postings = this.db
      .prepare('SELECT seq, step, src AS "from", dst AS "to", cents FROM postings WHERE transfer_id = ? ORDER BY seq')
      .all(id) as unknown as Posting[];
    const position: Transfer["position"] = {
      customer: t.cents, onramp: 0, wallet: 0, partnerA: 0, partnerB: 0, recipient: 0,
    };
    for (const p of postings) {
      position[p.from] -= p.cents;
      position[p.to] += p.cents;
    }
    const history = this.db
      .prepare("SELECT seq, type, step, detail FROM history WHERE transfer_id = ? ORDER BY seq")
      .all(id) as unknown as HistoryEvent[];
    const { paid } = this.db
      .prepare("SELECT COUNT(*) AS paid FROM partner_requests WHERE transfer_id = ? AND status = 'paid'")
      .get(id) as { paid: number };
    return {
      id: t.id, recipient: t.recipient, cents: t.cents, status: t.status, partner: t.partner,
      position, history, postings,
      // The partners' own record. It is shown only once we have their answer.
      bankPayments: t.status === "completed" || t.status === "refunded" ? paid : 0,
      requests: { A: this.partnerRequests(id, "A"), B: this.partnerRequests(id, "B") },
    };
  }

  list(): Transfer[] {
    const rows = this.db.prepare("SELECT id FROM transfers ORDER BY num").all() as { id: string }[];
    return rows.map((r) => this.get(r.id));
  }

  partnerRequests(id: string, partner: Partner): number {
    const { n } = this.db
      .prepare("SELECT COALESCE(SUM(attempts), 0) AS n FROM partner_requests WHERE transfer_id = ? AND partner = ?")
      .get(id, partner) as { n: number };
    return n;
  }

  async reset(): Promise<void> {
    this.db.exec(DROP + SCHEMA);
    this.queues.clear();
    await this.create({
      recipient: "Coffee exporter, Colombia", cents: 25_000_000, behaviour: "timeout_rejected", idempotencyKey: "sample-1",
    });
    await this.create({
      recipient: "Furniture maker, Vietnam", cents: 1_840_000, behaviour: "pays", idempotencyKey: "sample-2",
    });
  }

  close(): void {
    this.db.close();
  }
}
