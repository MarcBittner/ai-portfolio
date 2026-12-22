import { DatabaseSync } from "node:sqlite";
import type { Desk, RunResult, Ticket, TicketStatus, TicketSummary } from "../shared/types.js";
import { runChecks } from "./checks.js";
import { BASE_PROMPT, TICKETS, type TicketDef } from "./tickets.js";

export class DeskError extends Error {
  constructor(readonly status: number, message: string) {
    super(message);
  }
}

interface Row {
  source: string;
  run: string | null;
  reply: string | null;
  rule_added: number;
  status: TicketStatus;
}

export class DeskStore {
  private db = new DatabaseSync(":memory:");

  constructor() {
    this.db.exec(`CREATE TABLE work(
      session TEXT NOT NULL, ticket TEXT NOT NULL, source TEXT NOT NULL, run TEXT, reply TEXT,
      rule_added INTEGER NOT NULL DEFAULT 0, status TEXT NOT NULL DEFAULT 'open',
      touched INTEGER NOT NULL, PRIMARY KEY (session, ticket))`);
  }

  private def(id: string): TicketDef {
    const def = TICKETS.find((t) => t.id === id);
    if (!def) throw new DeskError(404, "No such ticket.");
    return def;
  }

  private row(session: string, def: TicketDef): Row {
    const row = this.db
      .prepare("SELECT source, run, reply, rule_added, status FROM work WHERE session = ? AND ticket = ?")
      .get(session, def.id) as unknown as Row | undefined;
    return row ?? { source: def.broken, run: null, reply: null, rule_added: 0, status: "open" };
  }

  private save(session: string, ticket: string, row: Row): void {
    this.db
      .prepare("INSERT OR REPLACE INTO work VALUES (?, ?, ?, ?, ?, ?, ?, ?)")
      .run(session, ticket, row.source, row.run, row.reply, row.rule_added, row.status, Date.now());
    this.db.exec(
      "DELETE FROM work WHERE rowid IN (SELECT rowid FROM work ORDER BY touched DESC LIMIT -1 OFFSET 4000)",
    );
  }

  private summary(session: string, def: TicketDef): TicketSummary {
    const { id, subject, customer, app, kind } = def;
    return { id, subject, customer, app, kind, status: this.row(session, def).status };
  }

  desk(session: string): Desk {
    return {
      tickets: TICKETS.map((t) => this.summary(session, t)),
      basePrompt: BASE_PROMPT,
      rules: TICKETS.filter((t) => this.row(session, t).rule_added).map((t) => ({
        ticketId: t.id,
        text: t.rule,
        guardedBy: `${t.app}: ${t.subject}`,
      })),
    };
  }

  ticket(session: string, id: string): Ticket {
    const def = this.def(id);
    const row = this.row(session, def);
    const { message, trace, file, suggestedFix, rootCause, draftReply, rule } = def;
    return {
      ...this.summary(session, def),
      message, trace, file, suggestedFix, rootCause, draftReply, rule,
      source: row.source,
      lastRun: row.run ? (JSON.parse(row.run) as RunResult) : null,
      sentReply: row.reply,
    };
  }

  async run(session: string, id: string, source: string): Promise<Ticket> {
    const def = this.def(id);
    if (this.row(session, def).status === "resolved") throw new DeskError(409, "This ticket is already resolved.");
    const result = await runChecks(def.id, source);
    this.save(session, id, {
      ...this.row(session, def),
      source,
      run: JSON.stringify(result),
      status: result.passed ? "verified" : "open",
    });
    return this.ticket(session, id);
  }

  resolve(session: string, id: string, reply: string, addRule: boolean): Ticket {
    const def = this.def(id);
    const row = this.row(session, def);
    if (row.status !== "verified") throw new DeskError(409, "Run the checks and get them all green first.");
    if (reply.trim().length < 20) throw new DeskError(400, "Write the customer at least a sentence.");
    this.save(session, id, { ...row, reply: reply.trim(), rule_added: addRule ? 1 : 0, status: "resolved" });
    return this.ticket(session, id);
  }

  reset(session: string): void {
    this.db.prepare("DELETE FROM work WHERE session = ?").run(session);
  }
}
