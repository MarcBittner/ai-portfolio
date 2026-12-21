import { CORPUS } from "./corpus.ts";
import type { CorpusFile } from "./corpus.ts";

export interface SymbolInfo {
  name: string;
  kind: "method" | "class";
  file: string;
  line: number;
  endLine: number;
  className: string;
}

export interface Chunk {
  id: string;
  file: string;
  startLine: number;
  endLine: number;
  text: string;
  symbol: string;
  kind: "method" | "row";
  className: string;
  tokens: string[];
  joined: string;
}

export interface ProcedureRule {
  code: string;
  description: string;
  excluded: boolean;
  priorAuth: boolean;
  maxVisitsPerYear: number;
  file: string;
  line: number;
}

export interface FeeRow {
  code: string;
  region: string;
  feeCents: number;
  file: string;
  line: number;
}

export interface CallSite {
  caller: string;
  file: string;
  line: number;
  code: string;
}

export interface CodeModel {
  files: Map<string, string[]>;
  symbols: SymbolInfo[];
  chunks: Chunk[];
  procedureRules: ProcedureRule[];
  fees: FeeRow[];
  callers: Map<string, CallSite[]>;
  callees: Map<string, { name: string; file: string; line: number; code: string }[]>;
}

export function tokenize(text: string): string[] {
  const out: string[] = [];
  for (const raw of text.split(/[^A-Za-z0-9]+/)) {
    if (!raw) continue;
    const parts = raw.split(/(?<=[a-z0-9])(?=[A-Z])|(?<=[A-Z])(?=[A-Z][a-z])/);
    for (const p of parts) if (p) out.push(p.toLowerCase());
  }
  return out;
}

const METHOD = /^ {4}(?:(?:public|private|protected|static|final|synchronized)\s+)*[\w<>\[\]]+\s+(\w+)\s*\(/;
const CLASS = /^\s*public\s+(?:final\s+)?class\s+(\w+)/;
const RULE = /new\s+ProcedureRule\("([^"]+)",\s*"([^"]+)",\s*(true|false),\s*(true|false),\s*(\d+)\)/;
const FEE = /new\s+FeeRow\("([^"]+)",\s*"([^"]+)",\s*(\d+)\)/;

function braceEnd(lines: string[], startIdx: number): number {
  let depth = 0;
  for (let i = startIdx; i < lines.length; i++) {
    for (const ch of lines[i]) {
      if (ch === "{") depth++;
      else if (ch === "}") depth--;
    }
    if (i > startIdx || depth === 0) {
      if (depth === 0) return i;
    }
  }
  return lines.length - 1;
}

function makeChunk(
  file: string,
  startLine: number,
  endLine: number,
  text: string,
  symbol: string,
  kind: Chunk["kind"],
  className: string,
  offset: number,
): Chunk {
  const tokens = tokenize(text);
  return {
    id: `${file}:${startLine}-${endLine}`,
    file,
    startLine: startLine + offset,
    endLine: endLine + offset,
    text,
    symbol,
    kind,
    className,
    tokens,
    joined: tokens.join(" "),
  };
}

export function buildModel(files: CorpusFile[] = CORPUS, chunkOffset = 0): CodeModel {
  const fileMap = new Map<string, string[]>();
  const symbols: SymbolInfo[] = [];
  const chunks: Chunk[] = [];
  const procedureRules: ProcedureRule[] = [];
  const fees: FeeRow[] = [];

  for (const cf of files) {
    const lines = cf.text.split("\n");
    fileMap.set(cf.path, lines);
    let className = "";
    for (let i = 0; i < lines.length; i++) {
      const line = lines[i];
      const cm = CLASS.exec(line);
      if (cm) {
        className = cm[1];
        symbols.push({ name: className, kind: "class", file: cf.path, line: i + 1, endLine: lines.length, className });
        continue;
      }
      const rm = RULE.exec(line);
      if (rm) {
        procedureRules.push({
          code: rm[1],
          description: rm[2],
          excluded: rm[3] === "true",
          priorAuth: rm[4] === "true",
          maxVisitsPerYear: Number(rm[5]),
          file: cf.path,
          line: i + 1,
        });
        chunks.push(makeChunk(cf.path, i + 1, i + 1, line, rm[1], "row", className, chunkOffset));
        continue;
      }
      const fm = FEE.exec(line);
      if (fm) {
        fees.push({ code: fm[1], region: fm[2], feeCents: Number(fm[3]), file: cf.path, line: i + 1 });
        chunks.push(makeChunk(cf.path, i + 1, i + 1, line, fm[1], "row", className, chunkOffset));
        continue;
      }
      const mm = METHOD.exec(line);
      if (mm && !line.includes("= new ")) {
        const end = braceEnd(lines, i);
        symbols.push({ name: mm[1], kind: "method", file: cf.path, line: i + 1, endLine: end + 1, className });
        const text = lines.slice(i, end + 1).join("\n");
        chunks.push(makeChunk(cf.path, i + 1, end + 1, text, mm[1], "method", className, chunkOffset));
        i = end;
      }
    }
  }

  const methodNames = new Set(symbols.filter((s) => s.kind === "method").map((s) => s.name));
  const callers = new Map<string, CallSite[]>();
  const callees = new Map<string, { name: string; file: string; line: number; code: string }[]>();
  for (const s of symbols) {
    if (s.kind !== "method") continue;
    callers.set(s.name, []);
    callees.set(s.name, []);
  }
  const defFrom = new Map<string, { file: string; line: number; endLine: number }>();
  for (const s of symbols) if (s.kind === "method") defFrom.set(s.name, { file: s.file, line: s.line, endLine: s.endLine });

  for (const s of symbols) {
    if (s.kind !== "method") continue;
    const lines = fileMap.get(s.file)!;
    for (let ln = s.line; ln <= s.endLine; ln++) {
      const code = lines[ln - 1];
      for (const name of methodNames) {
        const re = new RegExp(`\\b${name}\\s*\\(`);
        if (!re.test(code)) continue;
        const isDef = defFrom.get(name)!.file === s.file && defFrom.get(name)!.line === ln;
        if (isDef) continue;
        if (name === s.name) continue;
        const cl = callees.get(s.name)!;
        if (!cl.some((c) => c.name === name && c.file === s.file && c.line === ln)) {
          cl.push({ name, file: s.file, line: ln, code: code.trim() });
        }
        const cs = callers.get(name)!;
        if (!cs.some((c) => c.caller === s.name && c.file === s.file && c.line === ln)) {
          cs.push({ caller: s.name, file: s.file, line: ln, code: code.trim() });
        }
      }
    }
  }

  return { files: fileMap, symbols, chunks, procedureRules, fees, callers, callees };
}

export function methodSymbols(model: CodeModel): SymbolInfo[] {
  return model.symbols.filter((s) => s.kind === "method");
}
