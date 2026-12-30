import { AS_OF, CORPUS, Patent } from "./data.js";
import { fetchEntry, Fault } from "./register.js";

export const STAGES = [1, 2, 3] as const;
export type Stage = (typeof STAGES)[number];

const STOP = new Set(["which", "what", "patents", "patent", "could", "still", "block", "does", "about", "with", "that", "have", "there", "owns", "owner", "holds", "expire", "when", "force"]);
const stem = (w: string) => w.replace(/s$/, "");

export function termEnd(filed: string): string {
  return `${Number(filed.slice(0, 4)) + 20}${filed.slice(4)}`;
}

export const ids = (text: string): string[] =>
  [...new Set([...text.matchAll(/\bDM[- ]?(\d{4})\b/gi)].map((m) => `DM-${m[1]}`))];

export function search(query: string): Patent[] {
  const words = (query.toLowerCase().match(/[a-z]{4,}/g) ?? []).filter((w) => !STOP.has(w)).map(stem);
  if (!words.length) return [];
  return CORPUS.filter((d) => {
    const have = new Set((`${d.title} ${d.abstract}`.toLowerCase().match(/[a-z]+/g) ?? []).map(stem));
    return words.every((w) => have.has(w));
  });
}

export const get = (id: string) => CORPUS.find((d) => d.id === id);

export const card = (d: Patent) => ({ id: d.id, title: d.title, filed: d.filed, termEnds: termEnd(d.filed), termOver: termEnd(d.filed) < AS_OF, ownerAtGrant: d.owner });

export interface ToolSpec { from: Stage; description: string; arg: "query" | "id"; run: (value: string, fault: Fault) => unknown }

export const TOOLS: Record<string, ToolSpec> = {
  search_patents: { from: 1, arg: "query", description: "Search titles and abstracts. Every word must match.", run: (q) => search(q).map((d) => d.id) },
  get_patent: { from: 1, arg: "id", description: "Read one patent: filing date, term end by date, owner at grant.", run: (id) => { const d = get(id); if (!d) throw new Error(`no patent ${id}`); return card(d); } },
  get_legal_status: { from: 2, arg: "id", description: "Legal status from the register: in force, lapsed or unknown with the reason.", run: (id, f) => { const r = fetchEntry(id, f); const { owner: _, ...rest } = r.entry; return { ...rest, steps: r.steps }; } },
  get_current_owner: { from: 3, arg: "id", description: "Current owner from the register.", run: (id, f) => { const r = fetchEntry(id, f); return { owner: r.entry.owner ?? null, why: r.entry.owner ? undefined : r.entry.why, steps: r.steps }; } },
};

export const SKILL = `You answer questions about patents using only the tool results.
1. Cite the record behind every statement as [corpus ID] or [register ID].
2. A term end by date does not show that a patent is in force. Call get_legal_status.
3. If a tool is missing, fails or returns unknown, say what was not checked. Never fill the gap.
4. The owner at grant is not the current owner.
5. This is not legal advice.`;
