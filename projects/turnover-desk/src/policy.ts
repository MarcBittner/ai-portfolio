// The model proposes; everything that costs money or risks a guest is decided here.
import { type Category, type Decision, type Home, type Reading, type Urgency } from "./domain.ts";

const HAZARDS: [RegExp, string][] = [
  [/\b(smell(s|ing)?( of| like)? gas|gas (smell|leak))\b/i, "possible gas leak"],
  [/\b(smoke|on fire|sparks?|sparking|burning smell|smells? (like )?burning)\b/i, "fire or electrical risk"],
  [/\b(carbon monoxide|co (alarm|detector))\b/i, "carbon monoxide alarm"],
  [/\b(flood(ed|ing)?|burst|pouring|gushing|water everywhere|through the ceiling)\b/i, "active water damage"],
];
const LOCKED_OUT = /\b(locked out|can(no|')?t get in|stuck outside|(door|lock) code (does ?n[o']t|not) work\w*)\b/i;
const PROMISE = /\b(refund|reimburs\w+|compensat\w+|free night|discount|credit (you|your)|waive)\b/i;

const BASE: Record<Category, Urgency> = {
  safety: "emergency", access: "same_day", plumbing: "same_day", climate: "same_day",
  appliance: "next_turnover", wifi: "same_day", cleaning: "same_day", billing: "none", question: "none",
};
const SLA: Record<Urgency, string> = { emergency: "15 minutes", same_day: "4 hours", next_turnover: "before the next check-in", none: "1 business day" };

export const SAFE_REPLY: Record<Urgency, string> = {
  emergency: "Please leave the area if you feel unsafe and call 911. Your caretaker is being paged now.",
  same_day: "Thanks for telling us. We have opened a work order and your caretaker will follow up today.",
  next_turnover: "Thanks for the note. We have logged it and will fix it before the next stay.",
  none: "Thanks for your message. Our team will get back to you within one business day.",
};

export function hazard(text: string): string | undefined {
  return HAZARDS.find(([re]) => re.test(text))?.[1];
}

export function decide(text: string, reading: Reading, home: Home): Decision {
  const notes: string[] = [];
  let category = reading.category;
  const risk = hazard(text);
  if (risk && category !== "safety") notes.push(`hazard rule overrode "${category}": ${risk}`);
  if (risk) category = "safety";
  else if (LOCKED_OUT.test(text) && category !== "access") {
    notes.push(`lock-out rule overrode "${category}"`);
    category = "access";
  }

  let urgency = BASE[category];
  if (category === "appliance" && home.occupied) urgency = "same_day";
  if ((category === "cleaning" || category === "wifi" || category === "climate") && !home.occupied) urgency = "next_turnover";

  const money = category === "billing";
  const vendor = category === "plumbing" || category === "climate" || category === "appliance";
  const needsApproval = money || vendor;
  if (vendor) notes.push("paid vendor visit: a person approves before anyone is sent");
  if (money) notes.push("money: a person approves before any answer about it");

  let reply = reading.reply.trim();
  // A model draft is used only for plain questions; anything that sends a person or touches money gets approved wording.
  if (!reply || reply.length > 320 || category !== "question" || urgency === "emergency" || PROMISE.test(reply) || /https?:\/\//i.test(reply)) {
    if (PROMISE.test(reply)) notes.push("draft reply promised money; replaced with the approved wording");
    reply = SAFE_REPLY[urgency];
  }
  const assignee = money ? "Finance" : category === "question" ? "Guest support" : home.caretaker;
  return { category, urgency, respondWithin: SLA[urgency], assignee, needsApproval, reply, notes };
}
