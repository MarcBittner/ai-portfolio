import type { ClaimCase } from "./data.ts";
import { screenCase, type Screen } from "./subro.ts";

export type SqsRecord = { messageId: string; body: string; attributes: { ApproximateReceiveCount: string } };
export type SqsEvent = { Records: SqsRecord[] };
export type Ports = {
  putObject(key: string, body: string): void;
  send(queue: "screen" | "letter", body: unknown): void;
  saveScreen(s: Screen): void;
};

const REQUIRED = ["id", "lossDate", "state", "paid", "deductible", "tortCarrier", "tortCarrierSignatory", "tortPolicyLimit", "insuredFaultPct", "evidence"] as const;

export function parseClaimPaid(body: string): ClaimCase {
  const j = JSON.parse(body) as Record<string, unknown>;
  for (const k of REQUIRED) if (j[k] === undefined) throw new Error(`claim.paid event is missing "${k}"`);
  if (typeof j.paid !== "number" || j.paid <= 0) throw new Error('"paid" must be a positive number');
  return { description: "", status: "open", ...j } as ClaimCase;
}

export function screenHandler(ports: Ports) {
  return async (event: SqsEvent): Promise<void> => {
    for (const r of event.Records) {
      const c = parseClaimPaid(r.body);
      const s = screenCase(c);
      ports.saveScreen(s);
      if (s.recoverable) ports.send("letter", { case: c, screen: s });
    }
  };
}

export function letterHandler(ports: Ports) {
  return async (event: SqsEvent): Promise<void> => {
    for (const r of event.Records) {
      const { case: c, screen: s } = JSON.parse(r.body) as { case: ClaimCase; screen: Screen };
      const doc = [
        `DEMAND FOR REIMBURSEMENT - ${c.id}`,
        `To: ${c.tortCarrier}`,
        `Date of loss: ${c.lossDate} (${c.state})`,
        `Paid under our insured's policy: $${c.paid.toLocaleString("en-US")}; insured deductible: $${c.deductible.toLocaleString("en-US")}`,
        `Amount demanded: $${s.expected.toLocaleString("en-US")}`,
        `Route: ${s.forum}`,
      ].join("\n");
      ports.putObject(`demands/${c.id}.txt`, doc);
    }
  };
}

export type Message = { id: string; queue: "screen" | "letter"; body: string; receives: number };
export type TraceLine = { at: number; text: string };

export class SimAws {
  queues: Record<"screen" | "letter", Message[]> = { screen: [], letter: [] };
  dlq: (Message & { error: string })[] = [];
  s3 = new Map<string, string>();
  screens = new Map<string, Screen>();
  trace: TraceLine[] = [];
  private seq = 0;
  private tick = 0;
  private ports: Ports = {
    putObject: (k, b) => {
      this.s3.set(k, b);
      this.log(`S3 PutObject ${k}`);
    },
    send: (q, b) => this.enqueue(q, JSON.stringify(b)),
    saveScreen: (s) => this.screens.set(s.id, s),
  };
  private handlers = { screen: screenHandler(this.ports), letter: letterHandler(this.ports) };

  constructor(public maxReceives = 3) {}

  private log(text: string) {
    this.trace.push({ at: this.tick++, text });
  }

  enqueue(queue: "screen" | "letter", body: string): string {
    const id = `m-${++this.seq}`;
    this.queues[queue].push({ id, queue, body, receives: 0 });
    this.log(`SQS SendMessage ${queue}-queue ${id}`);
    return id;
  }

  async drain(): Promise<void> {
    for (let guard = 0; guard < 200; guard++) {
      const q = this.queues.screen.length ? "screen" : this.queues.letter.length ? "letter" : null;
      if (!q) return;
      const m = this.queues[q].shift()!;
      m.receives++;
      try {
        await this.handlers[q]({ Records: [{ messageId: m.id, body: m.body, attributes: { ApproximateReceiveCount: String(m.receives) } }] });
        this.log(`Lambda ${q} ok ${m.id}`);
      } catch (e) {
        const error = (e as Error).message;
        if (m.receives >= this.maxReceives) {
          this.dlq.push({ ...m, error });
          this.log(`Lambda ${q} failed ${m.id} (receive ${m.receives}/${this.maxReceives}): moved to dead-letter queue: ${error}`);
        } else {
          this.queues[q].push(m);
          this.log(`Lambda ${q} failed ${m.id} (receive ${m.receives}/${this.maxReceives}): returned to queue: ${error}`);
        }
      }
    }
  }

  snapshot() {
    return {
      depth: { screen: this.queues.screen.length, letter: this.queues.letter.length, dlq: this.dlq.length },
      dlq: this.dlq.map((m) => ({ id: m.id, error: m.error, receives: m.receives })),
      objects: [...this.s3.keys()],
      trace: this.trace.slice(-40),
    };
  }
}
