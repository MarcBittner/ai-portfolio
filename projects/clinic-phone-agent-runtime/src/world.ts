import { AuditLog } from "./audit.ts";
import { Breaker, CLINIC, isDown, Pms, PmsError, Store } from "./pms.ts";
import type { Appt } from "./pms.ts";
import { mulberry32 } from "./util.ts";

export type Channel = "voice" | "sms";
export type Outcome = "in_progress" | "booked" | "booking_queued" | "escalated" | "handoff" | "blocked" | "refill_requested" | "cancelled" | "info" | "abandoned";

export interface CallRecord {
  id: string;
  startedAt: string;
  channel: Channel;
  intent: string;
  outcome: Outcome;
  durationSec: number;
  petName: string | null;
  handledBy: "ai" | "human";
  summary: string;
  live?: boolean;
}

export interface Sms { to: string; body: string; key: string; at: string }
export interface OutboxItem {
  key: string;
  clientId: string;
  petId: string;
  slotId: string;
  reason: string;
  slotLabel: string;
  petName: string;
  to: string;
  status: "pending" | "done" | "conflict";
  attempts: number;
  note: string;
}
export interface Task { id: string; text: string; at: string }

export class World {
  id: string;
  store = new Store();
  pms: Pms;
  breaker = new Breaker();
  audit = new AuditLog();
  outbox: OutboxItem[] = [];
  sms: Sms[] = [];
  smsKeys = new Set<string>();
  calls: CallRecord[] = [];
  tasks: Task[] = [];
  sessions = new Map<string, import("./runtime.ts").Session>();
  twilioSeen = new Map<string, string>();
  slotCache: import("./pms.ts").Slot[] = [];
  directory = new Map<string, string>();
  used = Date.now();
  callSeq = 0;

  constructor(id: string, opts: { seedHistory?: boolean } = {}) {
    this.id = id;
    this.pms = new Pms(this.store);
    this.slotCache = this.store.slots.map((x) => ({ ...x }));
    for (const c of this.store.clients.values()) this.directory.set(c.phone, c.id);
    if (opts.seedHistory !== false) this.seedHistory();
  }

  touch(): void {
    this.used = Date.now();
  }

  sendSms(to: string, body: string, key: string): boolean {
    if (this.smsKeys.has(key)) return false;
    this.smsKeys.add(key);
    this.sms.push({ to, body, key, at: new Date().toISOString() });
    return true;
  }

  pendingOutbox(): number {
    return this.outbox.filter((o) => o.status === "pending").length;
  }

  async drainOutbox(): Promise<{ tried: number; done: number; conflicts: number; stillPending: number }> {
    let tried = 0;
    let done = 0;
    let conflicts = 0;
    for (const item of this.outbox.filter((o) => o.status === "pending")) {
      tried++;
      item.attempts++;
      try {
        const appt = await this.breaker.run(() => this.pms.book({ key: item.key, clientId: item.clientId, petId: item.petId, slotId: item.slotId, reason: item.reason }));
        item.status = "done";
        item.note = `booked as ${appt.id.toUpperCase()}`;
        done++;
        this.sendSms(item.to, confirmText(item.petName, item.slotLabel), `sms_${item.key}`);
        this.audit.append("outbox-worker", "appointment.book.replayed", item.clientId, ["appointment"], `${item.key} -> ${appt.id}`);
      } catch (e) {
        if (e instanceof PmsError && e.code === "slot_taken") {
          item.status = "conflict";
          item.note = "slot was taken while the practice system was down";
          conflicts++;
          this.sendSms(item.to, `${CLINIC.name}: sorry, ${item.slotLabel} was taken while our system was down. We'll call you today with the next opening.`, `sms_${item.key}`);
          this.tasks.push({ id: `t${this.tasks.length + 1}`, text: `Call back ${item.petName}'s owner: queued booking lost its slot (${item.slotLabel})`, at: new Date().toISOString() });
          this.audit.append("outbox-worker", "appointment.book.conflict", item.clientId, [], `${item.key} slot taken`);
        } else if (isDown(e)) {
          item.note = `still waiting: ${(e as PmsError).code}`;
        } else throw e;
      }
    }
    return { tried, done, conflicts, stillPending: this.pendingOutbox() };
  }

  private seedHistory(): void {
    const rng = mulberry32(424242);
    const intents: Array<[string, number]> = [["book", 0.4], ["refill", 0.12], ["billing", 0.08], ["info", 0.14], ["cancel", 0.08], ["triage", 0.1], ["human", 0.08]];
    const pets = ["Biscuit", "Nori", "Juno", "Mochi", "Duke", "Pepper", "Waffles", "Clover", "Moose", "Tilly"];
    const base = Date.parse("2027-01-11T08:30:00-08:00");
    for (let i = 0; i < 160; i++) {
      let r = rng();
      let intent = "info";
      for (const [n, w] of intents) {
        if (r < w) { intent = n; break; }
        r -= w;
      }
      const channel: Channel = rng() < 0.62 ? "voice" : "sms";
      const u = rng();
      let outcome: Outcome;
      let handledBy: "ai" | "human" = "ai";
      if (intent === "book") outcome = u < 0.74 ? "booked" : u < 0.8 ? "booking_queued" : u < 0.9 ? "abandoned" : "handoff";
      else if (intent === "refill") outcome = u < 0.82 ? "refill_requested" : u < 0.9 ? "blocked" : "abandoned";
      else if (intent === "cancel") outcome = u < 0.85 ? "cancelled" : "handoff";
      else if (intent === "triage") outcome = u < 0.6 ? "escalated" : "booked";
      else if (intent === "human") outcome = "handoff";
      else outcome = u < 0.93 ? "info" : "abandoned";
      if (outcome === "escalated" || outcome === "handoff") handledBy = "human";
      const mins = Math.floor((rng() * 14 * 24 * 60));
      const dur = Math.round((channel === "voice" ? 55 : 140) + rng() * (channel === "voice" ? 150 : 400));
      const pet = rng() < 0.8 ? pets[Math.floor(rng() * pets.length)] : null;
      this.calls.push({
        id: `call-${String(i + 1).padStart(4, "0")}`,
        startedAt: new Date(base - mins * 60000).toISOString(),
        channel,
        intent,
        outcome,
        durationSec: dur,
        petName: pet,
        handledBy,
        summary: summarize(intent, outcome, pet),
      });
    }
    this.calls.sort((a, b) => a.startedAt.localeCompare(b.startedAt));
    this.callSeq = this.calls.length;
  }
}

export function summarize(intent: string, outcome: Outcome, pet: string | null): string {
  const p = pet ?? "the pet";
  const m: Record<string, string> = {
    booked: `Booked a visit for ${p}.`,
    booking_queued: `Practice system was unreachable; booking for ${p} queued and confirmed by text later.`,
    escalated: `Emergency symptoms for ${p}; warm transfer to the on-call vet.`,
    handoff: `Passed to the front desk with a summary (${intent}).`,
    blocked: `Request refused by the guard or the identity check (${intent}).`,
    refill_requested: `Refill request for ${p} sent for vet review.`,
    cancelled: `Cancelled ${p}'s appointment after identity check.`,
    info: `Answered a general question (${intent}).`,
    abandoned: `Caller hung up before finishing (${intent}).`,
    in_progress: "In progress.",
  };
  return m[outcome];
}

export function confirmText(pet: string, slotLabel: string): string {
  return `${CLINIC.name}: ${pet} is booked for ${slotLabel}. Reply C to cancel.`;
}

export function apptLabel(world: World, a: Appt): string {
  const s = world.store.slotOf(a);
  return `${s.day} at ${s.time} with ${s.vet}`;
}

const worlds = new Map<string, World>();

export function getWorld(id: string): World {
  let w = worlds.get(id);
  if (!w) {
    if (worlds.size >= 40) {
      const oldest = [...worlds.values()].sort((a, b) => a.used - b.used)[0];
      worlds.delete(oldest.id);
    }
    w = new World(id);
    worlds.set(id, w);
  }
  w.touch();
  return w;
}

export function resetWorld(id: string): World {
  worlds.delete(id);
  return getWorld(id);
}

export function allWorlds(): World[] {
  return [...worlds.values()];
}
