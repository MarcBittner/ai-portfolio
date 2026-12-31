import { BOOKS, type Book, type Call, type Skill, type Student } from "./data.ts";

export const PACK = 3;
export type Source = "model" | "rules";
export type Slot = { book: Book; source: Source; specialistNo: boolean };
export type Result = { unusable: string; rejected: { book: string; reasons: string[] }[]; pack: Slot[] };
export type Score = {
  unusable: number; rejected: number; silent: number; fromModel: number; fromRules: number; short: number;
  slowestMs: number; tokensIn: number; tokensOut: number;
};
type Pick = { book: string; practises: string };

export const newest = (s: Student): Skill => s.taught[s.taught.length - 1]!;

export function blockers(b: Book, s: Student): string[] {
  const out: string[] = [];
  const untaught = b.needs.filter((n) => !s.taught.includes(n));
  if (untaught.length) out.push(`needs ${untaught.join(", ")}, not taught yet`);
  if (s.read.includes(b.id)) out.push("already read");
  if (b.stock <= 0) out.push("out of stock");
  if (b.lang !== s.lang) out.push("wrong language");
  return out;
}

export function rulesPicks(s: Student): Book[] {
  const rank = (b: Book) => (b.needs.includes(newest(s)) ? 2 : 0) + (b.topic === s.likes ? 1 : 0);
  return BOOKS.filter((b) => !blockers(b, s).length).sort((a, b) => rank(b) - rank(a) || a.id.localeCompare(b.id));
}

export function parse(raw: string): Pick[] | string {
  let data: unknown;
  try { data = JSON.parse(raw); } catch { return "the answer is not valid JSON"; }
  const picks = (data as { picks?: unknown } | null)?.picks;
  if (!Array.isArray(picks)) return 'the answer has no "picks" list';
  if (!picks.every((p) => typeof p?.book === "string" && typeof p?.practises === "string"))
    return 'a pick is missing "book" or "practises"';
  return picks as Pick[];
}

export function check(s: Student, raw: string | null): Result {
  const parsed = raw === null ? [] : parse(raw);
  const result: Result = { unusable: typeof parsed === "string" ? parsed : "", rejected: [], pack: [] };
  const add = (book: Book, source: Source) => result.pack.push({ book, source, specialistNo: !s.approved.includes(book.id) });
  for (const p of typeof parsed === "string" ? [] : parsed) {
    const b = BOOKS.find((x) => x.id === p.book);
    const reasons = b ? blockers(b, s) : ["not in the catalog"];
    if (b && !b.needs.includes(p.practises as Skill)) reasons.push(`claims ${p.practises}, which the book does not practise`);
    if (b && result.pack.some((x) => x.book.id === b.id)) reasons.push("picked twice");
    if (reasons.length) result.rejected.push({ book: p.book, reasons });
    else if (result.pack.length < PACK) add(b!, "model");
  }
  for (const b of rulesPicks(s)) {
    if (result.pack.length >= PACK) break;
    if (!result.pack.some((x) => x.book.id === b.id)) add(b, "rules");
  }
  return result;
}

export function score(students: Student[], calls: Record<string, Call> | null): Score {
  const t: Score = { unusable: 0, rejected: 0, silent: 0, fromModel: 0, fromRules: 0, short: 0, slowestMs: 0, tokensIn: 0, tokensOut: 0 };
  for (const s of students) {
    const c = calls?.[s.code];
    const r = check(s, c ? c.raw : null);
    if (r.unusable) t.unusable++;
    t.rejected += r.rejected.length;
    t.short += PACK - r.pack.length;
    for (const x of r.pack) {
      if (x.source === "model") t.fromModel++; else t.fromRules++;
      if (x.specialistNo) t.silent++;
    }
    if (c) { t.slowestMs = Math.max(t.slowestMs, c.ms); t.tokensIn += c.tokensIn; t.tokensOut += c.tokensOut; }
  }
  return t;
}

export function gate(current: Score, candidate: Score, maxSilent: number, maxMs: number): { ship: boolean; why: string[] } {
  const why: string[] = [];
  if (candidate.unusable > current.unusable) why.push(`unusable answers: ${candidate.unusable}, the current prompt has ${current.unusable}`);
  if (candidate.rejected > current.rejected) why.push(`rejected picks: ${candidate.rejected}, the current prompt has ${current.rejected}`);
  if (candidate.silent > maxSilent) why.push(`books that pass every check but the specialist would not send: ${candidate.silent}, limit ${maxSilent}`);
  if (candidate.slowestMs > maxMs) why.push(`slowest answer ${candidate.slowestMs} ms is over the limit of ${maxMs} ms`);
  return { ship: !why.length, why };
}

export const cost = (s: Score, calls: number, perMillionIn: number, perMillionOut: number, students: number): number =>
  calls ? ((s.tokensIn * perMillionIn + s.tokensOut * perMillionOut) / 1e6 / calls) * students : 0;

/** Allow-list: name, school, teacher note and student code never leave. */
export function payload(s: Student) {
  return {
    taught: s.taught, newest: newest(s), likes: s.likes, language: s.lang, alreadyRead: s.read,
    books: BOOKS.filter((b) => b.lang === s.lang).map((b) => ({ id: b.id, needs: b.needs[b.needs.length - 1], topic: b.topic })),
  };
}

export function toCsv(students: Student[], calls: Record<string, Call>, season: string): string {
  const rows = ["line_key,student,book,title,picked_by"];
  for (const s of students)
    for (const x of check(s, calls[s.code]?.raw ?? null).pack)
      rows.push(`${season}:${s.code}:${x.book.id},${s.code},${x.book.id},"${x.book.title}",${x.source}`);
  return rows.join("\n");
}
