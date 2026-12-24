import { createHash } from "node:crypto";

// Plain bracket expressions only, so JavaScript and PostgreSQL read the patterns the same way.
export const PATTERNS = [
  { name: "email", source: "[a-z0-9._%+-]+@[a-z0-9-]+([.][a-z0-9-]+)+" },
  { name: "number", source: "[0-9]([ -]?[0-9]){11,18}" },
  { name: "tax_id", source: "[0-9]{3}-[0-9]{2}-[0-9]{4}|[0-9]{2}-[0-9]{7}" },
  { name: "phone", source: "([+]?1[ .-]?)?[(]?[0-9]{3}[)]?[ .-][0-9]{3}[ .-]?[0-9]{4}" },
] as const;

export const TOKEN_LENGTH = 12;
const asciiLower = (s: string) => s.replace(/[A-Z]/g, (c) => c.toLowerCase());

export const tokenOf = (key: string, value: string) =>
  "tok_" + createHash("sha256").update(key + asciiLower(value)).digest("hex").slice(0, TOKEN_LENGTH);

export type Blanks = Record<string, string>;

/**
 * Takes personal data out of a question before a model reads it. Emails can be put back later as SQL
 * literals; card, bank and tax numbers are dropped for good because no query here may use them.
 */
export function blankOut(question: string): { text: string; blanks: Blanks; removed: string[] } {
  const blanks: Blanks = {};
  const removed: string[] = [];
  let text = question;
  for (const { name, source } of PATTERNS)
    text = text.replace(new RegExp(source, "gi"), (found) => {
      removed.push(name);
      if (name !== "email") return `[${name} removed]`;
      const blank = `{{email_${Object.keys(blanks).length + 1}}}`;
      blanks[blank] = found;
      return blank;
    });
  return { text, blanks, removed };
}

/** Looks through an answer for personal data that should have been replaced on the way out. */
export function findClearText(cells: Iterable<string | null>, known: Map<string, string[]>, opened: Set<string>): string | null {
  const emailOrPhone = new RegExp(`${PATTERNS[0].source}|${PATTERNS[3].source}`, "gi");
  for (const cell of cells) {
    if (!cell) continue;
    for (const candidate of [cell, ...(cell.match(emailOrPhone) ?? [])]) {
      const sources = known.get(asciiLower(candidate));
      if (sources && !sources.some((s) => opened.has(s))) return sources[0]!;
    }
  }
  return null;
}
