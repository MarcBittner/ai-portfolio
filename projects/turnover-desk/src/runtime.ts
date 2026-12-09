// Stands in for SQS + DynamoDB in the single container: at-least-once delivery, redrive after MAX_RECEIVES, dead-letter queue.
import type { Message, WorkOrder } from "./domain.ts";
import { ingest, type Store, triage } from "./handlers.ts";
import type { Chat } from "./model.ts";
import { firing, MAX_RECEIVES, type Metrics } from "./ops.ts";

export class Desk {
  orders = new Map<string, WorkOrder>();
  dlq: Message[] = [];
  outage = false;
  log: string[] = [];
  private queue: { m: Message; receives: number }[] = [];
  private counts = { received: 0, triaged: 0, failures: 0, rulesFallbacks: 0 };
  private chat: Chat;
  private visitor: string;

  constructor(chat: Chat, visitor: string) {
    this.chat = chat;
    this.visitor = visitor;
  }

  private store: Store = {
    get: async (id) => this.orders.get(id),
    putIfNew: async (o) => {
      if (this.outage) throw new Error("work-order table write timed out (drill)");
      if (this.orders.has(o.id)) return false;
      this.orders.set(o.id, o);
      return true;
    },
  };

  private note(line: string) {
    this.log = [...this.log.slice(-39), line];
  }

  async receive(input: { id?: unknown; homeId?: unknown; text?: unknown }) {
    const m = await ingest(input, { send: async (msg) => void this.queue.push({ m: msg, receives: 0 }) });
    this.counts.received++;
    this.note(`api: 202 queued ${m.id}`);
    await this.drain();
    return m.id;
  }

  private async drain() {
    for (let item = this.queue.shift(); item; item = this.queue.shift()) {
      const { m } = item;
      item.receives++;
      try {
        const { order, duplicate } = await triage(m, { store: this.store, chat: this.chat, visitor: this.visitor }, item.receives);
        if (duplicate) this.note(`triage: ${m.id} already handled, no second work order`);
        else {
          this.counts.triaged++;
          if (order.source === "keyword rules") this.counts.rulesFallbacks++;
          this.note(`triage: ${m.id} -> ${order.category}/${order.urgency}, ${order.status}`);
        }
      } catch (e) {
        this.counts.failures++;
        this.note(`triage: ${m.id} attempt ${item.receives} failed: ${(e as Error).message}`);
        if (item.receives >= MAX_RECEIVES) {
          this.dlq.push(m);
          this.note(`queue: ${m.id} moved to dead-letter queue`);
        } else this.queue.push(item);
      }
    }
  }

  async redrive() {
    const stuck = this.dlq.splice(0);
    this.queue.push(...stuck.map((m) => ({ m, receives: 0 })));
    this.note(`operator: redrove ${stuck.length} message(s)`);
    await this.drain();
  }

  approve(id: string): WorkOrder {
    const o = this.orders.get(id);
    if (!o) throw new Error("no such work order");
    if (o.status !== "awaiting_approval") throw new Error("nothing to approve on this work order");
    o.status = o.category === "billing" ? "answered" : "dispatched";
    this.note(`operator: approved ${id}, ${o.status}`);
    return o;
  }

  metrics(): Metrics {
    const emergencies = [...this.orders.values()].filter((o) => o.urgency === "emergency").length;
    return { ...this.counts, dlqDepth: this.dlq.length, emergencies };
  }

  monitors() {
    return firing(this.metrics());
  }
}
