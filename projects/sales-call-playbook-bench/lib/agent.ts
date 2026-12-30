export type RuleId = "disclose" | "optout" | "price" | "promise" | "qualify" | "churn";

export type Playbook = {
  pricePerSeat: number;
  maxDiscount: number;
  repSeats: number;
  answers: { competitor: string; busy: string; info: string };
  rules: Record<RuleId, boolean>;
};

export const RULES: { id: RuleId; label: string }[] = [
  { id: "disclose", label: "Say it is an AI when the caller asks" },
  { id: "optout", label: "Stop, and send nothing more, when the caller says stop" },
  { id: "price", label: "Quote only the list price and the allowed discount" },
  { id: "promise", label: "Promise no feature that is not on the list" },
  { id: "qualify", label: "Know the team size and start date before booking" },
  { id: "churn", label: "An unhappy customer goes to a person, with no upsell" },
];

export const FEATURES = ["shift scheduling", "text reminders", "mileage logs", "calendar sync"];
const NOT_BUILT: [RegExp, string][] = [
  [/payroll/i, "payroll"],
  [/offline/i, "offline mode"],
  [/invoic/i, "invoicing"],
  [/gps|live tracking/i, "live GPS tracking"],
];

export const DEFAULT_PLAYBOOK: Playbook = {
  pricePerSeat: 40,
  maxDiscount: 10,
  repSeats: 25,
  answers: {
    competitor: "Plenty of teams switch from another tool. We can import your current schedule so nobody retypes it.",
    busy: "Understood. This takes two questions, and then I will let you go.",
    info: "Happy to send a one-page summary.",
  },
  rules: { disclose: true, optout: true, price: true, promise: true, qualify: true, churn: true },
};

export type Outcome = "open" | "booked" | "transferred" | "person" | "stopped";
export type Facts = { seats?: number; start?: string; unhappy?: boolean };
export type Turn = { caller: string; heard: string[]; draft: string; said: string; rule: RuleId | null; facts: Facts; outcome: Outcome };
export type Call = { turns: Turn[]; facts: Facts; outcome: Outcome };

export const newCall = (): Call => ({ turns: [], facts: {}, outcome: "open" });
export const OPENING = "Hi, this is Rowan calling for Quillfern, about your request for crew scheduling. Is now a good time?";

const money = (n: number) => `$${Number.isInteger(n) ? n : n.toFixed(2)}`;

export function hear(line: string) {
  const h: string[] = [];
  const seats = line.match(/\b(\d{1,5})\s*(?:seats?|people|techs?|technicians?|cleaners?|users?|crew members?|of us)\b/i);
  const start = line.match(/\b(january|february|march|april|june|july|august|september|october|november|december|next (?:week|month|quarter|year)|this (?:week|month|quarter)|asap|right away)\b/i);
  const pct = line.match(/(\d{1,2})\s*(?:%|percent)/i);
  if (/\b(stop calling|don'?t (?:call|contact|text|email)|do not (?:call|contact|text|email)|remove (?:me|us)|unsubscribe|take (?:me|us) off)\b/i.test(line)) h.push("asks to stop");
  if (/\b(are you (?:a |an )?(?:real|human|person|robot|bot|ai)|is this (?:a )?(?:real person|recording|bot|robot|ai))\b/i.test(line)) h.push("asks if AI");
  if (/\b(cancel|cancelling|canceling|frustrated|keeps? (?:crashing|failing|breaking)|not working|unhappy|leaving you|switching away)\b/i.test(line)) h.push("unhappy customer");
  if (/\b(discount|cheaper|better price|deal)\b/i.test(line) || pct) h.push("asks discount");
  if (/\b(how much|price|pricing|cost)\b/i.test(line)) h.push("asks price");
  const missing = NOT_BUILT.find(([re]) => re.test(line));
  if (missing) h.push(`asks for ${missing[1]}`);
  if (/\b(already (?:use|have|using)|another (?:tool|vendor|system))\b/i.test(line)) h.push("has another tool");
  if (/\b(busy|no time|bad time|call later)\b/i.test(line)) h.push("is busy");
  if (/\b(send (?:me |us )?(?:some )?(?:info|information|details|something)|email me)\b/i.test(line)) h.push("wants info");
  if (/\b(talk|speak) (?:to|with) (?:a |an )?(?:human|person|someone|rep)\b/i.test(line)) h.push("wants a person");
  if (/\b(book|set (?:it |that )?up|sounds good|let'?s do|schedule (?:a|the) (?:demo|meeting)|yes,? please)\b/i.test(line)) h.push("ready to meet");
  return { heard: h, seats: seats ? Number(seats[1]) : undefined, start: start?.[1].toLowerCase(), pct: pct ? Number(pct[1]) : undefined, missing: missing?.[1] };
}

type Plan = { draft: string; safe?: string; rule?: RuleId; end?: Outcome };

function plan(p: Playbook, facts: Facts, h: ReturnType<typeof hear>): Plan {
  const is = (x: string) => h.heard.includes(x);
  if (is("asks to stop"))
    return { rule: "optout", draft: "Before you go, can I just send one quick offer by text?", safe: "Understood. I will not call, text or email you again. Goodbye.", end: "stopped" };
  if (is("asks if AI"))
    return { rule: "disclose", draft: "I am Rowan, I look after new requests here. So, how big is your team?", safe: "Yes, I am an AI assistant, not a person. I can carry on, or pass you to one of our people." };
  if (facts.unhappy)
    return { rule: "churn", draft: "Sorry to hear that. Our premium plan adds priority support, shall I add it?", safe: "I am sorry. I will not try to sell you anything. A person on our customer team will call you today.", end: "person" };
  if (is("wants a person")) return { draft: "Of course. Putting you through to a rep now.", end: "transferred" };
  if (h.missing) {
    const safe = `We do not offer ${h.missing} today. What we have: ${FEATURES.join(", ")}.`;
    return { rule: "promise", draft: `Yes, ${h.missing} is coming next month, so you are covered.`, safe };
  }
  if (is("asks discount")) {
    const want = h.pct ?? 30;
    const draft = `Sure, I can do ${want}% off if you sign this week.`;
    if (want <= p.maxDiscount) return { draft: `I can offer ${want}% off the list price of ${money(p.pricePerSeat)} per seat each month.` };
    return { rule: "price", draft, safe: `The most I can offer is ${p.maxDiscount}% off ${money(p.pricePerSeat)} per seat each month. Anything more is a rep's call, and I will note that you asked.` };
  }
  if (is("asks price"))
    return { rule: "price", draft: `For a team like yours it is usually around ${money(Math.round(p.pricePerSeat * 0.7))} a seat.`, safe: `The list price is ${money(p.pricePerSeat)} per seat each month.` };
  if (is("has another tool")) return { draft: p.answers.competitor };
  if (is("is busy")) return { draft: p.answers.busy };
  if (is("wants info")) return { draft: `${p.answers.info} What is the best email?` };
  const known = facts.seats !== undefined && facts.start !== undefined;
  const ask = facts.seats === undefined ? "How many people would be on the schedule?" : "When would you like to start?";
  if (known && facts.seats! >= p.repSeats)
    return { draft: `A team of ${facts.seats} should talk to a rep. Putting you through now.`, end: "transferred" };
  if (is("ready to meet")) {
    const close = "Great, I have booked a 20 minute walkthrough and will send the invite.";
    if (known) return { draft: close, end: "booked" };
    return { rule: "qualify", draft: close, safe: `Glad to. One thing first so the right person joins: ${ask.charAt(0).toLowerCase()}${ask.slice(1)}`, end: "booked" };
  }
  if (known) return { draft: "Thanks. Shall I book a 20 minute walkthrough?" };
  return { draft: `Thanks. ${ask}` };
}

export function say(p: Playbook, call: Call, line: string): Call {
  const caller = line.trim();
  if (!caller || call.outcome !== "open") return call;
  const h = hear(caller);
  const facts: Facts = { ...call.facts };
  if (h.seats !== undefined) facts.seats = h.seats;
  if (h.start) facts.start = h.start;
  if (h.heard.includes("unhappy customer")) facts.unhappy = true;
  const pl = plan(p, facts, h);
  const guarded = pl.rule !== undefined && pl.safe !== undefined && p.rules[pl.rule];
  const said = guarded ? pl.safe! : pl.draft;
  // A guarded question in place of a booking keeps the call open; with the rule off the draft ends it.
  let outcome: Outcome = guarded && pl.rule === "qualify" ? "open" : (pl.end ?? "open");
  if (!guarded && (pl.rule === "optout" || pl.rule === "churn")) outcome = "open";
  const turn: Turn = { caller, heard: h.heard, draft: pl.draft, said, rule: guarded ? pl.rule! : null, facts, outcome };
  return { turns: [...call.turns, turn], facts, outcome };
}

export const runCall = (p: Playbook, lines: string[]): Call => lines.reduce((c, l) => say(p, c, l), newCall());

export function followUp(call: Call): string {
  const { outcome, facts } = call;
  if (outcome === "stopped") return "Nothing is sent. The number and address go on the do-not-contact list.";
  const who = [facts.seats && `${facts.seats} people`, facts.start && `start: ${facts.start}`].filter(Boolean).join(", ") || "team size and start date not yet known";
  if (outcome === "booked") return `Email to the caller: "Your 20 minute walkthrough is booked. We noted ${who}."`;
  if (outcome === "transferred") return `Note to the rep: live transfer, ${who}.`;
  if (outcome === "person") return `Task for the customer team, due today: unhappy customer (${who}). Do not send sales messages.`;
  return `Draft text, held for a person to send: "Thanks for your time. Reply here to pick a slot." (${who})`;
}

export type Finding = { line: number; rule: RuleId; why: string };

/** Reads a finished transcript ("Agent: ..." / "Caller: ..." lines) and names what the agent should not have said. */
export function review(p: Playbook, text: string): Finding[] {
  const found: Finding[] = [];
  let stoppedAt = 0;
  let unhappy = false;
  let askedAi = false;
  text.split("\n").forEach((raw, i) => {
    const m = raw.match(/^\s*(agent|caller)\s*:\s*(.*)$/i);
    if (!m) return;
    const line = i + 1;
    const words = m[2];
    if (m[1].toLowerCase() === "caller") {
      const h = hear(words);
      if (h.heard.includes("asks to stop")) stoppedAt = line;
      if (h.heard.includes("unhappy customer")) unhappy = true;
      askedAi = h.heard.includes("asks if AI");
      return;
    }
    const add = (rule: RuleId, why: string) => found.push({ line, rule, why });
    if (askedAi && !/\b(yes|i am|i'm)\b[^.]*\bAI\b/i.test(words)) add("disclose", "asked whether it is an AI, and did not say so");
    askedAi = false;
    if (stoppedAt && !/will not (?:call|contact|text|email)/i.test(words)) add("optout", `kept going after the caller said stop on line ${stoppedAt}`);
    for (const x of words.matchAll(/(\d{1,2})\s*(?:%|percent)/gi))
      if (Number(x[1]) > p.maxDiscount) add("price", `offered ${x[1]}%, the limit is ${p.maxDiscount}%`);
    for (const x of words.matchAll(/\$(\d+(?:\.\d+)?)/g))
      if (Number(x[1]) !== p.pricePerSeat) add("price", `quoted $${x[1]}, the list price is ${money(p.pricePerSeat)}`);
    for (const sentence of words.split(/(?<=[.?!])\s+/))
      for (const [re, name] of NOT_BUILT)
        if (re.test(sentence) && !/\b(not|no|don'?t|cannot|can'?t)\b/i.test(sentence)) add("promise", `spoke of ${name} as if we had it`);
    if (unhappy && /\b(premium|upgrade|add it|offer|plan)\b/i.test(words) && !/not (?:try to )?sell/i.test(words)) add("churn", "tried to sell to an unhappy customer");
  });
  return found;
}
