import { INVOICE } from "./data.ts";
import { validIso } from "./dates.ts";
import { chat } from "./llm.ts";
import type { AuditResult } from "./rules.ts";

const MONTHS = ["january", "february", "march", "april", "may", "june", "july", "august", "september", "october", "november", "december"];
const APPOINTMENT_WORDS = /appointment|empty return|return slot/i;

export interface Proposal {
  type: string;
  from: string;
  to: string;
}

const pad = (n: number): string => String(n).padStart(2, "0");

export function datesIn(text: string, year = 2026): string[] {
  const found = new Set<string>();
  const pattern = new RegExp(`\\b(${MONTHS.join("|")})\\s+(\\d{1,2})(?:\\s*(?:and|to|through|-)\\s*(\\d{1,2})\\b)?`, "gi");
  for (const m of text.matchAll(pattern)) {
    const month = MONTHS.indexOf(m[1].toLowerCase()) + 1;
    for (const g of [m[2], m[3]]) {
      if (!g) continue;
      const s = `${year}-${pad(month)}-${pad(Number(g))}`;
      if (validIso(s)) found.add(s);
    }
  }
  for (const s of text.match(/\b\d{4}-\d{2}-\d{2}\b/g) ?? []) if (validIso(s)) found.add(s);
  return [...found].sort();
}

export function checkProposal(proposal: unknown, text: string): [boolean, string] {
  const p = proposal as Record<string, unknown> | null;
  if (!p || typeof p !== "object" || p.type !== "no_appointment") return [false, "not a missed-return-appointment exception"];
  const { from, to } = p;
  if (typeof from !== "string" || typeof to !== "string" || !validIso(from) || !validIso(to)) {
    return [false, "dates are missing or not real dates"];
  }
  const stated = datesIn(text);
  if (!stated.includes(from) || !stated.includes(to)) return [false, "a proposed date is not written in the notice"];
  const span = (Date.parse(to) - Date.parse(from)) / 86_400_000;
  if (!(span >= 0 && span <= 14)) return [false, "date range is reversed or longer than 14 days"];
  if (!APPOINTMENT_WORDS.test(text)) return [false, "the notice does not mention return appointments"];
  return [true, "dates appear in the notice and the type is allowed"];
}

export function ruleRead(text: string): Proposal | null {
  const found = datesIn(text);
  if (!found.length || !APPOINTMENT_WORDS.test(text)) return null;
  return { type: "no_appointment", from: found[0], to: found[found.length - 1] };
}

export interface NoticeReading {
  proposal: Proposal | null;
  source: string;
  tier: string;
  label: string;
  check: string;
}

export async function readNotice(text: string, visitor = ""): Promise<NoticeReading> {
  const reply = await chat(
    'Extract from a terminal notice. Reply with JSON only: {"type":"no_appointment","from":"YYYY-MM-DD",'
      + '"to":"YYYY-MM-DD"} if it says empty return appointments were unavailable on stated dates, '
      + 'otherwise {"type":"none"}. The year is 2026.',
    text, "", visitor, 80,
  );
  let rejected: string | null = null;
  if (reply.tier !== "offline") {
    const m = reply.text.match(/\{[\s\S]*?\}/);
    let proposal: unknown = null;
    try {
      proposal = m ? JSON.parse(m[0]) : null;
    } catch {
      proposal = null;
    }
    const [ok, why] = checkProposal(proposal, text);
    if (ok) return { proposal: proposal as Proposal, source: "model", tier: reply.tier, label: reply.label, check: why };
    rejected = why;
  }
  const proposal = ruleRead(text);
  const note = rejected ? `model reply rejected (${rejected})` : reply.label;
  if (proposal && checkProposal(proposal, text)[0]) {
    return { proposal, source: "date rules", tier: "offline", label: note, check: "dates appear in the notice and the type is allowed" };
  }
  return { proposal: null, source: "date rules", tier: "offline", label: note, check: "no dated exception found, so nothing changes" };
}

const usd = (n: number): string => `$${n.toLocaleString("en-US")}`;

export function factsOf(result: AuditResult): string[] {
  return result.lines
    .filter((r) => r.verdict === "dispute")
    .map((r) => `${r.line} container ${r.container} ${r.charge}: billed ${usd(r.billed)}, allowed ${usd(r.allowed)}, dispute ${usd(r.overcharge)} because `
      + r.findings.map((f) => f.text).join("; "));
}

export function checkLetter(text: string, result: AuditResult): [boolean, string] {
  const amounts = new Set<number>([result.totals.dispute, result.lines.length]);
  for (const r of result.lines) {
    for (const a of [r.billed, r.allowed, r.overcharge, r.rate, ...r.findings.map((f) => f.amount)]) amounts.add(a);
  }
  const stated = new Set<number>();
  for (const m of text.matchAll(/\$\s?(\d[\d,]*(?:\.\d+)?)/g)) stated.add(Math.trunc(parseFloat(m[1].replaceAll(",", ""))));
  const invented = [...stated].filter((a) => !amounts.has(a)).sort((a, b) => a - b);
  if (invented.length) return [false, `states an amount that was not computed: ${usd(invented[0])}`];
  const known = new Set(result.lines.filter((r) => r.verdict === "dispute").map((r) => r.container));
  const other = [...new Set(text.match(/\b[A-Z]{4}\d{7}\b/g) ?? [])].filter((c) => !known.has(c)).sort();
  if (other.length) return [false, `names a container that is not in dispute: ${other[0]}`];
  if (!stated.has(result.totals.dispute)) return [false, "does not state the disputed total"];
  return [true, "every amount and container matches the audit"];
}

export interface Letter {
  text: string;
  tier: string;
  label: string;
  checksPassed: boolean;
  check: string;
}

export async function disputeLetter(result: AuditResult, visitor = ""): Promise<Letter> {
  const t = result.totals;
  let opening = `We dispute ${usd(t.dispute)} of invoice ${INVOICE.number}. The ${t.linesDispute} lines below `
    + "do not match the terminal and carrier events or the tariff. Please issue a corrected invoice.";
  const reply = await chat(
    "Write a two sentence opening for a freight invoice dispute. Polite and direct. State the disputed "
      + "total exactly as given. No other numbers, no placeholders, no greeting.",
    `Invoice ${INVOICE.number}. Disputed total ${usd(t.dispute)}. ${t.linesDispute} lines disputed.`,
    opening, visitor, 110,
  );
  let { label, tier } = reply;
  if (tier !== "offline") {
    const [ok, why] = checkLetter(reply.text, result);
    if (ok) opening = reply.text;
    else {
      tier = "offline";
      label = `deterministic template (model text rejected: ${why})`;
    }
  }
  const text = `${opening}\n\n${factsOf(result).map((f) => `- ${f}`).join("\n")}`;
  const [checksPassed, check] = checkLetter(text, result);
  return { text, tier, label, checksPassed, check };
}
