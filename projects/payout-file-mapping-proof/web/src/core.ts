export interface Reading {
  columns: Record<string, string>; decimal: string; date_order: string; unit: string; sign: string; fee: string; rows: string; repeats: string;
  types: Record<string, string>; statuses: Record<string, string>; confirmed: boolean;
}
export interface SourceFile { name: string; text: string; advice: string }
export interface Load extends SourceFile { reading: Reading }
export interface Total { day: string; currency: string; file: string; advice: string | null; gap: string | null; hints: string[] }
export interface Balance { merchant: string; currency: string; rows: number; total: string }
export interface Check {
  state: "unread" | "off" | "ask" | "ready"; lacking?: boolean; problems: string[]; more_problems: number; totals: Total[]; closed: number; rows: number;
  left_out: { line: number; id: string; amount: string; currency: string; why: string }[]; changes: string[]; balances: Balance[]; says: string[];
}
export interface Found { reading: Reading; says: string[] }
export interface Search {
  tried: number; found: Found[]; closest: (Found & { closed: number; of: number }) | null; question: string;
  differ: { line: number; id: string; reference: string; day: string; type: string; status: string; currency: string; counts: (string | null)[]; why?: string[] }[];
}
export interface Receipt { posted: number; already: number; left_out: number; balances: Balance[] }
export interface Opened { reading: Reading; by: string; note: string; refused: string[]; header: string[]; sample: string[][]; rows: number }

/** Bank exports are often not UTF-8. Bytes that are not valid UTF-8 are read as Windows-1252. */
export function decode(bytes: ArrayBuffer): string {
  try { return new TextDecoder("utf-8", { fatal: true }).decode(bytes); } catch { return new TextDecoder("windows-1252").decode(bytes); }
}

export type Action = "search" | "columns" | "decide" | "answer" | "load" | "next";

export function nextAction(c: Check, s: Search | null, loaded: boolean, r: Reading): Action {
  if (loaded) return "next";
  if (c.lacking) return "columns";
  if (c.state === "ready") return "load";
  if (c.state === "ask" && s && s.found.length > 1) return "answer";
  if ([...Object.values(r.types), ...Object.values(r.statuses)].includes("?")) return "decide";
  return "search";
}

/** The first two readings differ in these options; each says it in words. */
export function apart(found: Found[], words: Record<string, Record<string, string>>): string[] {
  const keys = ["unit", "sign", "fee", "rows", "repeats", "date_order"] as const;
  const odd = keys.filter((k) => new Set(found.map((f) => f.reading[k])).size > 1);
  return found.map((f) => odd.map((k) => words[k][f.reading[k]]).join(". ") + ".");
}
