import { dateOf, showDate } from "./calendar";
import { bestPackage, productAsks, singleMoves, type Ask, type Cause, type DealResult, type Package, type Result, type Verdict } from "./engine";
import { isReady, languageGap } from "./evidence";
import type { Board, Capability, Deal, Move, Skill } from "./types";

export interface Advice {
  pack: Package;
  /** Best total if a signed date that holds today could be broken; null when that is already allowed or time ran out. */
  unprotected: number | null;
  singles: { move: Move; cost: number; net: number }[];
  asks: Ask[];
}

/** Each search stops here, so a board with many choices still gets an answer. */
export const SEARCH_MS = 8000;

export const advise = (board: Board): Advice => {
  const pack = bestPackage(board, SEARCH_MS);
  const free = board.protectSigned ? bestPackage({ ...board, protectSigned: false }, SEARCH_MS) : null;
  return {
    pack,
    unprotected: free?.finished && pack.finished ? free.after : null,
    singles: singleMoves(board, SEARCH_MS).map(({ move, cost, net }) => ({ move, cost, net })),
    asks: productAsks(board),
  };
};

export const usd = (n: number) => `${n < 0 ? "-" : ""}$${Math.abs(Math.round(n)).toLocaleString("en-US")}`;
export const when = (r: Result, day: number | null) => (day === null ? "no date" : showDate(dateOf(r.start, day)));

export const SKILL_NAMES: Record<Skill, string> = { scoping: "Scoping", integration: "Integration", language: "Speech and language", platform: "Platform and security" };
export const CAUSES: Record<Cause, string> = {
  own: "This launch's own steps", pilot: "Pilot on live traffic", capability: "Building what is not ready", other: "Waiting: people on other customers",
  fire: "Waiting: escalation", product: "Waiting: Product team",
};

export const ANSWERS: Record<Verdict, { mark: string; open: string; signed: string }> = {
  safe: { mark: "✓", open: "Yes, promise it", signed: "Holds" },
  tight: { mark: "!", open: "Only if nothing slips", signed: "At risk" },
  late: { mark: "✕", open: "No, offer a later date", signed: "Will miss" },
  blocked: { mark: "⊘", open: "No date possible", signed: "No date possible" },
};

const RU: Record<string, string> = { "channel:voice": "голос", "channel:chat": "чат", "channel:email": "электронная почта", "language:ru": "русский язык",
  "language:kk": "казахский язык", "language:uz": "узбекский язык", "language:az": "азербайджанский язык", "language:hy": "армянский язык",
  "language:ky": "кыргызский язык", "language:en": "английский язык" };

export function itemName(board: Board, item: string): string {
  const [kind, id] = item.split(/:(.*)/);
  if (kind === "language") return board.languages.find((l) => l.id === id)?.name ?? id;
  if (kind === "system") return board.capabilities.find((c) => c.id === `sys-${id}`)?.name ?? id;
  return id;
}

export const dealName = (board: Board, id: string) => board.deals.find((d) => d.id === id)?.name ?? id;

export function describe(board: Board, m: Move): string {
  if (m.kind === "later") return `Move ${itemName(board, m.item)} to a second release for ${dealName(board, m.deal)}`;
  if (m.kind === "decline") return `Decline ${dealName(board, m.deal)}`;
  if (m.kind === "reorder") return `Serve customers in this order: ${m.order.filter((id) => board.deals.some((d) => d.id === id)).map((id) => dealName(board, id)).join(", ")}`;
  const p = board.partners.find((x) => x.id === m.partner);
  return p ? `Book ${p.name} for ${p.weeks} weeks` : "Book a partner";
}

export interface Shift {
  id: string;
  name: string;
  from: string;
  to: string;
  better: boolean;
}

/** Which dates moved between two plans. */
export function shifts(before: Result, after: Result): Shift[] {
  return after.deals.flatMap((d) => {
    const old = before.deals.find((x) => x.id === d.id);
    if (!old || when(before, old.safeDay) === when(after, d.safeDay)) return [];
    return [{ id: d.id, name: d.name, from: when(before, old.safeDay), to: when(after, d.safeDay), better: (d.safeDay ?? 1e9) < (old.safeDay ?? 1e9) }];
  });
}

/** The person most dates wait for, with the launches concerned. */
export function bottleneck(r: Result): { name: string; count: number } | null {
  const top = r.people.reduce<Result["people"][number] | null>((a, p) => (p.decides.length > (a?.decides.length ?? 0) ? p : a), null);
  return top ? { name: top.name, count: top.decides.length } : null;
}

export function readiness(c: Capability): string {
  if (!c.evidence) return isReady(c) ? "Ready" : "Not ready";
  const g = languageGap(c.evidence, c.ownDays ?? 1);
  if (!c.evidence.total) return "Never tested";
  const low = `${(g.lower * 100).toFixed(1)}%`;
  if (g.state === "proven") return `Proven: at least ${low}`;
  return g.state === "below" ? `Below the bar of ${c.evidence.bar}%` : `Not proven: could be as low as ${low}. ${g.moreCalls} more test calls needed`;
}

/** What the reply to a customer may say. Other customers are passed only so the server can refuse a draft that names them. */
export function letterFacts(board: Board, r: Result, d: DealResult, deal: Deal, language: "en" | "ru") {
  const needs = d.missing.map((id) => board.capabilities.find((c) => c.id === id)).filter((c) => c !== undefined);
  return {
    language, customer: d.name, verdict: d.verdict, asked: deal.askedDate,
    date: d.safeDay === null ? null : d.verdict === "safe" ? deal.askedDate : dateOf(r.start, d.safeDay),
    needs: needs.map(({ kind, name, nameRu }) => ({ kind, name, nameRu })),
    later: d.laterItems.map((item) => ({ name: itemName(board, item), nameRu: RU[item], date: d.secondRelease === null ? null : dateOf(r.start, d.secondRelease) })),
    others: [...board.deals.filter((x) => x.id !== d.id).map((x) => x.name), ...board.fires.map((f) => f.customer).filter((c) => c !== d.name)],
  };
}

export function productNote(board: Board, r: Result, asks: Ask[]): string {
  const useful = asks.filter((a) => a.saved > 0 || a.unblocks.length || a.weeksSooner > 0);
  const lines = useful.map((a, i) => {
    const parts = [`${i + 1}. ${a.name}`];
    if (a.saved > 0) parts.push(`   Worth ${usd(a.saved)} in this region if delivered by ${when(r, a.neededBy)}.`);
    if (a.unblocks.length) parts.push(`   Without it we can give no date to: ${a.unblocks.map((id) => dealName(board, id)).join(", ")}.`);
    if (a.helps.length) parts.push(`   Brings forward: ${a.helps.map((id) => dealName(board, id)).join(", ")} (${a.weeksSooner.toFixed(1)} weeks in total).`);
    if (a.saved <= 0) parts.push("   Changes no money on today's plan.");
    return parts.join("\n");
  });
  return `What the region needs from Product, week of ${showDate(r.start)}\n\n${lines.join("\n") || "Nothing: no missing part changes a date today."}`;
}
