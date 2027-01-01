// Starts, stops and restarts worker processes, and reads back what they have done.
import { fork, type ChildProcess } from "node:child_process";
import { randomUUID } from "node:crypto";
import { fileURLToPath } from "node:url";
import { library } from "./library.js";
import { LARGE, READERS, cents, differences, mergeTable, type Difference, type PageFacts, type Table } from "./rules.js";
import { sentence, type Totals } from "./sentence.js";
import { SCHEMA, pool } from "./store.js";
import type { Packet, PageResult } from "./workflow.js";

const WORKER = fileURLToPath(new URL("../dist/worker.js", import.meta.url));
const MAX_WAITING = 20;

export interface Step {
  position: number; insurer: string; status: "done" | "reading" | "open"; reader: string; source: string;
  tokensIn: number; tokensOut: number; cents: number; seconds: number; tries: number; takenOver: boolean; readAgain: boolean; note: string | null;
}
export interface RunView {
  id: string; state: "queued" | "running" | "stopped" | "done"; threshold: number; workers: number; trace: Step[];
  table: Table | null; wrong: Difference[]; packet: Packet | null; stops: { after: number; reading: number | null }[];
  cents: number; lostCents: number; largeCents: number; seconds: number; sentence: string | null;
}

export class Refused extends Error {
  constructor(readonly status: number, message: string) {
    super(message);
  }
}

interface Job { id: string; hold?: string }
interface Active { id: string; child: ChildProcess; ended: Promise<void> }

export class Runner {
  private db = pool(4);
  private queue: Job[] = [];
  private active?: Active;
  private holds = new Map<string, { promise: Promise<void>; resolve: () => void }>();
  private closed = false;

  constructor(private options: { pace?: number; env?: Record<string, string> } = {}) {}

  private spawn(args: string[], hold?: string) {
    const env = { ...process.env, ...this.options.env, HOLD: hold ?? "", ...(this.options.pace === undefined ? {} : { PACE: String(this.options.pace) }) };
    return fork(WORKER, args, { env, execArgv: ["--max-old-space-size=64"], stdio: ["ignore", "inherit", "inherit", "ipc"] });
  }

  async setup() {
    await this.db.query(SCHEMA);
    await new Promise<void>((resolve, reject) => {
      this.spawn(["setup", "0"]).once("exit", (code) => (code === 0 ? resolve() : reject(new Error("the worker could not set up the database"))));
    });
    await this.db.query("UPDATE run SET state = 'stopped' WHERE state IN ('queued','running')");
  }

  async close() {
    this.closed = true;
    this.queue = [];
    this.active?.child.kill("SIGKILL");
    await this.active?.ended;
    await this.db.end();
  }

  private hold(id: string) {
    let entry = this.holds.get(id);
    if (!entry) {
      let resolve!: () => void;
      const promise = new Promise<void>((r) => (resolve = r));
      this.holds.set(id, (entry = { promise, resolve }));
    }
    return entry;
  }

  held(id: string) {
    return this.hold(id).promise;
  }

  async start(visitor: string, threshold: number, options: { hold?: string } = {}) {
    const mine = await this.db.query("SELECT 1 FROM run WHERE visitor = $1 AND state IN ('queued','running')", [visitor]);
    if (mine.rowCount) throw new Refused(409, "Your table is already being built.");
    if (this.queue.length >= MAX_WAITING) throw new Refused(409, "Many tables are being built. Try again in a minute.");
    const id = randomUUID();
    await this.db.query("DELETE FROM run WHERE visitor = $1 OR created < now() - interval '2 hours' AND state <> 'running'", [visitor]);
    await this.db.query("INSERT INTO run (id, visitor, threshold, plan, state) VALUES ($1,$2,$3,$4,'queued')",
      [id, visitor, threshold, JSON.stringify(library().route(threshold))]);
    this.queue.push({ id, hold: options.hold });
    await this.pump();
    return id;
  }

  async go(id: string) {
    const { rowCount } = await this.db.query("UPDATE run SET state = 'queued' WHERE id = $1 AND state = 'stopped'", [id]);
    if (!rowCount) throw new Refused(409, "This table is not stopped.");
    this.queue.push({ id });
    await this.pump();
  }

  private async pump(): Promise<void> {
    if (this.active || this.closed) return;
    const job = this.queue.shift();
    if (!job) return;
    // Claimed before the first await, so that only one worker runs at a time.
    const active = { id: job.id } as Active;
    this.active = active;
    const { rows } = await this.db.query("UPDATE run SET state = 'running', workers = workers + 1 WHERE id = $1 RETURNING workers", [job.id]);
    if (!rows.length) {
      this.active = undefined;
      return this.pump();
    }
    active.child = this.spawn([job.id, String(rows[0].workers)], job.hold);
    active.child.on("message", () => this.hold(job.id).resolve());
    active.ended = new Promise((resolve) => {
      active.child.once("exit", async () => {
        try {
          await this.ended(job.id);
        } finally {
          this.active = undefined;
          this.holds.delete(job.id);
          resolve();
          await this.pump();
        }
      });
    });
  }

  // The worker is gone. Unless it wrote the table, its task is stopped, and a call it had open is lost.
  private async ended(id: string) {
    const lost = await this.db.query("UPDATE attempt SET lost = true, finished = true WHERE run = $1 AND NOT finished RETURNING position", [id]);
    await this.db.query(
      `UPDATE run SET state = 'stopped', stops = stops || jsonb_build_array(jsonb_build_object(
         'after', (SELECT count(DISTINCT position) FROM attempt WHERE run = $1 AND accepted), 'reading', $2::int))
       WHERE id = $1 AND state <> 'done'`, [id, lost.rows[0]?.position ?? null]);
  }

  async stop(id: string): Promise<RunView> {
    const waiting = this.queue.findIndex((j) => j.id === id);
    if (waiting >= 0) {
      this.queue.splice(waiting, 1);
      await this.db.query("UPDATE run SET state = 'stopped' WHERE id = $1", [id]);
    } else if (this.active?.id === id) {
      const active = this.active;
      while (!active.child) await new Promise((r) => setTimeout(r, 10));
      active.child.kill("SIGKILL");
      await active.ended;
    }
    return (await this.view(id))!;
  }

  async finished(id: string) {
    for (;;) {
      const view = (await this.view(id))!;
      if (view.state === "done") return view;
      if (view.state === "stopped") throw new Error("the worker stopped before the table was written");
      await new Promise((r) => setTimeout(r, 50));
    }
  }

  async review(id: string, claim: string, value: number) {
    const view = (await this.view(id))!;
    const known = view.table?.rows.some((r) => r.claims.some((c) => c.claim === claim && (c.held === null || c.byPerson)));
    if (!known) throw new Refused(422, "No figure of that claim is waiting for a person.");
    await this.db.query("UPDATE run SET reviews = reviews || jsonb_build_object($2::text, $3::int) WHERE id = $1", [id, claim, value]);
  }

  async reset(visitor: string) {
    const { rows } = await this.db.query("SELECT id FROM run WHERE visitor = $1", [visitor]);
    for (const { id } of rows) await this.stop(id);
    await this.db.query("DELETE FROM run WHERE visitor = $1", [visitor]);
  }

  async latest(visitor: string) {
    const { rows } = await this.db.query("SELECT id FROM run WHERE visitor = $1 ORDER BY created DESC LIMIT 1", [visitor]);
    return rows[0] ? this.view(rows[0].id, visitor) : null;
  }

  async view(id: string, visitor?: string): Promise<RunView | null> {
    const run = (await this.db.query("SELECT * FROM run WHERE id = $1", [id])).rows[0];
    if (!run || (visitor !== undefined && run.visitor !== visitor)) return null;
    const attempts = (await this.db.query("SELECT * FROM attempt WHERE run = $1 ORDER BY seq", [id])).rows;
    const lib = library();
    const price = (a: any) => cents(a.reader, a.tokens_in, a.tokens_out);
    const trace = lib.packet.map((page, i): Step => {
      const mine = attempts.filter((a) => a.position === i + 1);
      const used = mine.findLast((a) => a.accepted) ?? mine.findLast((a) => a.finished && !a.lost);
      const last = mine.at(-1);
      const done = used && (used.accepted || used.reader === LARGE || run.state === "done");
      return {
        position: i + 1,
        insurer: page.insurer,
        status: done ? "done" : last && !last.finished && run.state === "running" ? "reading" : "open",
        reader: READERS[(used ?? last)?.reader ?? run.plan[page.kind]].label,
        source: (used ?? last)?.source ?? "recorded",
        tokensIn: mine.reduce((n, a) => n + a.tokens_in, 0),
        tokensOut: mine.reduce((n, a) => n + a.tokens_out, 0),
        cents: mine.reduce((n, a) => n + price(a), 0),
        seconds: mine.reduce((n, a) => n + a.ms, 0) / 1000,
        tries: mine.length,
        takenOver: !!done && used.worker < run.workers,
        readAgain: mine.some((a) => a.lost),
        note: mine.findLast((a) => a.note)?.note ?? null,
      };
    });
    const pages: PageFacts[] | null = run.result && (run.result as PageResult[]).map((r) => {
      const page = lib.packet[r.position - 1];
      return { page: page.id, kind: page.kind, insurer: page.insurer, text: page.text, reading: r.reading };
    });
    const table = pages && mergeTable(pages, run.reviews);
    const totals: Totals = {
      pages: lib.packet.length,
      stops: run.stops,
      readAgain: trace.filter((s) => s.readAgain).map((s) => s.position),
      escalated: trace.filter((s) => s.status === "done" && s.note).map((s) => s.position),
      cents: trace.reduce((n, s) => n + s.cents, 0),
      lostCents: attempts.filter((a) => a.lost).reduce((n, a) => n + price(a), 0),
      largeCents: lib.packet.reduce((n, p) => n + cents(LARGE, lib.recorded[LARGE].packet[p.id].tokensIn, lib.recorded[LARGE].packet[p.id].tokensOut), 0),
      seconds: trace.reduce((n, s) => n + s.seconds, 0),
      live: trace.filter((s) => s.source === "live").length,
    };
    return {
      id, state: run.state, threshold: run.threshold, workers: run.workers, trace, table,
      wrong: table ? differences(table, lib.rightTable(run.reviews)) : [],
      packet: run.packet, stops: run.stops,
      cents: totals.cents, lostCents: totals.lostCents, largeCents: totals.largeCents, seconds: totals.seconds,
      sentence: run.state === "done" ? sentence(totals) : null,
    };
  }
}
