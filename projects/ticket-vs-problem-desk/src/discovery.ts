export type ProblemId = "status-calls" | "late-backorders" | "retyped-orders" | "wrong-part-returns";

export interface Problem {
  id: ProblemId;
  name: string;
  perWeek: number;
  minutes: number;
  unit: string;
  keywords: string[];
}

export interface Note {
  who: string;
  level: "End user" | "Customer" | "Manager" | "Executive";
  quote: string;
  problem: ProblemId;
}

export interface Option {
  id: string;
  problem: ProblemId;
  name: string;
  weeks: number;
  removes: number;
  ai: "No AI" | "AI helps" | "AI is the product";
  why: string;
  tradeoff: string;
}

export const TICKET = "Add an AI chatbot to the website so customers stop phoning the parts counter to ask where their order is.";
export const TICKET_PROBLEM: ProblemId = "status-calls";
export const TICKET_OPTION = "chatbot";

export const PROBLEMS: Problem[] = [
  { id: "status-calls", name: "“Where is my order?” calls", perWeek: 60, minutes: 4, unit: "calls",
    keywords: ["where is", "status", "call", "phone", "truck", "tracking", "left yet"] },
  { id: "late-backorders", name: "Out of stock found at packing, not at order", perWeek: 25, minutes: 35, unit: "orders",
    keywords: ["backorder", "out of stock", "shelf", "stock", "packing", "promised", "short"] },
  { id: "retyped-orders", name: "Emailed orders retyped by hand", perWeek: 180, minutes: 3, unit: "orders",
    keywords: ["retype", "type it", "typing", "email", "enter it", "twice", "copy"] },
  { id: "wrong-part-returns", name: "Wrong part shipped and returned", perWeek: 12, minutes: 25, unit: "returns",
    keywords: ["wrong part", "return", "serial", "doesn't fit", "sent back", "model year"] },
];

export const NOTES: Note[] = [
  { who: "Parts counter clerk", level: "End user", problem: "status-calls",
    quote: "I tallied a week: about sixty status calls. Most I answer by walking over to the dispatcher's whiteboard." },
  { who: "Parts counter clerk", level: "End user", problem: "retyped-orders",
    quote: "Dealers email orders. I type each one into the order system, roughly 180 a week, three minutes apiece." },
  { who: "Warehouse picker", level: "End user", problem: "late-backorders",
    quote: "Around 25 times a week the shelf is empty when I go to pack. Then somebody has to phone and find another one." },
  { who: "Repair shop owner", level: "Customer", problem: "late-backorders",
    quote: "I do not care where the box is. I care that you told me Tuesday and it was never in stock." },
  { who: "Service manager", level: "Manager", problem: "wrong-part-returns",
    quote: "A dozen returns a week are the right part for the wrong serial range." },
  { who: "VP of operations", level: "Executive", problem: "status-calls",
    quote: "The phones never stop. It must be two hundred status calls a week. A chatbot would fix that." },
];

export const OPTIONS: Option[] = [
  { id: "chatbot", problem: "status-calls", name: "Chatbot on the website (the ticket)", weeks: 4, removes: 0.3, ai: "AI is the product",
    why: "A language model can phrase an answer, but truck departures live on a whiteboard it cannot read.",
    tradeoff: "Customers who prefer the phone keep calling, and the bot says “processing” when it does not know." },
  { id: "departure-text", problem: "status-calls", name: "Text the customer when the truck leaves", weeks: 2, removes: 0.7, ai: "No AI",
    why: "The answer is one fact recorded once by the dispatcher. A message rule is cheaper and cannot make it up.",
    tradeoff: "The dispatcher gains one tap per truck." },
  { id: "stock-at-order", problem: "late-backorders", name: "Show real stock while the order is taken", weeks: 3, removes: 0.7, ai: "No AI",
    why: "Stock minus open picks is arithmetic. A model would only add a way to be wrong.",
    tradeoff: "Shelf counts must be kept honest, or the screen is trusted less than a walk to the shelf." },
  { id: "substitute-suggester", problem: "late-backorders", name: "Suggest a substitute part", weeks: 6, removes: 0.3, ai: "AI helps",
    why: "A model can propose candidates from catalog text, but a person has to confirm fitment before it ships.",
    tradeoff: "Needs a checked cross-reference list that nobody owns yet." },
  { id: "email-intake", problem: "retyped-orders", name: "Read emailed orders into a draft for the clerk", weeks: 4, removes: 0.6, ai: "AI helps",
    why: "Every dealer writes orders differently, which suits a model. Part numbers are checked against the catalog and the clerk approves.",
    tradeoff: "The clerk still reviews every draft. Bad drafts cost more time than typing." },
  { id: "serial-check", problem: "wrong-part-returns", name: "Require the serial number and check the range", weeks: 2, removes: 0.6, ai: "No AI",
    why: "Fitment is a range lookup in the maker's catalog.",
    tradeoff: "Adds a question to every order, and some callers will not have the plate handy." },
];

export interface Figure { perWeek: number; minutes: number }
export type Figures = Record<ProblemId, Figure>;

export const startingFigures = (): Figures =>
  Object.fromEntries(PROBLEMS.map((p) => [p.id, { perWeek: p.perWeek, minutes: p.minutes }])) as Figures;

export const hours = (f: Figure): number => (f.perWeek * f.minutes) / 60;

export function rank(figures: Figures) {
  const total = PROBLEMS.reduce((sum, p) => sum + hours(figures[p.id]), 0);
  return PROBLEMS.map((p) => ({ ...p, hours: hours(figures[p.id]), share: total ? hours(figures[p.id]) / total : 0 }))
    .sort((a, b) => b.hours - a.hours);
}

// Two engineers at 40 hours a week.
export function payback(option: Option, figures: Figures) {
  const saved = hours(figures[option.problem]) * option.removes;
  return { saved, weeks: saved > 0 ? Math.ceil((option.weeks * 80) / saved) : null };
}

export function recommend(figures: Figures): Option {
  const top = rank(figures)[0].id;
  return OPTIONS.filter((o) => o.problem === top)
    .sort((a, b) => (payback(a, figures).weeks ?? Infinity) - (payback(b, figures).weeks ?? Infinity))[0];
}

export function memo(option: Option, figures: Figures): string {
  const ranked = rank(figures);
  const ticket = ranked.find((p) => p.id === TICKET_PROBLEM)!;
  const chosen = ranked.find((p) => p.id === option.problem)!;
  const { saved, weeks } = payback(option, figures);
  const lines = [
    `You asked for: ${TICKET}`,
    `What we heard: status calls take about ${ticket.hours.toFixed(1)} staff hours a week, ${Math.round(ticket.share * 100)}% of the time lost across the four problems.`,
    `What we propose: ${option.name.replace(" (the ticket)", "")}. It targets “${chosen.name.replace(/[“”]/g, "'")}” (${chosen.hours.toFixed(1)} hours a week).`,
    `AI: ${option.ai === "No AI" ? "none" : option.ai === "AI helps" ? "assists, a person decides" : "central"}. ${option.why}`,
    `Cost and return: about ${option.weeks} weeks for two engineers, about ${saved.toFixed(1)} hours a week back` +
      (weeks ? `, so the time is repaid in about ${weeks} weeks.` : "."),
    `What you give up: ${option.tradeoff}`,
  ];
  if (option.problem !== TICKET_PROBLEM) lines.push("The status calls stay as they are in this first release.");
  return lines.join("\n\n");
}

export interface Session { tester: string; correct: boolean; seconds: number }
export const GATE = { sessions: 5, successRate: 0.8, medianSeconds: 45 };

export function shipGate(sessions: Session[]) {
  const times = sessions.map((s) => s.seconds).sort((a, b) => a - b);
  const mid = times.length >> 1;
  const median = times.length === 0 ? 0 : times.length % 2 ? times[mid] : (times[mid - 1] + times[mid]) / 2;
  const rate = sessions.length ? sessions.filter((s) => s.correct).length / sessions.length : 0;
  const blockers: string[] = [];
  if (sessions.length < GATE.sessions) blockers.push(`${GATE.sessions - sessions.length} more test session(s) needed`);
  if (sessions.length && rate < GATE.successRate) blockers.push(`only ${Math.round(rate * 100)}% gave the right answer (need ${GATE.successRate * 100}%)`);
  if (median > GATE.medianSeconds) blockers.push(`median time ${median}s is over ${GATE.medianSeconds}s`);
  return { ship: blockers.length === 0, rate, median, blockers };
}

export const SAMPLE_SESSIONS: Session[] = [
  { tester: "Counter clerk A", correct: true, seconds: 31 },
  { tester: "Counter clerk B", correct: true, seconds: 44 },
  { tester: "Weekend temp", correct: false, seconds: 72 },
  { tester: "Service writer", correct: true, seconds: 27 },
];
