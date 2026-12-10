import { createHash, randomUUID } from "node:crypto";
import { ReplaySubject } from "rxjs";
import { advisors, type Advisor, type Inquiry } from "./domain";
import { redact, summarize, type Chat, type Summary } from "./extract";
import { route, type Decision, type Strategy } from "./route";

export type CrmMode = "healthy" | "flaky" | "down";
export const MAX_ATTEMPTS = 4;

export type LeadEvent = { seq: number; atMs: number; type: string; detail: string; data?: unknown };
export type Status = "processing" | "delivered" | "dead-letter" | "team-lead";

export type Lead = {
  id: string;
  key: string;
  inquiry: Inquiry;
  status: Status;
  summary?: Summary;
  decision?: Decision;
  events: LeadEvent[];
  stream: ReplaySubject<LeadEvent>;
  started: number;
};

export type Options = { crm: CrmMode; strategy: Strategy; chat: Chat | null; backoffMs?: number };

const sleep = (ms: number) => new Promise((r) => setTimeout(r, ms));

export class Desk {
  team: Advisor[] = advisors();
  leads = new Map<string, Lead>();
  private byKey = new Map<string, Lead>();

  /** Same family, same message: one lead, however many times the form is posted. */
  capture(inquiry: Inquiry, opts: Options): { lead: Lead; duplicate: boolean; done: Promise<void> } {
    const key = createHash("sha256").update(`${inquiry.metro}|${inquiry.text.trim().toLowerCase()}`).digest("hex").slice(0, 12);
    const existing = this.byKey.get(key);
    if (existing) {
      this.emit(existing, "lead.duplicate_ignored", `idempotency key ${key} already seen; nothing is routed or sent twice`);
      return { lead: existing, duplicate: true, done: Promise.resolve() };
    }
    const lead: Lead = { id: randomUUID(), key, inquiry, status: "processing", events: [], stream: new ReplaySubject<LeadEvent>(), started: Date.now() };
    this.leads.set(lead.id, lead);
    this.byKey.set(key, lead);
    if (this.leads.size > 30) {
      const oldest = this.leads.values().next().value!;
      this.leads.delete(oldest.id);
      this.byKey.delete(oldest.key);
    }
    this.emit(lead, "lead.captured", `web form, ${inquiry.metro}, idempotency key ${key}`);
    const done = this.process(lead, opts).catch((e) => {
      lead.status = "dead-letter";
      this.emit(lead, "lead.dead_lettered", `processing error: ${String(e?.message ?? e)}`);
    });
    return { lead, duplicate: false, done };
  }

  private async process(lead: Lead, opts: Options) {
    const clean = redact(lead.inquiry.text);
    this.emit(lead, "lead.redacted", clean === lead.inquiry.text ? "no contact details in the message" : "phone and email removed before any model sees the message");
    if (opts.chat) this.emit(lead, "summary.requested", "asking the model (the free CPU model takes 10 to 30 seconds)");
    const summary = await summarize(lead.inquiry.text, opts.chat);
    lead.summary = summary;
    this.emit(lead, "lead.summarized", `${summary.careType}, ${summary.urgency}, by ${summary.label}`, summary);

    const decision = route(lead.inquiry, summary, this.team, opts.strategy);
    lead.decision = decision;
    if (!decision.advisor) {
      lead.status = "team-lead";
      this.emit(lead, "lead.escalated", "no advisor matches; sent to the team lead queue", decision);
      return;
    }
    decision.advisor.open += 1;
    this.emit(lead, "lead.routed", `${decision.advisor.name} (${opts.strategy})`, decision);
    await this.deliver(lead, opts.crm, opts.backoffMs ?? 500);
  }

  private async deliver(lead: Lead, crm: CrmMode, backoffMs: number) {
    const name = lead.decision!.advisor!.name;
    for (let attempt = 1; attempt <= MAX_ATTEMPTS; attempt++) {
      const fails = crm === "down" || (crm === "flaky" && attempt < 3);
      if (!fails) {
        lead.status = "delivered";
        this.emit(lead, "advisor.notified", `${name} has the lead (attempt ${attempt})`);
        return;
      }
      const wait = backoffMs * 2 ** (attempt - 1);
      this.emit(lead, "advisor.notify_failed", `attempt ${attempt} of ${MAX_ATTEMPTS}: CRM returned 503${attempt < MAX_ATTEMPTS ? `, retry in ${wait} ms` : ""}`);
      if (attempt < MAX_ATTEMPTS) await sleep(wait);
    }
    lead.status = "dead-letter";
    this.emit(lead, "lead.dead_lettered", "kept in the dead-letter queue with its routing; replay it when the CRM is back");
  }

  async replay(id: string, backoffMs?: number): Promise<boolean> {
    const lead = this.leads.get(id);
    if (!lead || lead.status !== "dead-letter" || !lead.decision?.advisor) return false;
    lead.status = "processing";
    this.emit(lead, "lead.replayed", "replayed from the dead-letter queue; the CRM is healthy again");
    await this.deliver(lead, "healthy", backoffMs ?? 500);
    return true;
  }

  private emit(lead: Lead, type: string, detail: string, data?: unknown) {
    const event = { seq: lead.events.length + 1, atMs: Date.now() - lead.started, type, detail, data };
    lead.events.push(event);
    lead.stream.next(event);
  }
}
