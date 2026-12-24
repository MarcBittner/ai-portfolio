export type Use = "page" | "price" | "units" | "bonus" | "ship" | "phone" | "note";
export interface Line {
  text: string;
  uses: Use[];
}
export interface Facts {
  lines: Line[];
  name: string;
  points: string[];
  /** In cents, or null for a waiting list. */
  price: number | null;
  sign: string;
  units: number | null;
  bonus: { count: number; what: string } | null;
  /** "2027-03" */
  ship: string | null;
  wantsPhone: boolean;
}
export type Question = "units" | "ship" | "charge" | "phone";
export interface Decisions {
  units?: number;
  ship?: string;
  charge?: "now" | "ship";
  phone?: "no" | "optional";
}
export interface Settings {
  units: number | null;
  ship: string | null;
  charge: "now" | "ship" | "none";
  phone: "no" | "optional";
}

export const MAX_BRIEF = 1500;
export const SAMPLES = [
  {
    label: "Card deck",
    text: "A card deck for hard conversations.\n60 questions for couples who stopped asking.\n$38, and the first 500 get a signed box.\nShips in March.\nGet their phone numbers too.\nI want it up tonight, before the episode goes out.",
  },
  {
    label: "Art print",
    text: "The studio wall, as a print.\nEvery note from ten years of late nights.\nPrinted on heavy cotton paper.\n$65 each. Only 240.\nShips in May.\nMy team will pack them.",
  },
  {
    label: "Waiting list",
    text: "An app that asks you one good question every night.\nYour answers stay on your phone.\nNo streaks and no badges.\nNo price yet. I just want to know if anyone cares.",
  },
];

const MONTHS = ["january", "february", "march", "april", "may", "june", "july", "august", "september", "october", "november", "december"];
const PRICE = /([$£€])\s?(\d[\d,]*(?:\.\d{1,2})?)|\b(\d[\d,]*(?:\.\d{1,2})?)\s?(dollars|bucks|pounds|quid|euros?)\b/i;
const BONUS = /\bfirst\s+(\d[\d,]*)\s+(?:\w+\s+){0,2}?(?:get|gets|receive|come with|have)\s+(.{3,60}?)(?=[.,;!]|$)/i;
// "Only 240" is stock. "Only 24 candles in a box" describes the product, so a noun after the number rules it out.
const UNITS = /\b(?:(?:we |i |they )?can (?:only )?(?:make|print|do)|only|limited to|capped at|a run of|run of|just)\s+(\d[\d,]*)\s*(?:of them|units?|pieces?|copies|seats?|tickets?|left|made|total|in total)?\s*(?=[.,;!]|$)/i;
const SHIP = /\b(?:ship\w*|deliver\w*|send|arriv\w*|go(?:es)? out|lands?|out)\b/i;
const PHONE = /\bphone numbers?\b|\bmobile numbers?\b|\btheir (?:phone|mobile|cell)s?\b|\bsms\b|\btext them\b|\bwhatsapp\b/i;
const NOTE = /^(?:i |we |my |let'?s |make |ask |please |can you |put |launch |no idea|no price|maybe |think |don'?t |get |need |want |keep |use |tell |call )|\b(?:tonight|tomorrow|asap|before the (?:episode|show)|my team|this weekend)\b/i;

const number = (s: string): number => Number(s.replace(/,/g, ""));
const month = (y: number, m: number): string => `${y + Math.floor(m / 12)}-${String((m % 12) + 1).padStart(2, "0")}`;

function shipMonth(text: string, today: Date): string | null {
  if (!SHIP.test(text)) return null;
  const named = new RegExp(`\\b(${MONTHS.join("|")})\\b(?:\\s+(20\\d\\d))?`, "i").exec(text);
  if (named) {
    const m = MONTHS.indexOf(named[1]!.toLowerCase());
    const y = named[2] ? Number(named[2]) : today.getUTCFullYear() + (m < today.getUTCMonth() ? 1 : 0);
    return month(y, m);
  }
  const span = /\bin (?:about )?(\d{1,2}) (week|month)s?\b/i.exec(text);
  if (!span) return null;
  const then = new Date(today);
  if (span[2]!.toLowerCase() === "week") then.setUTCDate(then.getUTCDate() + 7 * Number(span[1]));
  else then.setUTCMonth(then.getUTCMonth() + Number(span[1]), 1);
  return month(then.getUTCFullYear(), then.getUTCMonth());
}

function price(text: string): { cents: number; sign: string } | null {
  const m = PRICE.exec(text);
  if (!m) return null;
  const cents = Math.round(number(m[2] ?? m[3]!) * 100);
  const word = (m[4] ?? "").toLowerCase();
  const sign = m[1] ?? (word.startsWith("eur") ? "€" : /pounds|quid/.test(word) ? "£" : "$");
  return cents > 0 && cents <= 1_000_000 ? { cents, sign } : null;
}

export const isPast = (ship: string, today: Date): boolean => ship < today.toISOString().slice(0, 7);

const cut = (s: string, n: number): string => (s.length <= n ? s : `${s.slice(0, n - 1).replace(/\s+\S*$/, "")}…`);

export function sentences(text: string): string[] {
  return text
    .slice(0, MAX_BRIEF)
    .split(/\n+|(?<=[.!?])\s+(?=\S)/)
    .map((s) => s.replace(/^[\s\-*•]+/, "").trim())
    .filter(Boolean)
    .slice(0, 40);
}

/** Reads a founder's brief by fixed rules. A sentence with a fact in it, or an instruction, stays off the page. */
export function readBrief(text: string, today: Date): Facts {
  const f: Facts = { lines: [], name: "", points: [], price: null, sign: "$", units: null, bonus: null, ship: null, wantsPhone: false };
  for (const s of sentences(text)) {
    const uses: Use[] = [];
    const p = price(s);
    if (p && f.price === null) {
      f.price = p.cents;
      f.sign = p.sign;
      uses.push("price");
    }
    const b = BONUS.exec(s);
    if (b && !f.bonus && number(b[1]!) > 0) {
      f.bonus = { count: number(b[1]!), what: b[2]!.trim() };
      uses.push("bonus");
    }
    const u = UNITS.exec(s);
    if (u && f.units === null && number(u[1]!) > 0 && number(u[1]!) <= 1_000_000) {
      f.units = number(u[1]!);
      uses.push("units");
    }
    const m = shipMonth(s, today);
    if (m && isPast(m, today)) uses.push("note");
    else if (m && !f.ship) {
      f.ship = m;
      uses.push("ship");
    }
    if (PHONE.test(s)) {
      f.wantsPhone = true;
      uses.push("phone");
    }
    if (!uses.length) uses.push(NOTE.test(s) ? "note" : "page");
    f.lines.push({ text: s, uses });
  }
  const page = f.lines.filter((l) => l.uses.includes("page")).map((l) => l.text);
  f.name = cut((page[0] ?? "").replace(/[.!]+$/, ""), 80);
  f.points = page.slice(1, 5).map((x) => cut(x, 160));
  return f;
}

export function openQuestions(f: Facts, d: Decisions): Question[] {
  const out: Question[] = [];
  if (f.price !== null) {
    if (f.units === null && !d.units) out.push("units");
    if (!f.ship && !d.ship) out.push("ship");
    if (!d.charge) out.push("charge");
  }
  if (f.wantsPhone && !d.phone) out.push("phone");
  return out;
}

export function settle(f: Facts, d: Decisions): Settings {
  const sells = f.price !== null;
  return {
    units: sells ? (f.units ?? d.units ?? null) : null,
    ship: f.ship ?? d.ship ?? null,
    charge: sells ? (d.charge ?? "ship") : "none",
    phone: f.wantsPhone ? (d.phone ?? "no") : "no",
  };
}

/** The usual online card fee, 2.9% and 30 cents. Card processors keep it when the money goes back. */
export const fee = (cents: number): number => Math.round(cents * 0.029 + 30);
export const feesLost = (cents: number, orders: number, charge: Settings["charge"]): number => (charge === "now" ? fee(cents) * orders : 0);

export const cash = (cents: number, sign = "$"): string =>
  sign + (cents / 100).toLocaleString("en-US", { minimumFractionDigits: cents % 100 ? 2 : 0, maximumFractionDigits: 2 });
export function monthName(ship: string): string {
  const [y, m] = ship.split("-");
  const name = MONTHS[Number(m) - 1] ?? "";
  return `${name.charAt(0).toUpperCase()}${name.slice(1)} ${y}`;
}
