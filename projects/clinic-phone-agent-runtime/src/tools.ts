import { CLINIC, filterSlots, isDown, PmsError } from "./pms.ts";
import type { Slot, SlotQuery } from "./pms.ts";
import type { Session, ToolRecord } from "./runtime.ts";
import { confirmText } from "./world.ts";
import { last4 } from "./util.ts";

type Field = { type: "string" | "boolean"; enum?: string[]; optional?: boolean };
type Schema = Record<string, Field>;
type Access = "none" | "caller" | "verified";

interface Tool {
  name: string;
  access: Access;
  schema: Schema;
  phi: string[];
  run: (s: Session, a: any) => Promise<unknown>;
}

export class ToolError extends Error {
  code: string;
  constructor(code: string, message: string) {
    super(message);
    this.code = code;
  }
}

export function validateArgs(schema: Schema, args: unknown): string | null {
  if (typeof args !== "object" || args === null || Array.isArray(args)) return "arguments must be an object";
  const a = args as Record<string, unknown>;
  for (const k of Object.keys(a)) if (!(k in schema)) return `unknown argument "${k}"`;
  for (const [k, f] of Object.entries(schema)) {
    const v = a[k];
    if (v === undefined || v === null) {
      if (!f.optional) return `missing argument "${k}"`;
      continue;
    }
    if (typeof v !== f.type) return `argument "${k}" must be a ${f.type}`;
    if (f.type === "string" && !(v as string).trim()) return `argument "${k}" is empty`;
    if (f.enum && !f.enum.includes(v as string)) return `argument "${k}" must be one of ${f.enum.join("|")}`;
  }
  return null;
}

function stale(s: Session, q: SlotQuery): Slot[] {
  return filterSlots(s.world.slotCache, q);
}

const TOOLS: Tool[] = [
  {
    name: "lookup_caller", access: "none", schema: { phone: { type: "string" } }, phi: ["phone"],
    async run(s, a) {
      try {
        const c = await s.world.breaker.run(() => s.world.pms.lookupByPhone(a.phone));
        if (c) {
          s.clientId = c.id;
          s.world.directory.set(a.phone, c.id);
        }
        return { found: !!c, clientId: c?.id ?? null, pets: c ? c.petIds.length : 0 };
      } catch (e) {
        if (!isDown(e)) throw e;
        const id = s.world.directory.get(a.phone);
        if (id) s.clientId = id;
        return { found: !!id, clientId: id ?? null, source: "nightly directory copy", reason: (e as PmsError).code };
      }
    },
  },
  {
    name: "register_client", access: "none",
    schema: { name: { type: "string" }, petName: { type: "string" }, species: { type: "string", enum: ["dog", "cat"] } }, phi: ["name", "phone", "pet"],
    async run(s, a) {
      const c = await s.world.breaker.run(() => s.world.pms.registerClient(a.name, s.from, a.petName, a.species));
      s.clientId = c.id;
      s.newClient = true;
      return { clientId: c.id, note: "provisional record; front desk completes intake" };
    },
  },
  {
    name: "verify_identity", access: "caller", schema: { zip: { type: "string" } }, phi: ["zip"],
    async run(s, a) {
      const c = s.world.store.clients.get(s.clientId!)!;
      if (!c.zip || c.zip !== a.zip) {
        s.zipFails++;
        throw new ToolError("zip_mismatch", `ZIP does not match; ${Math.max(0, 2 - s.zipFails)} attempt left`);
      }
      s.verified = true;
      return { verified: true };
    },
  },
  {
    name: "find_slots", access: "caller",
    schema: { sameDay: { type: "boolean", optional: true }, day: { type: "string", optional: true }, part: { type: "string", enum: ["am", "pm"], optional: true }, skip: { type: "string", optional: true } }, phi: [],
    async run(s, a) {
      const q: SlotQuery = { sameDay: a.sameDay, fromDay: a.day, part: a.part ?? null, skip: a.skip ? String(a.skip).split(",") : [] };
      try {
        const slots = await s.world.breaker.run(() => s.world.pms.openSlots(q));
        s.world.slotCache = s.world.store.slots.map((x) => ({ ...x }));
        return { slots, stale: false };
      } catch (e) {
        if (!isDown(e)) throw e;
        return { slots: stale(s, q).slice(0, 6), stale: true, reason: (e as PmsError).code };
      }
    },
  },
  {
    name: "book_appointment", access: "caller",
    schema: { petId: { type: "string" }, slotId: { type: "string" }, reason: { type: "string" } }, phi: ["pet", "appointment"],
    async run(s, a) {
      const c = s.world.store.clients.get(s.clientId!)!;
      const pet = s.world.store.pets.get(a.petId);
      if (!pet || pet.clientId !== c.id) throw new ToolError("not_your_pet", "that pet is not on this client's record");
      const slot = s.world.store.slots.find((x) => x.id === a.slotId);
      if (!slot) throw new ToolError("not_found", "no such slot");
      const label = `${slot.day} at ${slot.time} with ${slot.vet}`;
      const key = `bk_${s.id}_${a.petId}_${a.slotId}`;
      const hold = () => {
        const cached = s.world.slotCache.find((x) => x.id === slot.id);
        if (cached) cached.taken = true;
      };
      try {
        const appt = await s.world.breaker.run(() => s.world.pms.book({ key, clientId: c.id, petId: pet.id, slotId: slot.id, reason: a.reason }));
        hold();
        s.world.sendSms(s.from, confirmText(pet.name, label), `sms_${key}`);
        return { status: "confirmed", appointmentId: appt.id, label };
      } catch (e) {
        if (e instanceof PmsError && e.code === "slot_taken") throw new ToolError("slot_taken", e.message);
        if (!isDown(e)) throw e;
        if (!s.world.outbox.some((o) => o.key === key)) {
          s.world.outbox.push({ key, clientId: c.id, petId: pet.id, slotId: slot.id, reason: a.reason, slotLabel: label, petName: pet.name, to: s.from, status: "pending", attempts: 0, note: `queued: ${(e as PmsError).code}` });
        }
        hold();
        return { status: "queued", key, label };
      }
    },
  },
  {
    name: "appointments", access: "verified", schema: {}, phi: ["appointment"],
    async run(s) {
      const list = await s.world.breaker.run(() => s.world.pms.appointmentsFor(s.clientId!));
      return list.map((x) => ({ id: x.id, pet: s.world.store.pets.get(x.petId)!.name, label: (() => { const sl = s.world.store.slotOf(x); return `${sl.day} at ${sl.time}`; })() }));
    },
  },
  {
    name: "cancel_appointment", access: "verified", schema: { appointmentId: { type: "string" } }, phi: ["appointment"],
    async run(s, a) {
      const mine = s.world.store.appts.find((x) => x.id === a.appointmentId && x.clientId === s.clientId);
      if (!mine) throw new ToolError("not_your_appointment", "that appointment is not on this client's record");
      await s.world.breaker.run(() => s.world.pms.cancel(a.appointmentId));
      return { cancelled: a.appointmentId };
    },
  },
  {
    name: "request_refill", access: "verified", schema: { petId: { type: "string" }, med: { type: "string" } }, phi: ["pet", "medication"],
    async run(s, a) {
      const pet = s.world.store.pets.get(a.petId);
      if (!pet || pet.clientId !== s.clientId) throw new ToolError("not_your_pet", "that pet is not on this client's record");
      if (!pet.meds.includes(a.med)) throw new ToolError("not_prescribed", "no active prescription for that medication");
      const r = await s.world.breaker.run(() => s.world.pms.requestRefill(a.petId, a.med));
      s.world.sendSms(s.from, `${CLINIC.name}: refill request for ${pet.name} (${a.med}) received. A vet reviews it; we'll text when it is ready.`, `sms_refill_${r.id}`);
      return { requestId: r.id, status: r.status };
    },
  },
  {
    name: "get_balance", access: "verified", schema: {}, phi: ["billing"],
    async run(s) {
      const c = s.world.store.clients.get(s.clientId!)!;
      return { balance: c.balance, note: c.balanceNote };
    },
  },
  {
    name: "assess_symptoms", access: "none", schema: { text: { type: "string" } }, phi: [],
    async run(_s, a) {
      const t = String(a.text).toLowerCase();
      const toxin = /chocolate|grape|raisin|xylitol|rat poison|antifreeze|lily|ibuprofen/.exec(t)?.[0];
      const critical = /seizure|seizing|hit by|can'?t breathe|struggling to breathe|not breathing|collapsed|unresponsive|bloat|bleeding (a lot|heavily|won'?t stop)/.exec(t)?.[0];
      if (toxin || critical) return { severity: "emergency", reason: toxin ? `possible toxin: ${toxin}` : `red flag: ${critical}` };
      const urgent = /vomit|diarrh|limp|lethargic|tired|not eating|won'?t eat|swollen|cough|blood in|bleeding/.exec(t)?.[0];
      if (urgent) return { severity: "urgent", reason: `symptom: ${urgent}` };
      return { severity: "routine", reason: "no red flags" };
    },
  },
  {
    name: "transfer_to_human", access: "none",
    schema: { reason: { type: "string" }, urgency: { type: "string", enum: ["emergency", "normal"] }, summary: { type: "string" } }, phi: ["summary"],
    async run(s, a) {
      const line = a.urgency === "emergency" ? CLINIC.onCall : "+1 415 555 0101";
      s.world.tasks.push({ id: `t${s.world.tasks.length + 1}`, text: `${a.urgency}: ${a.reason} | ${a.summary}`, at: new Date().toISOString() });
      return { transferredTo: a.urgency === "emergency" ? "on-call veterinarian" : "front desk", dial: line, caller: `***${last4(s.from)}` };
    },
  },
];

const BY_NAME = new Map(TOOLS.map((t) => [t.name, t]));
export const TOOL_NAMES = TOOLS.map((t) => ({ name: t.name, access: t.access, args: Object.keys(t.schema) }));

export async function callTool(s: Session, rec: ToolRecord[], name: string, args: unknown): Promise<{ ok: true; result: any } | { ok: false; code: string; message: string }> {
  const t0 = performance.now();
  const tool = BY_NAME.get(name);
  const done = (r: ToolRecord, out: { ok: true; result: any } | { ok: false; code: string; message: string }) => {
    r.ms = performance.now() - t0;
    rec.push(r);
    return out;
  };
  const base: ToolRecord = { name, args, ok: false, ms: 0 };
  if (!tool) {
    s.world.audit.append("runtime", "tool.rejected", s.clientId ?? "-", [], `unknown tool ${name}`);
    return done({ ...base, error: { code: "unknown_tool", message: `no tool named ${name}` } }, { ok: false, code: "unknown_tool", message: name });
  }
  const bad = validateArgs(tool.schema, args);
  if (bad) {
    s.world.audit.append("runtime", "tool.rejected", s.clientId ?? "-", [], `${name}: ${bad}`);
    return done({ ...base, error: { code: "invalid_args", message: bad } }, { ok: false, code: "invalid_args", message: bad });
  }
  if (tool.access !== "none" && !s.clientId) {
    return done({ ...base, error: { code: "unknown_caller", message: "caller is not matched to a client" } }, { ok: false, code: "unknown_caller", message: "caller is not matched to a client" });
  }
  if (tool.access === "verified" && !s.verified) {
    s.world.audit.append("runtime", "tool.denied", s.clientId!, [], `${name}: identity not verified`);
    return done({ ...base, error: { code: "not_verified", message: "identity check required first" } }, { ok: false, code: "not_verified", message: "identity check required first" });
  }
  try {
    const result = await tool.run(s, args);
    const e = s.world.audit.append(`agent:${s.agent}`, `tool.${name}`, s.clientId ?? "-", tool.phi, `call ${s.callId}`);
    return done({ ...base, ok: true, result, audit: e.seq }, { ok: true, result });
  } catch (e) {
    const code = e instanceof ToolError || e instanceof PmsError ? e.code : "internal_error";
    const message = (e as Error).message;
    s.world.audit.append(`agent:${s.agent}`, `tool.${name}.failed`, s.clientId ?? "-", [], `${code}`);
    return done({ ...base, error: { code, message } }, { ok: false, code, message });
  }
}
