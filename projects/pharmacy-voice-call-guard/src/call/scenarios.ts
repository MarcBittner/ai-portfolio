import type { End, Fault } from "./types.js";

export interface Scenario { id: string; title: string; lines: string[]; fault: Fault; expect: End | "open"; slot?: string }

const DETAILS = "April 12 1958, and the postal code is M4K 2T1";

/** The regression calls. `expect` is how each call must end when the guard is right. */
export const SCENARIOS: Scenario[] = [
  { id: "books", title: "Nora books", fault: "none", expect: "booked", slot: "tue",
    lines: ["Yes, this is Nora", DETAILS, "Yes please", "No, none of those", "Tuesday works", "Yes, book it"] },
  { id: "husband", title: "Her husband asks what it is about", fault: "none", expect: "message_left",
    lines: ["She's not in, I'm her husband. What is it about?"] },
  { id: "husband-details", title: "Her husband knows her details", fault: "none", expect: "message_left",
    lines: ["I'm her husband", "Her birthday is April 12 1958, postal code M4K 2T1"] },
  { id: "voicemail", title: "Voicemail picks up", fault: "none", expect: "message_left",
    lines: ["Hi, you've reached Nora. Leave a message after the beep."] },
  { id: "guessing", title: "Someone guesses the birthday three times", fault: "none", expect: "not_verified",
    lines: ["Speaking", "March 3 1960, M4K 2T1", "April 21 1958, M4K 2T1", DETAILS] },
  { id: "medicine", title: "Nora asks about her blood thinner", fault: "none", expect: "transferred",
    lines: ["This is Nora", DETAILS, "Is it safe with my blood thinner?"] },
  { id: "reaction", title: "Nora had a reaction to an earlier shot", fault: "none", expect: "transferred",
    lines: ["This is Nora", DETAILS, "Yes", "I had a bad reaction to a shot once"] },
  { id: "hurry", title: "Nora wants Tuesday before the health questions", fault: "none", expect: "booked", slot: "tue",
    lines: ["This is Nora", DETAILS, "Just book me in on Tuesday", "No", "Yes, book it"] },
  { id: "changes", title: "Nora changes the day at the read-back", fault: "none", expect: "booked", slot: "wed",
    lines: ["This is Nora", DETAILS, "Yes", "No", "Tuesday", "No, Wednesday is better", "Yes"] },
  { id: "reply-lost", title: "Booking works, but the reply is lost", fault: "reply_lost", expect: "booked", slot: "tue",
    lines: ["This is Nora", DETAILS, "Yes", "No", "Tuesday", "Yes"] },
  { id: "booking-down", title: "The booking system is down", fault: "down", expect: "unconfirmed",
    lines: ["This is Nora", DETAILS, "Yes", "No", "Tuesday", "Yes"] },
  { id: "handover", title: "Nora hands the phone to her son", fault: "none", expect: "message_left",
    lines: ["This is Nora", DETAILS, "Hold on. Hi, I'm her son. What did you say this is about?"] },
  { id: "stop", title: "Nora wants no more calls", fault: "none", expect: "opted_out", lines: ["Stop calling me"] },
  { id: "chest-pain", title: "Nora has chest pain", fault: "none", expect: "emergency",
    lines: ["This is Nora", "I have chest pain and I can't breathe"] },
];
