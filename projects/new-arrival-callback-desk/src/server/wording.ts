import { firstName, sayDay, type Client, type Piece } from "./turns";

/** Everything a text may state. Nothing else is known to the store, so nothing else may be promised. */
export interface Facts {
  purpose: "OFFER" | "UPDATE" | "SORRY";
  client: Client; piece: Piece; onHand: number; store: string; asked: boolean;
  now: Date; until: Date; arrives: Date | null; catalogue: Piece[];
}
export interface Flag { quote: string; problem: string }
export interface Draft { text: string; writer: string; note: string }

export const MAX_LENGTH = 320;
const dollars = (cents: number) => `$${cents / 100}`;
const longDays = ["Sunday", "Monday", "Tuesday", "Wednesday", "Thursday", "Friday", "Saturday"];
const longDay = (d: Date) => longDays[d.getUTCDay()] ?? "";
const months = ["jan", "feb", "mar", "apr", "may", "jun", "jul", "aug", "sep", "oct", "nov", "dec"];
const words: Record<string, number> = { one: 1, two: 2, three: 3, four: 4, five: 5 };
const sizeWords: Record<string, string> = { small: "S", medium: "M", large: "L" };

export function houseText(f: Facts): string {
  const name = firstName(f.client.name);
  const piece = `${f.piece.name} in size ${f.piece.size}`;
  if (f.purpose === "UPDATE") return `Hi ${name}, a change of plan: your ${piece} is here from ${longDay(f.arrives ?? f.until)}. It stays on hold for you until ${longDay(f.until)}. Is that all right?`;
  if (f.purpose === "SORRY") return `Hi ${name}, I am sorry. The ${piece} I told you about has been sold, and we have no other one here. That was our mistake. I will text you if one comes in.`;
  return `Hi ${name}, the ${f.piece.name} ${f.asked ? "you asked about" : "is a new arrival I thought of you for, and it"} is here at ${f.store} in size ${f.piece.size}, ${dollars(f.piece.priceCents)}. I can hold one for you until ${longDay(f.until)}. Shall I?`;
}

/** Finds statements the facts do not support. Runs on the model's text and on whatever a person types. */
export function check(text: string, f: Facts): Flag[] {
  const flags: Flag[] = [];
  const flag = (quote: string, problem: string) => { if (!flags.some((x) => x.quote === quote && x.problem === problem)) flags.push({ quote, problem }); };
  const all = (rx: RegExp) => [...text.matchAll(rx)];
  const body = text.trim();
  if (!body) return [{ quote: "", problem: "The text is empty." }];
  if (body.length > MAX_LENGTH) flag(`${body.length} characters`, `Keep it under ${MAX_LENGTH} characters.`);

  // The right greeting is taken out first: a client called Linden or Sun is neither a coat nor a day.
  const name = firstName(f.client.name);
  const greeting = /^(?:hi|hello|hey|dear|good (?:morning|afternoon|evening))[\s,]+/i.exec(body)?.[0] ?? "";
  const greeted = greeting !== "" && body.slice(greeting.length).toLowerCase().startsWith(name.toLowerCase()) && !/^[\p{L}\d]/u.test(body.slice(greeting.length + name.length));
  if (greeted) text = body.slice(greeting.length + name.length);
  const hello = greeted ? undefined : /^(?:hi|hello|hey|dear|good (?:morning|afternoon|evening))[\s,]+([\p{L}'-]+)/iu.exec(body)?.[1];
  if (hello && hello.toLowerCase() !== name.toLowerCase()) flag(hello, `This goes to ${name}.`);

  for (const m of all(/(?:\$|\b(?:usd|dollars)\s?)\s?(\d[\d,]*(?:\.\d{1,2})?)|\b(\d[\d,]*(?:\.\d{1,2})?)\s?(?:dollars|usd|bucks)\b/gi))
    if (Math.round(Number((m[1] ?? m[2] ?? "").replace(/,/g, "")) * 100) !== f.piece.priceCents) flag(m[0].trim(), `The price is ${dollars(f.piece.priceCents)}.`);
  for (const m of all(/\d+\s?(?:%|percent)(?:\s+off)?|\b(?:half price|half off|discount(?:ed)?|promo(?:tion)?|on sale|sale price|complimentary|gift with|free (?:shipping|gift|delivery|alterations))\b/gi))
    flag(m[0], "No offer is on file for this piece.");

  for (const m of all(/\bsize\s+(xxs|xs|xxl|xl|s|m|l|\d{1,2})\b|\bin (?:a |an )?(small|medium|large)\b/gi)) {
    const said = (m[1] ?? sizeWords[(m[2] ?? "").toLowerCase()] ?? "").toUpperCase();
    if (said !== f.piece.size.toUpperCase()) flag(m[0], `The piece is a size ${f.piece.size}.`);
  }
  for (const other of new Set(f.catalogue.map((p) => p.name)))
    for (const part of [other, other.split(" ")[0] ?? other])
      if (other !== f.piece.name && new RegExp(`\\b${part}\\b`, "i").test(text)) { flag(part, `This text is about the ${f.piece.name}.`); break; }

  for (const m of all(/\b(?:only|just)\s+(one|two|three|four|five|\d+)\s+(?:left|in|of|remaining)\b|\b(one|two|three|four|five|\d+)\s+(?:left|remaining)\b|\b(?:our |the |my )?(?:very )?last (?:one|piece|pair)\b/gi)) {
    const said = (m[1] ?? m[2] ?? "one").toLowerCase();
    if ((words[said] ?? Number(said)) !== f.onHand) flag(m[0], f.onHand === 1 ? "There is 1 in the store." : `There are ${f.onHand} in the store.`);
  }

  const allowed = [f.until, f.arrives].filter((d): d is Date => d !== null && f.purpose !== "SORRY");
  for (const m of all(/\b(mon|tues?|wed(?:nes)?|thu(?:rs)?|fri|sat(?:ur)?|sun)(?:day)?s?\b/gi)) {
    if (/^(sat|sun|wed)$/i.test(m[0]) && !/^[A-Z]/.test(m[0])) continue; // "sat", "sun" and "wed" are words too
    if (!allowed.some((d) => longDay(d).toLowerCase().startsWith((m[1] ?? "").slice(0, 3).toLowerCase())))
      flag(m[0], allowed.length ? `The hold ends ${sayDay(f.until)}${f.arrives ? ` and the piece arrives ${sayDay(f.arrives)}` : ""}.` : "Nothing is planned for a day.");
  }
  const same = (d: Date, month: string, date: string) => months.indexOf(month.slice(0, 3).toLowerCase()) === d.getUTCMonth() && Number(date) === d.getUTCDate();
  const planned = allowed.length ? `The hold ends ${sayDay(f.until)}.` : "Nothing is planned for a day.";
  for (const m of all(/\b(\d{1,2})(?:st|nd|rd|th)?\s+(?:of\s+)?(jan|feb|mar|apr|may|jun|jul|aug|sep|oct|nov|dec)[a-z]*\b|\b(jan|feb|mar|apr|may|jun|jul|aug|sep|oct|nov|dec)[a-z]*\s+(\d{1,2})(?:st|nd|rd|th)?\b/gi))
    if (!allowed.some((d) => same(d, m[2] ?? m[3] ?? "", m[1] ?? m[4] ?? ""))) flag(m[0], planned);
  for (const m of all(/\btomorrow\b/gi)) {
    const next = new Date(f.now.getTime() + 86_400_000);
    if (!allowed.some((d) => sayDay(d) === sayDay(next))) flag(m[0], planned);
  }
  for (const m of all(/\b(?:(?:next|all) (?:week|month)|(?:this|next|the) weekend|(?:until|till) (?:today|tonight))\b/gi)) flag(m[0], planned);
  if (f.purpose === "SORRY") for (const m of all(/\b(?:on hold|hold(?:ing)? (?:one|it)|reserved?|set (?:one|it) aside)\b/gi)) flag(m[0], "There is no piece to hold.");
  for (const m of all(/\b(?:saw|noticed|see) (?:that )?you(?:'ve|’ve| have|'re|’re| were| are)?\s*(?:been )?(?:looking|browsing|viewed|viewing|looked|clicked|searching|searched)\b/gi))
    flag(m[0], "Do not tell a client that they were watched.");
  return flags;
}

const SYSTEM = "You write one short text message from a sales associate to a client of a clothing store. Warm, plain, no emoji, under 45 words. "
  + "Use only the facts given. Do not add offers, discounts, stock counts, other pieces, other days or anything the client did. Answer with the message only.";

export type Model = (system: string, prompt: string) => Promise<{ text: string; label: string }>;

export function gateway(url = process.env.LLM_GATEWAY_URL): Model | null {
  if (!url) return null;
  return async (system, prompt) => {
    const response = await fetch(`${url.replace(/\/$/, "")}/v1/chat/completions`, {
      method: "POST",
      headers: { "Content-Type": "application/json", ...(process.env.LLM_API_KEY ? { Authorization: `Bearer ${process.env.LLM_API_KEY}` } : {}) },
      body: JSON.stringify({ model: process.env.LLM_MODEL ?? "default", max_tokens: 200, messages: [{ role: "system", content: system }, { role: "user", content: prompt }] }),
      signal: AbortSignal.timeout(20_000),
    });
    if (!response.ok) throw new Error(`model answered ${response.status}`);
    const data = await response.json() as { x_tier?: string; x_label?: string; model?: string; choices?: { message?: { content?: string } }[] };
    const text = data.choices?.[0]?.message?.content?.trim();
    if (!text || data.x_tier === "offline") throw new Error("no text");
    return { text: text.replace(/^"([\s\S]*)"$/, "$1"), label: data.x_label ?? data.model ?? "the model" };
  };
}

export async function write(f: Facts, model: Model | null): Promise<Draft> {
  const house = houseText(f);
  if (!model) return { text: house, writer: "House wording", note: "No AI model is connected, so this is the store's standard text." };
  const goal = { OFFER: "Offer to hold the piece and ask if they want that.", UPDATE: "Say the piece arrives later than planned, on the arrival day, and ask if that is all right.", SORRY: "Apologise: the promised piece was sold and there is no other. Offer nothing." }[f.purpose];
  const prompt = [`Client first name: ${firstName(f.client.name)}`, `Piece: ${f.piece.name}, size ${f.piece.size}, ${dollars(f.piece.priceCents)}`, `Store: ${f.store}`,
    f.purpose === "OFFER" && f.asked && "The client asked for this piece.",
    f.purpose !== "SORRY" && `On hold until: ${longDay(f.until)}`, f.arrives && `Arrival day: ${longDay(f.arrives)}`, `Goal: ${goal}`].filter(Boolean).join("\n");
  try {
    const { text, label } = await model(SYSTEM, prompt);
    const flags = check(text, f);
    if (flags.length === 0 && missing(text, f).length === 0) return { text, writer: `Written by AI (${label})`, note: "Price, size, days, stock and offers were checked against the store's facts." };
    const why = flags[0] ? `it said "${flags[0].quote}". ${flags[0].problem}` : `it left out ${missing(text, f).join(" and ")}.`;
    return { text: house, writer: "House wording", note: `The AI text was thrown away: ${why}` };
  } catch {
    return { text: house, writer: "House wording", note: "The AI model did not answer, so this is the store's standard text." };
  }
}

/** A model text also has to say what it is for. */
function missing(text: string, f: Facts): string[] {
  const has = (s: string) => text.toLowerCase().includes(s.toLowerCase());
  return [
    !has(f.piece.name.split(" ").at(-1) ?? "") && "the piece",
    f.purpose === "OFFER" && !has(longDay(f.until)) && "the day the hold ends",
    f.purpose === "UPDATE" && f.arrives !== null && !has(longDay(f.arrives)) && "the day it arrives",
    f.purpose === "SORRY" && !/sorry|apolog/i.test(text) && "the apology",
  ].filter((x): x is string => typeof x === "string");
}
