import { idsByNumber } from "./numbering";
import { bind, clean } from "./refs";
import type { Doc } from "./types";

const NUMBERED = /^\s*(?:clause\s+)?(\d+(?:\.\d+)*)[.):]?(?:\s+(.*))?$/i;
const BACK_MATTER = /^\s*(?:schedule|appendix|annex|exhibit|signed)\b/i;
const MAX_SKIP = 4;
export const MISSING = "[Missing from the text you pasted]";

/** Reads numbered plain text. A number counts as a clause only if it can follow the one before it. */
export function parseContract(input: string): { doc: Doc; notes: string[] } {
  const doc: Doc = [];
  const notes: string[] = [];
  let pos: number[] = [];
  let back = false;
  const push = (depth: number, heading: string, text: string) => doc.push({ id: `c${doc.length + 1}`, depth, heading, text });

  clean(input).split("\n").forEach((line, i) => {
    if (!line.trim()) return;
    const m = back ? null : NUMBERED.exec(line);
    const rest = m?.[2]?.trim() ?? "";
    const want = m?.[1].split(".").map(Number) ?? [];
    let c = 0;
    while (c < pos.length && c < want.length - 1 && pos[c] === want[c]) c++;
    const step = (want[c] ?? 0) - (pos[c] ?? 0);
    const deeper = want.slice(c + 1).every((n) => n >= 1 && n <= MAX_SKIP);
    if (m && step >= 1 && step <= MAX_SKIP && deeper && !/^[a-z]/.test(rest)) {
      for (let level = c; level < want.length; level++) {
        const last = level === want.length - 1;
        for (let n = level === c ? (pos[c] ?? 0) + 1 : 1; n < want[level] + (last ? 0 : 1); n++) {
          push(level + 1, "", MISSING);
          notes.push(`Clause ${[...want.slice(0, level), n].join(".")} is missing. Its place is kept so that the other numbers stay true.`);
        }
      }
      pos = want;
      const heading = want.length === 1 && rest.length < 80 && !/[.;,]$/.test(rest);
      push(want.length, heading ? rest : "", heading ? "" : rest);
      return;
    }
    if (m && !back) notes.push(`Line ${i + 1} starts with ${m[1]} but cannot follow clause ${pos.join(".") || "0"}. It is read as wording.`);
    if (BACK_MATTER.test(line) && pos.length && line.trim().length < 80) back = true;
    if (!pos.length || (back && BACK_MATTER.test(line))) return void push(0, "", line.trim());
    const at = doc[doc.length - 1];
    at.text += (at.text ? "\n" : "") + line.trim();
  });

  const ids = idsByNumber([...doc]);
  return { doc: doc.map((c) => ({ ...c, text: bind(c.text, ids) })), notes };
}
