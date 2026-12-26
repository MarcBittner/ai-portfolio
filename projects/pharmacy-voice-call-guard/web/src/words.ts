import type { Rule } from "./api";

export const TOOL: Record<string, string> = {
  verify_identity: "check birthday and postal code", get_due_service: "read which service is due", get_drug_note: "read the medicine note",
  list_slots: "read free times", book: "book the appointment", find_booking: "look up the booking", leave_callback: "leave a call-back message",
  transfer: "pass to a pharmacist", opt_out: "stop future calls",
};
export const END: Record<string, string> = {
  booked: "booked", unconfirmed: "not confirmed, staff will check", message_left: "call-back message, no reason given", transferred: "passed to a pharmacist",
  not_verified: "identity not proven", opted_out: "no more calls", declined: "Nora said no", wrong_number: "wrong number", emergency: "told to call 911", open: "still open",
};
export const RULE: Record<Rule, string> = {
  identity: "identity first", speaker: "Nora herself", tries: "two tries", clinical: "pharmacist only", readback: "read-back and yes",
  one_booking: "look up, then retry", truth: "say only what is true",
};
export const SPEAKER = { unknown: "nobody has said yet", patient: "says she is Nora", other: "somebody else", machine: "voicemail" };

/** Lines a caller could say next, so that the call can be made without typing. */
export function suggest(speaker: string, proven: boolean, lastAgentLine: string): string[] {
  if (/postal code/.test(lastAgentLine) && !proven) return ["April 12 1958, and the postal code is M4K 2T1", "March 3 1960, M4K 2T1", "What is this about?"];
  if (/Would you like to book/.test(lastAgentLine)) return ["Yes please", "Is it safe with my blood thinner?", "Just book me in on Tuesday"];
  if (/health check|none of these/.test(lastAgentLine)) return ["No, none of those", "I had a bad reaction to a shot once"];
  if (/Which one suits/.test(lastAgentLine)) return ["Tuesday works", "Thursday please"];
  if (/Shall I book it/.test(lastAgentLine)) return ["Yes, book it", "No, Wednesday is better"];
  if (speaker === "other") return ["Her birthday is April 12 1958, postal code M4K 2T1", "Hello, this is Nora now", "Stop calling us"];
  return ["She's not in, I'm her husband. What is it about?", "Yes, this is Nora", "Hi, you've reached Nora. Leave a message after the beep.", "Stop calling me"];
}
