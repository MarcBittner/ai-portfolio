import { createHmac } from "node:crypto";
import type { RawRow } from "./gen";

export type Detector = "ssn" | "email" | "phone" | "dob" | "address" | "name" | "cue_name";
export const ALL_DETECTORS: Detector[] = ["ssn", "email", "phone", "dob", "address", "name", "cue_name"];

const RE: Record<Detector, RegExp> = {
  ssn: /\b\d{3}-\d{2}-\d{4}\b/g,
  email: /\b[\w.+-]+@[\w-]+\.[\w.-]+\b/g,
  phone: /(?:\+1[ .-]?)?\(?\b\d{3}\)?[ .-]\d{3}[ .-]\d{4}\b/g,
  dob: /\b(?:19|20)\d{2}-\d{2}-\d{2}\b/g,
  address: /\b\d{2,5} [A-Z][a-z]+ (?:Ave|St|Rd|Dr|Ct|Blvd)\b,?(?: \d{5})?/g,
  name: /\b(?:Maria|James|Priya|Chen|Olivia|Mateo|Fatima|Noah|Aisha|Lucas|Hannah|Diego|Grace|Omar|Sofia|Ethan) (?:Alvarez|Brooks|Chaudhry|Dubois|Eriksen|Fofana|Garcia|Haddad|Ivanov|Jensen|Kowalski|Lindqvist|Moreau|Nakamura|Okafor|Petrov)\b/g,
  cue_name: /\b(?:Spoke with|Per|Contact|Called by|Asked for) ([A-Z][a-z]{1,12})\b/g,
};

export type Scrubber = { key: string; enabled: Set<Detector> };

const tok = (key: string, kind: string, v: string) =>
  `[${kind.toUpperCase()}_${createHmac("sha256", key).update(`${kind}:${v}`).digest("hex").slice(0, 8)}]`;

export function scrubText(text: string, s: Scrubber, hits?: Record<string, number>): string {
  let out = text;
  for (const d of ALL_DETECTORS) {
    if (!s.enabled.has(d)) continue;
    if (d === "cue_name") {
      out = out.replace(RE.cue_name, (m, g: string) => {
        if (hits) hits[d] = (hits[d] ?? 0) + 1;
        return m.slice(0, m.length - g.length) + tok(s.key, "name", g);
      });
      continue;
    }
    out = out.replace(RE[d], (m) => {
      if (hits) hits[d] = (hits[d] ?? 0) + 1;
      return tok(s.key, d === "name" ? "name" : d, m);
    });
  }
  return out;
}

export type CleanRow = {
  record_id: string;
  subject: string;
  dob_year: number;
  zip3: string;
  category: string;
  amount: number;
  note: string;
};

export const dobValid = (s: string) => {
  const m = /^(\d{4})-(\d{2})-(\d{2})$/.exec(s);
  if (!m) return false;
  const d = new Date(Date.UTC(+m[1], +m[2] - 1, +m[3]));
  return d.getUTCFullYear() === +m[1] && d.getUTCMonth() === +m[2] - 1 && d.getUTCDate() === +m[3];
};

export function scrubRow(r: RawRow, s: Scrubber, hits: Record<string, number>): CleanRow {
  return {
    record_id: r.record_id as string,
    subject: tok(s.key, "subject", r.email),
    dob_year: Number(r.dob.slice(0, 4)),
    zip3: r.zip.slice(0, 3),
    category: r.category,
    amount: r.amount,
    note: scrubText(r.note, s, hits),
  };
}

export function leaks(clean: CleanRow, raw: RawRow): string[] {
  const t = raw.truth;
  const found: string[] = [];
  const blob = clean.note + clean.subject;
  const phoneDigits = t.phone.replace(/\D/g, "").slice(-10);
  if (blob.includes(t.ssn)) found.push("ssn");
  if (blob.includes(t.email)) found.push("email");
  if (blob.includes(t.name)) found.push("name");
  if (new RegExp(`\\b${t.nick}\\b`).test(blob) && raw.note.includes(t.nick)) found.push("nickname");
  if (blob.includes(t.dob)) found.push("dob");
  if (blob.replace(/\D/g, "").includes(phoneDigits)) found.push("phone");
  return found;
}
