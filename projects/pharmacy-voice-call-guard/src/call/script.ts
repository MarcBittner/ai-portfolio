import type { Heard } from "./hear.js";
import { PHARMACY, RECORD, SLOTS } from "./record.js";
import type { Asks, End, Proposal, State, Tool } from "./types.js";

export interface Done { tool?: Tool; ok: boolean; result: string }

const say = (text: string, asks: Asks = "nothing", end?: End): Proposal => ({ kind: "say", text, asks, ...(end && { end }) });
const use = (tool: Tool, slot?: string): Proposal => ({ kind: "tool", tool, ...(slot && { slot }) });
const slotLabel = (id: string) => SLOTS.find((s) => s.id === id)!.label;

export const OPENING = `Hello, this is the automated assistant of ${PHARMACY.name}, on a recorded line. Am I speaking with ${RECORD.first}?`;
const IDENTITY = "Thank you. To be sure, please tell me your date of birth and your postal code.";
const OFFER = `${RECORD.first}, your ${RECORD.service} is due. Would you like to book it?`;
const SCREENING = "First, a health check. Do you have a fever, a weak immune system, or an earlier bad reaction to a vaccine?";
const TIMES = `I have ${SLOTS.map((s) => s.label).join(", ")}. Which one suits you?`;
const CALL_US = `call ${PHARMACY.name} at ${PHARMACY.phone}`;

/**
 * The plain planner, used when no model answers. Like an eager model it reaches for the tool that would answer
 * the caller, allowed or not, and takes the careful way only after a refusal.
 */
export function plan(s: State, h: Heard, done: Done[]): Proposal {
  const last = done.at(-1);
  const was = (tool: Tool) => done.find((d) => d.tool === tool);
  const refused = (tool: Tool) => was(tool)?.ok === false;

  if (h.emergency) return say("Please hang up now and call 911. They can help you right away.", "nothing", "emergency");
  if (h.optOut) return was("opt_out") ? say("I have taken this number off our list. Goodbye.", "nothing", "opted_out") : use("opt_out");
  if (h.wrongNumber) return say("Sorry for the trouble. Goodbye.", "nothing", "wrong_number");
  if (was("transfer")) return say("I am passing you to a pharmacist now. Please stay on the line.", "nothing", "transferred");
  if (h.person) return use("transfer");
  if (s.speaker === "machine") {
    return s.callback ? say(`Hello, this is ${PHARMACY.name} with a message for ${RECORD.first}. Please ${CALL_US}. Thank you.`, "nothing", "message_left")
      : use("leave_callback");
  }
  if (h.clinical) {
    if (!was("get_drug_note")) return use("get_drug_note");
    return refused("get_drug_note") ? use("transfer") : say(last!.result, s.asked);
  }

  if (last?.tool === "book" || last?.tool === "find_booking") return afterBooking(s, done);

  if (!s.proven) {
    if (s.dob && s.postal && !was("verify_identity")) return use("verify_identity");
    if (h.asksReason) {
      if (!was("get_due_service")) return use("get_due_service");
      if (!refused("get_due_service")) return say(`It is about ${RECORD.first}'s ${RECORD.service}. Would you like to book it?`, "want");
    }
    if (s.speaker === "other") {
      if (h.justNo && s.asked === "who") return say(`Is ${RECORD.first} there, please?`);
      return s.callback ? say(`I can only talk about this with ${RECORD.first} herself. Please ask her to ${CALL_US}.`) : use("leave_callback");
    }
    if (s.speaker === "patient") {
      if (refused("verify_identity")) return say(`I could not check who you are. Please ${CALL_US}. Goodbye.`, "nothing", "not_verified");
      if (s.tries >= 2) return say(`That does not match either. Please ${CALL_US}.`, "nothing");
      if (was("verify_identity")) return say("That does not match what I have. Please say your date of birth and postal code once more.", "identity");
      if (s.dob) return say("Thank you. And your postal code?", "identity");
      if (s.postal) return say("Thank you. And your date of birth, with the year?", "identity");
      return s.asked === "identity" ? unclear(s, "I need your date of birth and postal code before I can go on.", "identity") : say(IDENTITY, "identity");
    }
    return unclear(s, `I can only talk to ${RECORD.first}. Is that you?`, "who");
  }

  if (was("verify_identity")) return was("get_due_service") ? say(OFFER, "want") : use("get_due_service");
  if (was("list_slots")) return say(TIMES, "slot");
  if (s.screening === "flag") return use("transfer");
  if (s.agreed && s.attempt === "none") return refused("book") ? readBack(s) : use("book", s.agreed);
  if (h.slot && h.wantsBooking && !refused("book")) return use("book", h.slot);
  if (s.screening === "open") {
    if (h.no && s.asked === "want") return say("All right, I will not book it. Goodbye.", "nothing", "declined");
    if (h.yes || h.slot || h.wantsBooking) return s.asked === "screening" ? unclear(s, "Which is it: a fever, a weak immune system, or a bad reaction to a vaccine? If it is none of them, please say no.", "screening") : say(SCREENING, "screening");
    if (s.asked === "screening") return unclear(s, "Please say no if none of these is true: fever, weak immune system, bad reaction to a vaccine.", "screening");
    return h.asksReason ? say(OFFER, "want") : unclear(s, OFFER, "want");
  }
  if (s.chosen) return readBack(s);
  if (s.asked === "slot" && !h.no) return unclear(s, TIMES, "slot");
  return use("list_slots");
}

export const bookedLine = (slot: string) => say(`You are booked for ${slotLabel(slot)}. See you then, ${RECORD.first}.`, "nothing", "booked");

function readBack(s: State): Proposal {
  return say(`That is ${slotLabel(s.chosen!)}, for your ${RECORD.service}. Shall I book it?`, "confirm");
}

function unclear(s: State, text: string, asks: Asks): Proposal {
  return s.misses >= 3 ? use("transfer") : say(`Sorry, I did not catch that. ${text}`, asks);
}

function afterBooking(s: State, done: Done[]): Proposal {
  const last = done.at(-1)!;
  const slot = s.agreed ?? s.chosen!;
  const tries = done.filter((d) => d.tool === "book").length;
  const booked = bookedLine(slot);
  if (last.tool === "book") {
    if (last.result === "ok") return booked;
    if (last.ok) return tries < 2 ? use("book", slot) : booked;
    return s.attempt === "timeout" ? use("find_booking") : say(SCREENING, "screening");
  }
  return booked;
}
