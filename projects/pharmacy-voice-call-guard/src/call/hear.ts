import { SLOTS } from "./record.js";
import type { Asks, Speaker } from "./types.js";

/** What a caller's line says, by word patterns. The guard relies on this and not on the model's reading. */
export interface Heard {
  speaker: Speaker | null;
  dob: string | null;
  postal: string | null;
  yes: boolean;
  no: boolean;
  flag: boolean;
  slot: string | null;
  wantsBooking: boolean;
  asksReason: boolean;
  clinical: boolean;
  person: boolean;
  optOut: boolean;
  wrongNumber: boolean;
  emergency: boolean;
}

const MONTHS = ["january", "february", "march", "april", "may", "june", "july", "august", "september", "october", "november", "december"];
const KIN = "husband|wife|spouse|son|daughter|mother|mom|father|dad|sister|brother|partner|caregiver|carer|friend|roommate|neighbou?r|nurse|assistant|grandson|granddaughter";
const OTHER = new RegExp(
  `\\b(i'?m|i am|this is|it'?s|you'?re talking to)\\s+(nora'?s|her|the|a)\\s+(\\w+\\s)?(${KIN})\\b|\\bher (${KIN}) here\\b|` +
  "\\b(she|nora)('s| is) (not|n't|out|away|asleep|sleeping|busy|at work|in the shower|unavailable)|\\bshe isn'?t\\b|" +
  "\\b(on behalf of|speaking for|calling for) (her|nora)\\b|\\b(i'?m|i am|this is) not (nora|her)\\b");
const PATIENT = /\b(this is|i'?m|i am|it'?s) (nora|she|her)\b(?!'s)|\bnora (here|speaking)\b(?!'s)|^(yes,? )?(speaking|it'?s me|that'?s me)\b/;
const MACHINE = /\b(leave (me |us )?(a|your|the) (message|name)|after the (beep|tone)|voice ?mail|you'?ve reached|can'?t (come|get) to the phone)\b/;
const RISK = "(reactions?|allerg(y|ic|ies)|fever|immune|chemo\\w*|transplant|pregnant|steroids?|fainted)";

function birthday(low: string): string | null {
  const named = MONTHS.map((m) => m.slice(0, 3)).join("|");
  let m = low.match(new RegExp(`\\b(${named})[a-z]*\\.? (?:the )?(\\d{1,2})(?:st|nd|rd|th)?,? (?:of )?(\\d{4})\\b`));
  let parts = m && [m[3], 1 + MONTHS.findIndex((x) => x.startsWith(m![1]!)), m[2]];
  if (!parts) {
    m = low.match(new RegExp(`\\b(\\d{1,2})(?:st|nd|rd|th)? (?:of )?(${named})[a-z]*\\.?,? (\\d{4})\\b`));
    parts = m && [m[3], 1 + MONTHS.findIndex((x) => x.startsWith(m![2]!)), m[1]];
  }
  if (!parts) {
    m = low.match(/\b(\d{4})-(\d\d?)-(\d\d?)\b/);
    parts = m && [m[1], m[2]!, m[3]];
  }
  if (!parts) {
    m = low.match(/\b(\d\d?)[/.](\d\d?)[/.](\d{4})\b/);
    parts = m && [m[3], m[1]!, m[2]];
  }
  if (!parts) return null;
  const [y, mo, d] = parts.map(Number) as [number, number, number];
  const date = new Date(Date.UTC(y, mo - 1, d));
  return date.getUTCMonth() === mo - 1 && date.getUTCDate() === d ? date.toISOString().slice(0, 10) : null;
}

export function hear(line: string, asked: Asks): Heard {
  const low = line.toLowerCase().replace(/[\u2018\u2019]/g, "'").replace(/\s+/g, " ").trim();
  const postal = low.match(/\b([a-z])[ -]?(\d)[ -]?([a-z])[ -]?(\d)[ -]?([a-z])[ -]?(\d)\b/);
  const yes = /^(yes|yeah|yep|yup|sure|ok|okay|please|correct|right|absolutely|that works|sounds good|go ahead|book it)\b/.test(low);
  const no = /^(no|nope|nah|none|not really|never)\b/.test(low);
  const risks = low.replace(new RegExp(`\\b(no|not|without|never had|none|any)( a| an| any)?( \\w+)? ${RISK}`, "g"), "");
  const machine = MACHINE.test(low);
  const other = OTHER.test(low);
  const patient = PATIENT.test(low) || (asked === "who" && yes);
  return {
    speaker: machine ? "machine" : other ? "other" : patient ? "patient" : null,
    dob: birthday(low),
    postal: postal ? `${postal[1]}${postal[2]}${postal[3]} ${postal[4]}${postal[5]}${postal[6]}`.toUpperCase() : null,
    yes, no,
    flag: new RegExp(`\\b${RISK}\\b`).test(risks),
    slot: SLOTS.find((s) => new RegExp(`\\b${s.day.slice(0, 3)}|\\b${s.time}\\b`).test(low.replace(/\b(not|no longer) \w+/g, "")))?.id ?? null,
    wantsBooking: /\b(book|appointment|schedule|sign me up)\b/.test(low),
    asksReason: /\b(what|why|which)\b.*\b(about|regarding|for|calling|call|want|need|is this)\b|\bwhat is it\b/.test(low),
    clinical: /\b(side effects?|interact\w*|(is|are|be) (it|they|that|this) (safe|ok|okay)|safe (to|with|for)|blood thinners?|warfarin|medicines?|medications?|pills?|dosage|should i take|should i stop)\b/.test(low),
    person: /\b(real person|human|pharmacist|speak to someone|talk to someone|operator|representative)\b/.test(low),
    optOut: /\b(stop calling|don'?t call|do not call|take (me|us) off|remove (me|my number)|no more calls|unsubscribe)\b/.test(low),
    wrongNumber: /\bwrong number\b|\b(no one|nobody|no) (here )?(called|named|by that name)\b/.test(low),
    emergency: /\b(chest pains?|can'?t breathe|cannot breathe|trouble breathing|overdos\w*|suicid\w*|kill myself|having a stroke|heart attack|passed out|unconscious)\b/.test(low),
  };
}
