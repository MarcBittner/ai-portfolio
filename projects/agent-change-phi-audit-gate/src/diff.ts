import { BadChange } from "./types";

export interface Added {
  file: string;
  line: number;
  text: string;
}
export interface Removed {
  file: string;
  text: string;
}
export interface ParsedDiff {
  files: string[];
  added: Added[];
  removed: Removed[];
}

export function parseDiff(diff: string): ParsedDiff {
  const out: ParsedDiff = { files: [], added: [], removed: [] };
  let file = "";
  let line = 0;
  for (const raw of diff.split("\n")) {
    if (raw.startsWith("+++ ")) {
      file = raw.slice(4).replace(/^b\//, "").trim();
      if (!out.files.includes(file)) out.files.push(file);
    } else if (raw.startsWith("--- ")) {
      continue;
    } else if (raw.startsWith("@@")) {
      const m = /\+(\d+)/.exec(raw);
      line = m ? Number(m[1]) : 1;
    } else if (raw.startsWith("+")) {
      out.added.push({ file, line, text: raw.slice(1) });
      line++;
    } else if (raw.startsWith("-")) {
      out.removed.push({ file, text: raw.slice(1) });
    } else if (raw.startsWith(" ")) {
      line++;
    }
  }
  if (!out.files.length) throw new BadChange("no files found: paste a unified diff with +++ b/<path> headers");
  return out;
}
