import { createHash } from "node:crypto";
import { disputeLetter, readNotice } from "./ai.ts";
import type { Letter, NoticeReading, Proposal } from "./ai.ts";
import type { Charge, CarrierRow, InvoiceLine, TerminalRow } from "./data.ts";
import type { Db } from "./db.ts";
import { ingest } from "./feeds.ts";
import { audit } from "./rules.ts";
import type { Range } from "./rules.ts";

export class DeskError extends Error {
  status: number;
  reason: string;

  constructor(status: number, reason: string) {
    super(reason);
    this.status = status;
    this.reason = reason;
  }
}

export interface LogEntry {
  n: number;
  who: string;
  action: string;
  detail: string;
  prev: string;
  hash: string;
}

export const digest = (n: number, who: string, action: string, detail: string, prev: string): string =>
  createHash("sha256").update(JSON.stringify([n, who, action, detail, prev])).digest("hex").slice(0, 16);

export class Desk {
  db: Db;
  sid: string;
  pending: Proposal | null = null;
  letter: Letter | null = null;
  sent = false;

  constructor(db: Db, sid: string) {
    this.db = db;
    this.sid = sid;
  }

  async run() {
    const { rows: lines } = await this.db.query<{ line: string; container: string; charge: Charge; from_day: string; to_day: string; rate: number }>(
      "select line, container, charge, from_day, to_day, rate from invoice_lines order by seq");
    const { rows: terminal } = await this.db.query<{ container: string; code: string; ts: string }>(
      "select container, code, ts from terminal_feed order by id");
    const { rows: carrier } = await this.db.query<{ container: string; name: string; day: string }>(
      "select container, name, day from carrier_feed order by id");
    const { rows: ex } = await this.db.query<{ from_day: string; to_day: string }>(
      "select from_day, to_day from exceptions where sid = $1 order by id", [this.sid]);
    const ing = ingest(
      terminal.map((r): TerminalRow => [r.container, r.code, r.ts]),
      carrier.map((r): CarrierRow => [r.container, r.name, r.day]),
    );
    const invoice: InvoiceLine[] = lines.map((l) => ({ line: l.line, container: l.container, charge: l.charge, from: l.from_day, to: l.to_day, rate: l.rate }));
    const extra = ex.map((e): Range => [e.from_day, e.to_day]);
    return { ...audit(ing.events, invoice, extra), feeds: ing.health };
  }

  async log(who: string, action: string, detail: string): Promise<void> {
    const { rows } = await this.db.query<{ n: number; hash: string }>(
      "select n, hash from audit_log where sid = $1 order by n desc limit 1", [this.sid]);
    const n = (rows[0]?.n ?? 0) + 1;
    const prev = rows[0]?.hash ?? "";
    await this.db.query("insert into audit_log values ($1,$2,$3,$4,$5,$6,$7)",
      [this.sid, n, who, action, detail, prev, digest(n, who, action, detail, prev)]);
  }

  async entries(): Promise<LogEntry[]> {
    const { rows } = await this.db.query<LogEntry>(
      "select n, who, action, detail, prev, hash from audit_log where sid = $1 order by n", [this.sid]);
    return rows;
  }

  async verifyChain(): Promise<boolean> {
    let prev = "";
    for (const e of await this.entries()) {
      if (e.prev !== prev || e.hash !== digest(e.n, e.who, e.action, e.detail, e.prev)) return false;
      prev = e.hash;
    }
    return true;
  }

  async audited() {
    const out = await this.run();
    await this.log("rules", "invoice_audited", `dispute $${out.totals.dispute.toLocaleString("en-US")}`);
    return out;
  }

  async read(text: string, visitor = ""): Promise<NoticeReading> {
    const out = await readNotice(text, visitor);
    this.pending = out.proposal;
    await this.log(out.source, "notice_read", this.pending ? "exception proposed" : "nothing proposed");
    return out;
  }

  async apply(approver: string) {
    if (!approver.trim()) throw new DeskError(422, "a person has to put their name on an exception");
    if (!this.pending) throw new DeskError(409, "there is no checked exception to apply");
    const before = (await this.run()).totals.dispute;
    const { from, to } = this.pending;
    await this.db.query("insert into exceptions (sid, from_day, to_day) values ($1,$2,$3)", [this.sid, from, to]);
    await this.log(approver.trim().slice(0, 40), "exception_applied", `${from} to ${to}`);
    this.pending = null;
    this.letter = null;
    this.sent = false;
    const result = await this.run();
    return { before, after: result.totals.dispute, audit: result };
  }

  async draft(visitor = ""): Promise<Letter> {
    this.letter = await disputeLetter(await this.run(), visitor);
    await this.log(this.letter.tier === "offline" ? "template" : "model", "dispute_drafted", this.letter.check);
    return this.letter;
  }

  async send(approver: string) {
    if (!approver.trim()) {
      await this.log("unknown", "send_refused", "no approver");
      throw new DeskError(403, "a person has to approve the dispute before it is sent");
    }
    if (!this.letter || !this.letter.checksPassed) throw new DeskError(409, "draft a dispute that passes its checks first");
    if (this.sent) throw new DeskError(409, "this dispute was already sent");
    this.sent = true;
    const held = (await this.run()).lines.filter((r) => r.verdict === "review").map((r) => r.line);
    await this.log(approver.trim().slice(0, 40), "dispute_sent_simulated", `held for review: ${held.join(", ") || "none"}`);
    return { sent: true, simulated: true, heldForReview: held };
  }
}
