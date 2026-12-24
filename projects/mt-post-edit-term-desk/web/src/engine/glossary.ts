import { clean } from "./text";
import type { Entry, Form, Gender } from "./types";

const QUOTED = /"((?:[^"]|"")*)"(?=[\t,;\n]|$)/y;

/** Splits tab- or comma-separated text; quoted cells may hold separators and line breaks. */
export function readTable(text: string, only?: "tab"): string[][] {
  const body = clean(text).replace(/^\ufeff/, "");
  const head = body.split("\n", 1)[0];
  const sep = only || head.includes("\t") ? "\t" : head.includes(";") && !head.includes(",") ? ";" : ",";
  const rows: string[][] = [[""]];
  for (let i = 0; i < body.length; i++) {
    const row = rows[rows.length - 1];
    const c = body[i];
    if (c === '"' && row[row.length - 1] === "") {
      // A quote opens a cell only when a matching one closes it: “"Hi," she said” keeps its quotes.
      QUOTED.lastIndex = i;
      const m = QUOTED.exec(body);
      const after = m && body[QUOTED.lastIndex];
      if (m && (after === undefined || after === sep || after === "\n")) {
        row[row.length - 1] = m[1].replace(/""/g, '"');
        i = QUOTED.lastIndex - 1;
        continue;
      }
    }
    if (c === sep) row.push("");
    else if (c === "\n") rows.push([""]);
    else row[row.length - 1] += c;
  }
  return rows.map((r) => r.map((c) => c.trim()));
}

/** "Schulung (f; Schulungen)": word, gender, plural. Everything after the word is optional. */
export function readForm(cell: string): Form | null {
  const m = cell.trim().match(/^(.*?)\s*\((m|f|n)(?:\s*;\s*(.+))?\)$/);
  if (!m) return cell.trim() ? { base: cell.trim() } : null;
  return m[1] ? { base: m[1], gender: m[2] as Gender, plural: m[3]?.trim() || undefined } : null;
}
const list = (cell = "") => cell.split("|").map((x) => x.trim()).filter(Boolean);
const forms = (cell?: string) => list(cell).flatMap((x) => readForm(x) ?? []);

/** Columns: term, meaning, clue words, approved, do not use, other options. Two columns are read as term, approved. */
export function parseGlossary(text: string): { entries: Entry[]; problems: string[] } {
  const entries: Entry[] = [];
  const problems: string[] = [];
  readTable(text).forEach((row, i) => {
    if (row.every((c) => !c)) return;
    if (i === 0 && /^(source |english )?term$/i.test(row[0])) return;
    const [term, meaning, clues, approved, avoid, options] = row.length === 2 ? [row[0], "", "", row[1]] : row;
    if (!term) return void problems.push(`Row ${i + 1} has no source term.`);
    if (row.length < 2) return void problems.push(`Row ${i + 1} has only one column.`);
    const reading = meaning ?? "";
    if (entries.some((e) => e.term.toLowerCase() === term.toLowerCase() && e.reading === reading)) {
      return void problems.push(`Row ${i + 1} repeats “${term}”${reading ? ` (${reading})` : ""}. Only the first is used.`);
    }
    entries.push({
      id: `${term.toLowerCase()}/${reading}`, term, reading, clues: list(clues).map((c) => c.toLowerCase()),
      approved: readForm(approved ?? ""), avoid: forms(avoid), options: forms(options),
    });
  });
  return { entries, problems };
}
