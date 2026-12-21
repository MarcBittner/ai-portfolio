export interface SourceFile {
  name: string;
  source: string;
}
export interface Unused {
  file: string;
  symbol: string;
  lines: number;
  reason: string;
}

const DECL = /^(export\s+)?(?:async\s+)?(?:function\s+(\w+)|const\s+(\w+)\s*=)/;

interface Decl {
  name: string;
  exported: boolean;
  start: number;
  end: number;
}

export function declarations(source: string): Decl[] {
  const lines = source.split("\n");
  const out: Decl[] = [];
  for (let i = 0; i < lines.length; i++) {
    const m = DECL.exec(lines[i]);
    if (!m) continue;
    let depth = 0;
    let seenBrace = false;
    let end = i;
    for (let j = i; j < lines.length; j++) {
      for (const ch of lines[j]) {
        if (ch === "{") {
          depth++;
          seenBrace = true;
        } else if (ch === "}") depth--;
      }
      end = j;
      if (seenBrace ? depth <= 0 : lines[j].trimEnd().endsWith(";")) break;
    }
    out.push({ name: m[2] ?? m[3], exported: !!m[1], start: i, end });
    i = end;
  }
  return out;
}

function mentions(text: string, name: string): number {
  return (text.match(new RegExp(`\\b${name}\\b`, "g")) ?? []).length;
}

export function findUnused(files: SourceFile[]): Unused[] {
  const out: Unused[] = [];
  for (const f of files) {
    const lines = f.source.split("\n");
    for (const d of declarations(f.source)) {
      const own = lines.filter((_, i) => i < d.start || i > d.end).join("\n");
      const elsewhere = files.filter((o) => o !== f).reduce((n, o) => n + mentions(o.source, d.name), 0);
      const used = mentions(own, d.name) + (d.exported ? elsewhere : 0);
      if (used === 0 && !(f.name === "index.ts" && d.exported)) {
        out.push({
          file: f.name,
          symbol: d.name,
          lines: d.end - d.start + 1,
          reason: d.exported ? "exported but imported nowhere in the codebase" : "declared but never called in its file",
        });
      }
    }
  }
  return out;
}

export function deleteUnused(files: SourceFile[], rounds = 5): { files: SourceFile[]; removed: Unused[] } {
  let cur = files;
  const removed: Unused[] = [];
  for (let r = 0; r < rounds; r++) {
    const unused = findUnused(cur);
    if (!unused.length) break;
    removed.push(...unused);
    cur = cur.map((f) => {
      const drop = new Set(unused.filter((u) => u.file === f.name).map((u) => u.symbol));
      if (!drop.size) return f;
      const lines = f.source.split("\n");
      const kill = new Set<number>();
      for (const d of declarations(f.source)) {
        if (!drop.has(d.name)) continue;
        for (let i = d.start; i <= d.end; i++) kill.add(i);
        if (lines[d.end + 1]?.trim() === "") kill.add(d.end + 1);
      }
      return { name: f.name, source: lines.filter((_, i) => !kill.has(i)).join("\n") };
    });
  }
  return { files: cur, removed };
}

export function countLines(files: SourceFile[]): number {
  return files.reduce((n, f) => n + f.source.split("\n").length, 0);
}
