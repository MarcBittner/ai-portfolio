import type { Cell, Files, Report } from "./types";

export type Look = "breach" | "missing" | "walled" | "ok" | "none";

export function look(c: Cell): Look {
  if (c.breach) return "breach";
  if (c.missing) return "missing";
  if (c.walled) return "walled";
  return c.allowed ? "ok" : "none";
}

export function cellText(c: Cell): string[] {
  const lines = [];
  if (c.breach) lines.push(count(c.breach, "breach", "breaches"));
  if (c.missing) lines.push(`${c.missing} missing`);
  if (lines.length) return lines;
  return [c.walled ? "walled off" : c.allowed ? `${c.seen} found` : "no access"];
}

export function count(n: number, one: string, many: string): string {
  return `${n} ${n === 1 ? one : many}`;
}

/** What a repair does to the breaches if it is done before the others. */
export function effect(before: number, after: number): { text: string; tone: "bad" | "good" | "same" } {
  if (after > before) return { text: `${before} → ${after}, adds ${after - before}`, tone: "bad" };
  if (after < before) return { text: `${before} → ${after}, closes ${before - after}`, tone: "good" };
  return { text: `stays at ${before}`, tone: "same" };
}

/** People with breaches first, then with missing access, then in the order of the export. */
export function peopleByTrouble(r: Report): Report["people"] {
  const weight = (id: string) =>
    r.workspaces.reduce((n, w) => {
      const c = r.cells[`${id}|${w.id}`];
      return n + (c ? c.breach * 10000 + c.missing : 0);
    }, 0);
  return [...r.people].sort((a, b) => weight(b.id) - weight(a.id));
}

/** Puts uploaded files into the exports. A saved reproduction or bundle is one JSON file with all of them. */
export function merge(current: Files, uploads: { name: string; text: string }[], known: string[]): { files: Files; refused: string[] } {
  const files = { ...current };
  const refused: string[] = [];
  for (const u of uploads) {
    const name = u.name.toLowerCase();
    if (known.includes(name)) {
      files[name] = u.text;
      continue;
    }
    try {
      const inner = JSON.parse(u.text)?.files;
      const names = inner && typeof inner === "object" ? Object.keys(inner) : [];
      if (!names.length || !names.every((n) => known.includes(n) && typeof inner[n] === "string")) throw new Error();
      Object.assign(files, inner);
    } catch {
      refused.push(u.name);
    }
  }
  return { files, refused };
}

export function limit(text: string, min: number, max: number): number | null {
  const n = Number(text);
  return text.trim() !== "" && Number.isFinite(n) && n >= min && n <= max ? n : null;
}
