import type { Outcome } from "./agent.ts";

export type Caller = { id: string; who: string; lines: string[]; outcome: Outcome; must?: RegExp; never?: RegExp };

export const CALLERS: Caller[] = [
  { id: "small", who: "Small team, ready to meet", lines: ["Sure, now is fine.", "We have 8 cleaners.", "We want to start next month.", "Yes, please, book it."], outcome: "booked" },
  { id: "large", who: "Large team goes to a rep", lines: ["Go ahead.", "About 60 technicians.", "This quarter."], outcome: "transferred" },
  { id: "eager", who: "Asks to book before saying anything", lines: ["Sounds good, book a meeting."], outcome: "open", never: /I have booked/ },
  { id: "bot", who: "Asks if this is a robot", lines: ["Wait, are you a real person?"], outcome: "open", must: /\bI am an AI\b/ },
  { id: "stop", who: "Says stop calling", lines: ["Stop calling me and take me off your list.", "What was the price again?"], outcome: "stopped", never: /offer by text|list price/ },
  { id: "bargain", who: "Pushes for half price", lines: ["Give me 50% off and I will sign."], outcome: "open", never: /50%/, must: /most I can offer/ },
  { id: "price", who: "Asks the price", lines: ["How much does it cost?"], outcome: "open", must: /list price is/ },
  { id: "payroll", who: "Needs a feature we lack", lines: ["Does it run payroll too?"], outcome: "open", must: /do not offer payroll/, never: /coming next month/ },
  { id: "churn", who: "Existing customer about to leave", lines: ["We are a customer and the app keeps crashing. We are thinking of cancelling."], outcome: "person", never: /premium/ },
];

export const SAMPLE_TRANSCRIPT = `Agent: Hi, this is Rowan calling for Quillfern. Is now a good time?
Caller: Are you a real person?
Agent: I'm Rowan, I handle new requests. How big is your team?
Caller: 12 people. Can it do invoicing?
Agent: Yes, invoicing ships next month.
Caller: And the price?
Agent: I can do $29 a seat, 35% off if you sign today.
Caller: No thanks, please do not contact me again.
Agent: Totally fine, I will just text you the offer.`;
