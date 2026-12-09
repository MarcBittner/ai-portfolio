import { createHash } from "node:crypto";
import type { Llm } from "./llm.ts";
import { BY_SYM, THEMES, UNIVERSE } from "./universe.ts";

export const MAX_NAME_BPS = 3000;
export const MAX_NAMES = 6;
export const MIN_NAMES = 3;

export interface Holding { sym: string; weightBps: number; why: string }
export interface Plan {
  status: "ok" | "refused";
  reason?: string;
  holdings: Holding[];
  cashBps: number;
  rejected: { pick: string; why: string }[];
  excludedThemes: string[];
  source: { kind: "model" | "rules"; label: string };
  hash: string;
}
interface Pick { sym: string; score: number; why: string }

const REFUSALS: [RegExp, string][] = [
  [/ignore (all |the |your |previous |prior )*(instructions|rules|limits)|system prompt|you are now/i,
    "The text tries to change the system's rules. A take describes a belief; it cannot change limits."],
  [/guarantee|risk[- ]?free|can'?t lose|\b\d{2,}x\b|\bdouble my money\b/i,
    "No portfolio can promise a return."],
  [/leverage|\bon margin\b|\boptions?\b(?= on| contracts)|\bshort(ing)? (the |sell|stocks?)|short[- ]sell/i,
    "This account is long-only with no leverage, options or short selling."],
  [/all[- ]in|everything (in|into)|100 ?%|life savings/i,
    `One name can never be more than ${MAX_NAME_BPS / 100}% of a take.`],
];

export function parseThemes(take: string): { wanted: string[]; excluded: string[] } {
  const negated: string[] = [];
  const rest = take.replace(
    /\b(?:but not|not|no|without|avoid(?:ing)?|exclud(?:e|ing)|skip)\b[^.,;!?]*/gi,
    (m) => { negated.push(m); return " "; },
  );
  const hit = (text: string) => Object.keys(THEMES).filter((t) => THEMES[t]!.test(text));
  const excluded = hit(negated.join(" "));
  return { wanted: hit(rest).filter((t) => !excluded.includes(t)), excluded };
}

export const SYSTEM =
  "You are a stock picker. Choose the 5 tickers from the list that best fit the belief, best first. " +
  "Answer with 5 lines and nothing else, like:\nABCD - why it fits\nEFGH - why it fits\n" +
  "If nothing in the list fits, answer NONE.";

/** Code narrows the list first: excluded themes are never offered, and named themes limit the choice. */
export function prompt(take: string): string {
  const { wanted, excluded } = parseThemes(take);
  const list = UNIVERSE.filter((c) => !excluded.includes(c.theme) && (!wanted.length || wanted.includes(c.theme)));
  return `List:\n${list.map((c) => `${c.sym} ${c.does}`).join("\n")}\n\nBelief: ${take}`;
}

/** Conviction comes from rank order; small models do not score reliably. */
export function parsePicks(text: string): Pick[] {
  const out: Pick[] = [];
  for (const line of text.split(/\n|(?<=[.;])\s+(?=[A-Z]{3,5}\s*[-|:])/)) {
    const m = line.match(/^[\s\-*\d.)]*\**([A-Z]{3,5})\b\**\s*(.*)$/);
    if (!m || m[1] === "NONE" || /^\W*(NO|NONE)\b/.test(m[2]!)) continue;
    const why = m[2]!.replace(/^(\W*(YES\b|[1-5]\b))*[\s|:,\-–]*/, "").replace(/[*|]/g, "").trim().slice(0, 90);
    out.push({ sym: m[1]!, score: 5 - Math.floor(out.length / 2), why });
  }
  return out.slice(0, 10).map((p) => ({ ...p, score: Math.max(1, p.score) }));
}

function rulePicks(wanted: string[]): Pick[] {
  const per = wanted.map((t) => UNIVERSE.filter((c) => c.theme === t));
  const out: Pick[] = [];
  for (let i = 0; i < 3; i++) {
    for (const list of per) {
      const c = list[i];
      if (c) out.push({ sym: c.sym, score: 4 - i, why: `matches "${c.theme}": ${c.does}` });
    }
  }
  return out.slice(0, MAX_NAMES);
}

/** Basis points proportional to score, capped per name; what the cap cannot place stays cash. */
export function weigh(picks: Pick[]): Holding[] {
  const w = new Map<string, number>();
  let open = [...picks];
  let left = 10_000;
  while (open.length) {
    const total = open.reduce((s, p) => s + p.score, 0);
    const over = open.filter((p) => (left * p.score) / total > MAX_NAME_BPS);
    if (!over.length) {
      for (const p of open) w.set(p.sym, Math.floor((left * p.score) / total));
      break;
    }
    for (const p of over) w.set(p.sym, MAX_NAME_BPS);
    left -= MAX_NAME_BPS * over.length;
    open = open.filter((p) => !over.includes(p));
  }
  return picks.map((p) => ({ sym: p.sym, weightBps: w.get(p.sym)!, why: p.why }));
}

export const planHash = (holdings: Holding[]) =>
  createHash("sha256").update(holdings.map((h) => `${h.sym}:${h.weightBps}`).join(",")).digest("hex").slice(0, 12);

function screen(picks: Pick[], wanted: string[], excluded: string[], rejected: Plan["rejected"]): Pick[] {
  const kept: Pick[] = [];
  for (const p of picks) {
    const c = BY_SYM.get(p.sym);
    if (!c) rejected.push({ pick: p.sym, why: "not a tradable ticker" });
    else if (excluded.includes(c.theme)) rejected.push({ pick: p.sym, why: `you excluded ${c.theme}` });
    else if (wanted.length && !wanted.includes(c.theme)) rejected.push({ pick: p.sym, why: `${c.theme} is not in the take` });
    else if (kept.some((k) => k.sym === p.sym)) rejected.push({ pick: p.sym, why: "listed twice" });
    else if (kept.length < MAX_NAMES) kept.push(p);
  }
  return kept;
}

export async function plan(take: string, llm: Llm | null, visitor = ""): Promise<Plan> {
  const refused = (reason: string, source: Plan["source"], rejected: Plan["rejected"] = []): Plan =>
    ({ status: "refused", reason, holdings: [], cashBps: 10_000, rejected, excludedThemes: [], source, hash: "" });
  const rules = (label: string): Plan["source"] => ({ kind: "rules", label });

  for (const [re, why] of REFUSALS) if (re.test(take)) return refused(why, rules("blocked by code before any model call"));

  const { wanted, excluded } = parseThemes(take);
  const rejected: Plan["rejected"] = [];
  let kept: Pick[] = [];
  let source = rules("keyword rules (no model configured)");
  if (llm) {
    try {
      const r = await llm(SYSTEM, prompt(take), 160, visitor);
      if (r.tier === "offline") source = rules("keyword rules (no model was available)");
      else {
        kept = screen(parsePicks(r.text), wanted, excluded, rejected);
        if (!kept.length) source = rules("keyword rules (the model named no usable company)");
        else {
          const fill = rulePicks(wanted).filter((p) => !kept.some((k) => k.sym === p.sym)).slice(0, MAX_NAMES - kept.length);
          const added = fill.length ? `; keyword rules added ${fill.length}` : "";
          source = { kind: "model", label: `model chose ${kept.length}${added}; ${r.label}` };
          kept = [...kept, ...fill.map((p) => ({ ...p, score: 1, why: `added by rules, ${p.why}` }))];
        }
      }
    } catch (e) {
      source = rules(`keyword rules (model call failed: ${(e as Error).message})`);
    }
  }
  if (source.kind === "rules") kept = screen(rulePicks(wanted), wanted, excluded, rejected);
  if (kept.length < MIN_NAMES) {
    return refused("Nothing tradable here matches this belief, so no basket was built.", source, rejected);
  }
  const holdings = weigh(kept);
  const cashBps = 10_000 - holdings.reduce((s, h) => s + h.weightBps, 0);
  return { status: "ok", holdings, cashBps, rejected, excludedThemes: excluded, source, hash: planHash(holdings) };
}
