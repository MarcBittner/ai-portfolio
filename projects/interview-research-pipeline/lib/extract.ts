import { INVENTED_CLAIM, type Doc, type TopicId } from "./corpus";

export interface Claim {
  docId: string;
  topic: TopicId;
  value: string;
  quote: string;
  start: number;
  end: number;
}

const NUM: Record<string, string> = { three: "3", four: "4", five: "5", six: "6" };
const DESIGN = ["queue", "idempotency", "retries", "caching", "multi-tenant", "backpressure"];
const THEMES = ["ownership", "ambiguity", "conflict"];

export function sentences(text: string): { s: string; start: number }[] {
  const out: { s: string; start: number }[] = [];
  const re = /[^.!?]+[.!?]*/g;
  let m: RegExpExecArray | null;
  while ((m = re.exec(text))) {
    const lead = m[0].length - m[0].trimStart().length;
    const s = m[0].trim();
    if (s) out.push({ s, start: m.index + lead });
  }
  return out;
}

/** Rule-based stand-in for the extraction model. */
export function extractFrom(doc: Doc, topic: TopicId): Claim[] {
  const claims: Claim[] = [];
  for (const { s, start } of sentences(doc.text)) {
    const add = (value: string) => claims.push({ docId: doc.id, topic, value, quote: s, start, end: start + s.length });
    if (topic === "rounds") {
      const m = s.match(/\b(three|four|five|six|\d)\s+rounds?\b/i);
      if (m) add(NUM[m[1].toLowerCase()] ?? m[1]);
    } else if (topic === "coding") {
      const m = s.match(/(\d+)-minute (?:live coding|coding|pairing)/i);
      if (m) add(`${m[1]} min`);
    } else if (topic === "design" && /system design/i.test(s)) {
      for (const k of DESIGN) if (s.toLowerCase().includes(k)) add(k);
    } else if (topic === "behavioral" && /behavioral/i.test(s)) {
      for (const k of THEMES) if (s.toLowerCase().includes(k)) add(k);
    } else if (topic === "comp") {
      const m = s.match(/base[^.$]*\$(\d{3})k/i);
      if (m) add(`$${m[1]}k base`);
    } else if (topic === "timeline" && /took|process|offer|decide|move/i.test(s)) {
      const m = s.match(/(\d+) weeks?/i);
      if (m) add(`${m[1]} weeks`);
    }
  }
  if (doc.id === INVENTED_CLAIM.docId && topic === INVENTED_CLAIM.topic)
    claims.push({ docId: doc.id, topic, value: INVENTED_CLAIM.value, quote: INVENTED_CLAIM.quote, start: 0, end: INVENTED_CLAIM.quote.length });
  return claims;
}
