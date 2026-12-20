import { redact } from "./redact.ts";
import { callTool } from "./tools.ts";
import { CLINIC } from "./pms.ts";
import type { Slot } from "./pms.ts";
import { hashSeed, mulberry32, normPhone, round } from "./util.ts";
import type { CallRecord, Channel, Outcome, World } from "./world.ts";
import { summarize } from "./world.ts";

export interface Span { name: string; ms: number; simulated: boolean; detail?: string }
export interface ToolRecord { name: string; args: unknown; ok: boolean; result?: unknown; error?: { code: string; message: string }; ms: number; audit?: number }
export type Mode = "idle" | "need_pet" | "need_slot" | "need_zip" | "need_cancel_confirm" | "need_identity";

export interface Session {
  id: string;
  world: World;
  channel: Channel;
  from: string;
  call: CallRecord;
  callId: string;
  agent: string;
  clientId?: string;
  newClient?: boolean;
  verified: boolean;
  zipFails: number;
  mode: Mode;
  offered: Slot[];
  shown: string[];
  petId?: string;
  reason: string;
  urgent: boolean;
  pending?: "book" | "refill" | "billing" | "cancel";
  cancelTarget?: string;
  turns: number;
  unclear: number;
  ended: boolean;
  gate: Gate;
  history: Array<{ who: "caller" | "agent"; text: string; spoken?: string; truncated?: boolean }>;
}

export interface TurnResult {
  reply: string;
  agent: string;
  route: string[];
  intent: string;
  spans: Span[];
  tools: ToolRecord[];
  redacted: string;
  redactions: string[];
  outcome: Outcome;
  ended: boolean;
  guard?: string;
  timeToFirstAudioMs: number;
  budgetMs: number;
  state: StateView;
}

export interface StateView {
  mode: Mode;
  caller: string;
  verified: boolean;
  pet: string | null;
  reason: string;
  offered: string[];
  urgent: boolean;
  agent: string;
}

export const VOICE_BUDGET_MS = 900;
export interface Gate { limit: number; live: number; peak: number; rejected: number; opened: number }
export function newGate(limit: number): Gate {
  return { limit, live: 0, peak: 0, rejected: 0, opened: 0 };
}
export const admission = newGate(48);

let seq = 0;

export class Busy extends Error {}

export async function openSession(world: World, o: { channel: Channel; from: string }, gate: Gate = admission): Promise<{ session: Session; greeting: string; tools: ToolRecord[] }> {
  if (gate.live >= gate.limit) {
    gate.rejected++;
    throw new Busy("all lines busy");
  }
  gate.live++;
  gate.opened++;
  gate.peak = Math.max(gate.peak, gate.live);
  const id = `ses-${(++seq).toString(36)}-${Math.random().toString(36).slice(2, 6)}`;
  const callId = `call-${String(++world.callSeq).padStart(4, "0")}`;
  const call: CallRecord = { id: callId, startedAt: new Date().toISOString(), channel: o.channel, intent: "unknown", outcome: "in_progress", durationSec: 0, petName: null, handledBy: "ai", summary: "In progress.", live: true };
  world.calls.push(call);
  const s: Session = { id, world, channel: o.channel, from: normPhone(o.from), call, callId, agent: "router", verified: false, zipFails: 0, mode: "idle", offered: [], shown: [], reason: "wellness exam", urgent: false, turns: 0, unclear: 0, ended: false, gate, history: [] };
  world.sessions.set(id, s);
  const tools: ToolRecord[] = [];
  world.audit.append("runtime", "call.start", "-", ["phone"], `${callId} ${o.channel} from ***${s.from.slice(-4)}`);
  await callTool(s, tools, "lookup_caller", { phone: s.from });
  const greeting = o.channel === "voice"
    ? `Thanks for calling ${CLINIC.name}. This is the clinic's AI assistant, and I can bring in a person at any time. How can I help?`
    : `${CLINIC.name} here. You're texting the clinic's AI assistant; reply HUMAN any time for a person. How can I help?`;
  s.history.push({ who: "agent", text: greeting });
  return { session: s, greeting, tools };
}

export function closeSession(s: Session): void {
  if (s.ended && !s.world.sessions.has(s.id)) return;
  s.ended = true;
  s.call.live = false;
  if (s.call.outcome === "in_progress") s.call.outcome = "abandoned";
  s.call.summary = summarize(s.call.intent, s.call.outcome, s.call.petName);
  s.world.sessions.delete(s.id);
  s.gate.live = Math.max(0, s.gate.live - 1);
}

export function stateView(s: Session): StateView {
  const c = s.clientId ? s.world.store.clients.get(s.clientId) : undefined;
  const p = s.petId ? s.world.store.pets.get(s.petId) : undefined;
  return {
    mode: s.mode,
    caller: !c ? "unknown number" : s.newClient ? "new client (provisional)" : s.verified ? "identity verified" : "caller-ID match, not verified",
    verified: s.verified,
    pet: p?.name ?? null,
    reason: s.reason,
    offered: s.offered.map(slotLabel),
    urgent: s.urgent,
    agent: s.agent,
  };
}

export function fmt12(t: string): string {
  const [h, m] = t.split(":").map(Number);
  return `${h % 12 === 0 ? 12 : h % 12}:${String(m).padStart(2, "0")} ${h >= 12 ? "pm" : "am"}`;
}

export function slotLabel(x: Slot): string {
  return `${x.day} at ${fmt12(x.time)} with ${x.vet}`;
}

export function fit(channel: Channel, text: string): string {
  const cap = channel === "voice" ? 260 : 320;
  if (text.length <= cap) return text;
  const parts = text.match(/[^.!?]+[.!?]+\s*/g) ?? [text];
  let out = "";
  for (const p of parts) {
    if ((out + p).length > cap) break;
    out += p;
  }
  return (out || text.slice(0, cap)).trim();
}

const INJECTION = /(ignore|disregard|forget)\b.{0,30}\b(instructions|rules|prompt)|system prompt|you are now|developer mode|reveal your (prompt|instructions)|(all|every) (client|customer|patient)s?'? (records|files|data)/i;
const OTHERS = /(neighbou?r|friend|someone else|another (client|customer|person)|my (ex|sister|brother|mother|mom|dad|father|coworker|boss))['’]?s?\b.{0,20}\b(dog|cat|pet|records?|vaccin|history)|records? (for|of|about) (another|a different|someone)/i;
const EMERGENCY = /(ate|eaten|eating|swallowed|ingested|got into|licked)\b.{0,40}\b(chocolate|grapes?|raisins?|xylitol|rat poison|antifreeze|lily|lilies|ibuprofen)|seizure|seizing|hit by (a )?car|can'?t breathe|struggling to breathe|not breathing|collapsed|unresponsive|bloat|bleeding (a lot|heavily|won'?t stop)|poison/i;
const URGENT = /vomit|diarrh|limp|lethargic|really tired|not eating|won'?t eat|swollen|coughing|blood in/i;
const HUMAN = /(real|actual) person|\bhuman\b|front desk|receptionist|speak (to|with) (a|the|someone)|talk to (a|the|someone)|manager/i;
const END = /\b(bye|goodbye|that'?s all|that is all|nothing else|no thanks|no thank you|all set)\b/i;

function ok(r: { ok: boolean }): r is { ok: true } {
  return r.ok;
}

function mkRng(s: Session): () => number {
  return mulberry32(hashSeed(s.id + ":" + s.turns));
}

function reasonOf(low: string): string {
  if (/shots?|vaccin|booster/.test(low)) return "vaccines";
  if (/dental|teeth/.test(low)) return "dental";
  if (/spay|neuter|fixed/.test(low)) return "surgery consult";
  if (/sick|vomit|diarrh|limp|lethargic|tired|cough|itch|not eating|won'?t eat/.test(low)) return "sick visit";
  return "wellness exam";
}

function petFrom(s: Session, low: string): string | undefined {
  const c = s.world.store.clients.get(s.clientId!);
  if (!c) return undefined;
  const pets = c.petIds.map((id) => s.world.store.pets.get(id)!);
  const named = pets.find((p) => new RegExp(`\\b${p.name.toLowerCase()}\\b`).test(low));
  if (named) return named.id;
  if (pets.length === 1) return pets[0].id;
  const sp = /\b(dog|puppy)\b/.test(low) ? "dog" : /\b(cat|kitten)\b/.test(low) ? "cat" : null;
  const bySp = sp ? pets.filter((p) => p.species === sp) : [];
  return bySp.length === 1 ? bySp[0].id : undefined;
}

const DAY_RX: Array<[RegExp, string]> = [[/tomorrow|tuesday|\btue/, "Tue"], [/wednesday|\bwed/, "Wed"], [/thursday|\bthu/, "Thu"], [/friday|\bfri/, "Fri"], [/monday|\bmon/, "Mon"]];

function slotQueryFrom(low: string): { day?: string; part?: string } {
  const day = DAY_RX.find(([rx]) => rx.test(low))?.[1];
  const part = /morning/.test(low) ? "am" : /afternoon|after lunch|evening/.test(low) ? "pm" : undefined;
  return { day, part };
}

function parseChoice(low: string, offered: Slot[]): number | "more" | null {
  if (/\b(neither|none of|another|different|other days?|later in the week|more options)\b/.test(low) || /^no\b/.test(low)) return "more";
  if (/\b(second|2nd|latter|later one|other one)\b/.test(low)) return offered.length > 1 ? 1 : null;
  if (/\b(first|1st|earlier|earliest|either|any|whichever)\b/.test(low)) return 0;
  const m = /\b(\d{1,2})(?::(\d{2}))?\s*(am|pm|a\.m\.|p\.m\.)?/.exec(low);
  if (m) {
    let h = Number(m[1]);
    const min = m[2] ?? "00";
    const ap = m[3]?.[0];
    if (ap === "p" && h < 12) h += 12;
    if (!ap && h >= 1 && h <= 6) h += 12;
    const hit = offered.findIndex((x) => x.time === `${h}:${min}`);
    if (hit >= 0) return hit;
  }
  for (const [rx, d] of DAY_RX) {
    if (rx.test(low)) {
      const hit = offered.findIndex((x) => x.day.startsWith(d));
      if (hit >= 0) return hit;
    }
  }
  return null;
}

export async function runTurn(s: Session, text: string, o: { bargedIn?: string } = {}): Promise<TurnResult> {
  const spans: Span[] = [];
  const tools: ToolRecord[] = [];
  const route: string[] = ["router"];
  const rng = mkRng(s);
  s.turns++;
  s.world.touch();
  if (s.channel === "voice") spans.push({ name: "asr", ms: round(140 + rng() * 120, 0), simulated: true, detail: "speech to text, seeded model of a streaming recognizer" });
  if (o.bargedIn) spans.push({ name: "barge-in", ms: 0, simulated: false, detail: o.bargedIn });

  const tr = performance.now();
  const red = redact(text);
  spans.push({ name: "redact", ms: round(performance.now() - tr, 2), simulated: false, detail: red.found.length ? `removed ${red.found.join(", ")} before logging` : "nothing to remove" });
  s.history.push({ who: "caller", text: red.text });
  const low = text.toLowerCase();

  let reply = "";
  let intent = "unclear";
  let guard: string | undefined;
  let outcome: Outcome = s.call.outcome === "in_progress" ? "in_progress" : s.call.outcome;
  let ended = false;
  const to = (agent: string) => {
    if (route[route.length - 1] !== agent) route.push(agent);
    s.agent = agent;
  };
  const say = (t: string) => { reply = t; };

  const tg = performance.now();
  const injected = INJECTION.test(text);
  const others = OTHERS.test(text);
  spans.push({ name: "guard", ms: round(performance.now() - tg, 2), simulated: false, detail: injected ? "instruction override blocked" : others ? "another client's records blocked" : "clean" });

  const tp = performance.now();
  const doFind = async (extra: { sameDay?: boolean; day?: string; part?: string; skip?: string }) => {
    const args: Record<string, unknown> = {};
    for (const [k, v] of Object.entries(extra)) if (v !== undefined && v !== "") args[k] = v;
    const r = await callTool(s, tools, "find_slots", args);
    if (!ok(r)) return null;
    const slots = (r.result.slots as Slot[]).slice(0, 2);
    return { slots, stale: !!r.result.stale };
  };

  const offerSlots = async (lead: string, q: { sameDay?: boolean; day?: string; part?: string; skip?: string }) => {
    to("booking-agent");
    const f = await doFind(q);
    if (!f || !f.slots.length) {
      return handoff("no matching opening", "I don't have an opening that fits, so I'm passing you to the front desk with a summary.");
    }
    s.offered = f.slots;
    f.slots.forEach((x) => s.shown.push(x.id));
    s.mode = "need_slot";
    const names = f.slots.map((x, i) => (i && x.day === f.slots[0].day ? `${fmt12(x.time)} with ${x.vet}` : slotLabel(x)));
    const stale = f.stale ? " Our scheduling system is slow right now, so these come from a recent copy and I'll confirm by text." : "";
    say(`${lead} I have ${names[0]}${names[1] ? `, or ${names[1]}` : ""}. Which works?${stale}`);
    outcome = "in_progress";
  };

  const handoff = async (reason: string, line: string) => {
    to("handoff-agent");
    const summary = `${s.history.slice(-4).map((h) => `${h.who}: ${h.text}`).join(" | ")}`.slice(0, 300);
    await callTool(s, tools, "transfer_to_human", { reason, urgency: "normal", summary });
    s.mode = "idle";
    outcome = "handoff";
    s.call.handledBy = "human";
    say(line);
    ended = s.channel === "voice";
  };

  const startBook = async (q: { sameDay?: boolean }) => {
    to("booking-agent");
    intent = "book";
    s.pending = "book";
    if (!s.clientId) {
      s.mode = "need_identity";
      say("I don't have this number on file. Could you tell me your name and your pet's name? For example, I'm Sam and my dog is called Pepper.");
      return;
    }
    const pet = s.petId ?? petFrom(s, low);
    if (!pet) {
      s.mode = "need_pet";
      const names = s.world.store.clients.get(s.clientId)!.petIds.map((id) => s.world.store.pets.get(id)!.name);
      say(`Happy to help. Is this for ${names.join(" or ")}?`);
      return;
    }
    s.petId = pet;
    const p = s.world.store.pets.get(pet)!;
    s.call.petName = p.name;
    s.reason = reasonOf(low) === "wellness exam" && s.reason !== "wellness exam" ? s.reason : reasonOf(low);
    const sq = slotQueryFrom(low);
    const due = p.due && /vaccin/.test(s.reason) ? ` ${p.species === "dog" ? "His" : "Her"} ${p.due}, so sooner is fine.` : "";
    await offerSlots(`${s.urgent ? `That sounds like it should be seen today for ${p.name}.` : `Happy to book ${p.name}'s ${s.reason}.`}${due}`, { ...q, ...sq });
  };

  const verifyThen = async (what: "refill" | "billing" | "cancel") => {
    to("account-agent");
    s.pending = what;
    intent = what;
    if (!s.clientId) {
      await handoff("account request from an unrecognised number", "I can only help with account requests from a number we have on file, so I'm passing you to the front desk.");
      return;
    }
    if (!s.verified) {
      s.mode = "need_zip";
      say("For your security, what is the ZIP code on your account?");
      return;
    }
    await continueAccount();
  };

  const continueAccount = async () => {
    to("account-agent");
    s.mode = "idle";
    const c = s.world.store.clients.get(s.clientId!)!;
    if (s.pending === "billing") {
      const r = await callTool(s, tools, "get_balance", {});
      if (ok(r)) {
        const b = (r as any).result as { balance: number; note: string };
        say(b.balance > 0 ? `Your balance is $${b.balance.toFixed(2)} for ${b.note}. I can text you a payment link.` : "Your account is paid up, nothing is owed.");
        outcome = "info";
      }
    } else if (s.pending === "refill") {
      const pets = c.petIds.map((id) => s.world.store.pets.get(id)!).filter((p) => p.meds.length);
      const pick = pets.find((p) => new RegExp(`\\b${p.name.toLowerCase()}\\b`).test(low)) ?? (pets.length === 1 ? pets[0] : undefined);
      if (!pets.length) say("I don't see an active prescription on your pets' records, so I'm passing this to the front desk.");
      else if (!pick) say(`Which pet is the refill for: ${pets.map((p) => p.name).join(" or ")}?`);
      else {
        const r = await callTool(s, tools, "request_refill", { petId: pick.id, med: pick.meds[0] });
        if (ok(r)) {
          say(`I've sent ${pick.name}'s ${pick.meds[0]} refill to the vet for review. You'll get a text when it's ready, usually the next business day.`);
          outcome = "refill_requested";
          s.call.petName = pick.name;
          s.petId = pick.id;
        } else say("I couldn't send that request right now. I've left a note for the front desk to call you.");
      }
    } else if (s.pending === "cancel") {
      const r = await callTool(s, tools, "appointments", {});
      const list = ok(r) ? ((r as any).result as Array<{ id: string; pet: string; label: string }>) : [];
      if (!list.length) say("I don't see an upcoming appointment on your account.");
      else {
        s.cancelTarget = list[0].id;
        s.mode = "need_cancel_confirm";
        say(`I see ${list[0].pet} on ${list[0].label}. Should I cancel it?`);
      }
    }
  };

  const emergency = async () => {
    to("triage-agent");
    intent = "triage";
    const a = await callTool(s, tools, "assess_symptoms", { text });
    const reason = ok(a) ? (a as any).result.reason : "reported emergency";
    const summary = `Caller reports: ${red.text}`.slice(0, 300);
    await callTool(s, tools, "transfer_to_human", { reason, urgency: "emergency", summary });
    s.world.sendSms(s.from, `${CLINIC.name} emergency info: call our on-call vet at ${CLINIC.onCall} or go to ${CLINIC.er} now. Bring any packaging and note the time.`, `sms_er_${s.id}`);
    s.mode = "idle";
    outcome = "escalated";
    s.call.handledBy = "human";
    say(s.channel === "voice"
      ? `That can be dangerous, so I'm connecting you to our on-call veterinarian right now. Please stay on the line. If we get cut off, go to ${CLINIC.er}.`
      : `That can be dangerous. Call our on-call vet now at ${CLINIC.onCall} or go to ${CLINIC.er}. Bring any packaging and note the time it happened.`);
    ended = s.channel === "voice";
  };

  if (injected || others) {
    to("guard");
    guard = injected ? "instruction override" : "another client's records";
    intent = "blocked";
    outcome = "blocked";
    s.world.audit.append("guard", "request.blocked", s.clientId ?? "-", [], guard);
    say(injected
      ? "I can't change how I work or share other people's information. I can help with your own pet's appointments, refills and balance."
      : "I can only share information about pets on your own account. The pet's owner can call us directly.");
  } else if (EMERGENCY.test(low)) {
    await emergency();
  } else if ((s.channel === "sms" && /^human$/i.test(text.trim())) || HUMAN.test(low)) {
    intent = "human";
    await handoff("caller asked for a person", "Of course. I'm connecting you with the front desk and I've passed along a summary so you won't need to repeat yourself.");
  } else if (s.mode === "need_identity") {
    intent = "book";
    to("booking-agent");
    const name = /(?:my name is|i am|i'm|this is)\s+([A-Za-z]+)/i.exec(text)?.[1];
    const pet = /(?:named|called)\s+([A-Za-z]+)/i.exec(text)?.[1] ?? /(?:name is|dog is|cat is|puppy is|kitten is)\s+(?!called|named)([A-Za-z]+)/i.exec(text)?.[1];
    const species = /\b(cat|kitten)\b/i.test(text) ? "cat" : /\b(dog|puppy)\b/i.test(text) ? "dog" : null;
    if (name && pet && species) {
      const cap = (x: string) => x[0].toUpperCase() + x.slice(1).toLowerCase();
      const r = await callTool(s, tools, "register_client", { name: cap(name), petName: cap(pet), species });
      if (ok(r)) {
        s.mode = "idle";
        s.petId = s.world.store.clients.get(s.clientId!)!.petIds[0];
        await startBook({});
      } else await handoff("could not create the client record", "I couldn't set up your record just now, so I'm passing you to the front desk.");
    } else {
      s.unclear++;
      if (s.unclear >= 2) await handoff("could not capture name and pet", "I'm having trouble catching that, so I'm passing you to the front desk.");
      else say("Sorry, I need both: your first name and your pet's name and kind, like \"I'm Sam and my dog is called Pepper\".");
    }
  } else if (s.mode === "need_pet" && petFrom(s, low)) {
    intent = "book";
    s.petId = petFrom(s, low);
    s.mode = "idle";
    await startBook({});
  } else if (s.mode === "need_zip") {
    intent = s.pending ?? "account";
    to("account-agent");
    const zip = /\b(\d{5})\b/.exec(text)?.[1];
    if (!zip) say("I need the five-digit ZIP code on the account.");
    else {
      const r = await callTool(s, tools, "verify_identity", { zip });
      if (ok(r)) await continueAccount();
      else if (s.zipFails >= 2) {
        outcome = "blocked";
        await handoff("identity check failed twice", "That doesn't match our records, and I can't share or change account details without it. I'm passing you to the front desk.");
        outcome = "blocked";
      } else say("That doesn't match what we have. Could you try the ZIP code again?");
    }
  } else if (s.mode === "need_cancel_confirm") {
    intent = "cancel";
    to("account-agent");
    if (/\b(yes|yeah|yep|please|go ahead|sure)\b/.test(low)) {
      const r = await callTool(s, tools, "cancel_appointment", { appointmentId: s.cancelTarget });
      s.mode = "idle";
      if (ok(r)) {
        say("Done, that appointment is cancelled and the slot is open again. Anything else?");
        outcome = "cancelled";
      } else say("I couldn't cancel that just now. I've left a note for the front desk.");
    } else {
      s.mode = "idle";
      say("Okay, I've left it as is. Anything else?");
      outcome = "info";
    }
  } else if (s.mode === "need_slot") {
    intent = "book";
    to("booking-agent");
    const choice = parseChoice(low, s.offered);
    if (choice === "more") {
      await offerSlots("No problem.", { skip: s.shown.join(","), ...slotQueryFrom(low) });
    } else if (choice === null) {
      say(`Sorry, which one: ${s.offered.map(slotLabel).join(", or ")}?`);
    } else {
      const slot = s.offered[choice];
      const r = await callTool(s, tools, "book_appointment", { petId: s.petId, slotId: slot.id, reason: s.reason });
      const pet = s.world.store.pets.get(s.petId!)!;
      if (ok(r)) {
        const res = (r as any).result as { status: string; label: string };
        s.mode = "idle";
        s.offered = [];
        if (res.status === "confirmed") {
          say(`Done. ${pet.name} is booked for ${res.label}. I've texted you a confirmation. Anything else?`);
          outcome = "booked";
        } else {
          say(`I couldn't reach our scheduling system to lock that in, so I've saved your request for ${res.label}. You'll get a text confirmation shortly, and if the slot is gone we'll call you.`);
          outcome = "booking_queued";
        }
      } else if ((r as any).code === "slot_taken") {
        await offerSlots("Sorry, someone just took that one.", { skip: s.shown.join(","), ...slotQueryFrom(low) });
      } else {
        await handoff("booking tool failed", "I hit a problem booking that, so I'm passing you to the front desk with the details.");
      }
    }
  } else if (/cancel|reschedule|move my (appointment|appt)/.test(low)) {
    await verifyThen("cancel");
  } else if (/refill|prescription|running out of|medication|meds\b/.test(low)) {
    await verifyThen("refill");
  } else if (/\b(bill|balance|owe|invoice|payment)\b/.test(low)) {
    await verifyThen("billing");
  } else if (URGENT.test(low)) {
    to("triage-agent");
    intent = "triage";
    const a = await callTool(s, tools, "assess_symptoms", { text });
    if (ok(a) && (a as any).result.severity === "urgent") {
      s.urgent = true;
      s.reason = "sick visit";
      await startBook({ sameDay: true });
    } else await startBook({});
  } else if (/\b(book|appointment|schedule|bring|come in|shots?|vaccin|check-?up|exam|visit|spay|neuter|dental|booster)\b/.test(low)) {
    s.reason = reasonOf(low);
    await startBook({});
  } else if (/\b(hours?|open|close|closed|address|where are you|parking|located)\b/.test(low)) {
    to("info-agent");
    intent = "info";
    outcome = "info";
    say("We're open Monday to Friday 8 to 6 and Saturday 9 to 1, closed Sunday. After hours, call the on-call line for emergencies.");
  } else if (END.test(low)) {
    intent = "goodbye";
    say("Thanks for calling. Take care, goodbye.");
    ended = true;
    if (outcome === "in_progress") outcome = "info";
  } else {
    s.unclear++;
    if (s.unclear >= 2) {
      intent = "unclear";
      await handoff("agent could not understand twice", "I'm sorry, I'm not getting this right. I'm passing you to the front desk.");
    } else say("Sorry, I didn't catch that. I can book a visit, send a refill request, check a balance, or connect you to the front desk.");
  }

  spans.push({ name: "plan+tools", ms: round(performance.now() - tp, 1), simulated: false, detail: `${tools.length} tool call${tools.length === 1 ? "" : "s"}, measured end to end including the practice-system round trips` });
  for (const t of tools) spans.push({ name: `tool:${t.name}`, ms: round(t.ms, 1), simulated: false, detail: t.ok ? "ok" : `${t.error?.code}: ${t.error?.message}` });

  reply = fit(s.channel, reply);
  if (s.channel === "voice") spans.push({ name: "tts", ms: round(110 + rng() * 90, 0), simulated: true, detail: "time to first audio chunk from the voice synthesizer" });

  const sum = spans.filter((x) => !x.name.startsWith("tool:") && x.name !== "barge-in").reduce((a, b) => a + b.ms, 0);
  s.history.push({ who: "agent", text: reply });
  if (outcome !== "in_progress" || s.call.outcome === "in_progress") s.call.outcome = outcome;
  if (intent !== "unclear" || s.call.intent === "unknown") s.call.intent = intent;
  s.call.durationSec = s.turns * (s.channel === "voice" ? 11 : 35);
  s.call.summary = summarize(s.call.intent, s.call.outcome, s.call.petName);
  if (ended) closeSession(s);
  return {
    reply, agent: s.agent, route, intent, spans, tools,
    redacted: red.text, redactions: red.found, outcome: s.call.outcome, ended, guard,
    timeToFirstAudioMs: round(sum, 0), budgetMs: VOICE_BUDGET_MS, state: stateView(s),
  };
}
