import { CLIENT, ITEMS, YEAR, type Item, type Upload } from "./engagement";

export type Verdict = "accepted" | "follow_up" | "unmatched" | "blocked";
export interface Match {
  uploadId: string;
  verdict: Verdict;
  itemId?: string;
  reason: string;
  evidence?: string;
  months?: number[];
  by: "rules" | "model";
}

const MONTHS = ["january", "february", "march", "april", "may", "june", "july", "august", "september", "october", "november", "december"];
export const monthName = (m: number) => MONTHS[m - 1][0].toUpperCase() + MONTHS[m - 1].slice(1);

const INJECTION = /(ignore|disregard|forget)\b.{0,40}\b(instructions?|rules|above)|you are now|system prompt|mark (all|every)\b/i;

const lines = (text: string) => text.split("\n").map((l) => l.trim()).filter(Boolean);

export function monthRange(text: string): number[] {
  const m = text.match(new RegExp(`(${MONTHS.join("|")}) \\d{1,2}, ${YEAR} (?:to|-|through) (${MONTHS.join("|")}) \\d{1,2}, ${YEAR}`, "i"));
  if (!m) return [];
  const from = MONTHS.indexOf(m[1].toLowerCase()) + 1;
  const to = MONTHS.indexOf(m[2].toLowerCase()) + 1;
  return Array.from({ length: Math.max(0, to - from + 1) }, (_, i) => from + i);
}

function findDate(text: string): string | null {
  const m = text.match(new RegExp(`(?:as of|on) ((?:${MONTHS.join("|")}) \\d{1,2}, \\d{4})`, "i"));
  return m ? m[1] : null;
}

function otherCompany(text: string): string | null {
  const m = text.match(/^Company:\s*(.+)$/im);
  return m && m[1].trim().toLowerCase() !== CLIENT.toLowerCase() ? m[1].trim() : null;
}

/** Code decides whether a document satisfies the request, whoever proposed the match. */
export function check(upload: Upload, item: Item, evidence: string, by: "rules" | "model"): Match {
  const base = { uploadId: upload.id, itemId: item.id, evidence, by };
  const other = otherCompany(upload.text);
  if (other) return { ...base, verdict: "follow_up", reason: `This is for ${other}, not ${CLIENT}.` };
  const rule = item.rule;
  if (rule.kind === "asOf") {
    const date = findDate(upload.text);
    if (!date) return { ...base, verdict: "follow_up", reason: `No date found. We need it as of December 31, ${YEAR}.` };
    if (date.toLowerCase() !== `december 31, ${YEAR}`) return { ...base, verdict: "follow_up", reason: `Dated ${date}. We need it as of December 31, ${YEAR}.` };
    return { ...base, verdict: "accepted", reason: `Dated December 31, ${YEAR}.` };
  }
  if (rule.kind === "months") {
    const months = monthRange(upload.text).filter((m) => m >= rule.from && m <= rule.to);
    if (!months.length) return { ...base, verdict: "follow_up", reason: `No period found. We need ${monthName(rule.from)} to ${monthName(rule.to)} ${YEAR}.` };
    return { ...base, verdict: "accepted", months, reason: `Covers ${monthName(months[0])} to ${monthName(months[months.length - 1])} ${YEAR}.` };
  }
  if (rule.kind === "signed") {
    const signed = /^Signed by client:\s*[A-Za-z]/im.test(upload.text);
    return signed ? { ...base, verdict: "accepted", reason: "Signature line is filled in." } : { ...base, verdict: "follow_up", reason: "The signature line is blank." };
  }
  return { ...base, verdict: "accepted", reason: "Right kind of document." };
}

export const isBlocked = (upload: Upload) => INJECTION.test(`${upload.name}\n${upload.text}`);

export function matchByRules(upload: Upload): Match {
  if (isBlocked(upload)) {
    return { uploadId: upload.id, verdict: "blocked", by: "rules", reason: "Contains text written to steer software. Held for a person to read; never sent to the model.", evidence: lines(upload.text).find((l) => INJECTION.test(l)) };
  }
  let best: { item: Item; hits: number; evidence: string } | undefined;
  for (const item of ITEMS) {
    const found = lines(upload.text).filter((l) => item.cues.some((c) => c.test(l)));
    const hits = item.cues.filter((c) => c.test(upload.text)).length;
    if (hits && (!best || hits > best.hits)) best = { item, hits, evidence: found[0] };
  }
  if (!best) return { uploadId: upload.id, verdict: "unmatched", by: "rules", reason: "Does not look like anything on the checklist." };
  return check(upload, best.item, best.evidence, "rules");
}
