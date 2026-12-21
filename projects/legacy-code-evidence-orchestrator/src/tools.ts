import type { CallSite, CodeModel, FeeRow, ProcedureRule } from "./model.ts";

export interface ToolDef {
  name: string;
  description: string;
  args: string[];
}

export const TOOLS: ToolDef[] = [
  { name: "find_symbol", description: "Find the definition line of a method or class by name.", args: ["name"] },
  { name: "find_callers", description: "List every site that calls a method.", args: ["name"] },
  { name: "find_callees", description: "List every method a given method calls.", args: ["name"] },
  { name: "read_lines", description: "Read numbered source lines from a file.", args: ["file", "start", "end"] },
  { name: "search_code", description: "Literal text search across the repository.", args: ["text"] },
  { name: "find_class_methods", description: "List the methods declared by a class.", args: ["className"] },
  { name: "lookup_procedure_rule", description: "Look up one procedure code in the structured rule table.", args: ["code"] },
  { name: "lookup_fee", description: "Look up one procedure code in the structured regional fee table.", args: ["code", "region"] },
];

export interface ToolCallRecord {
  tool: string;
  args: Record<string, unknown>;
  ok: boolean;
  summary: string;
}

export class ToolRunner {
  model: CodeModel;
  calls: ToolCallRecord[] = [];

  constructor(model: CodeModel) {
    this.model = model;
  }

  private record(tool: string, args: Record<string, unknown>, ok: boolean, summary: string): void {
    this.calls.push({ tool, args, ok, summary });
  }

  findSymbol(name: string): { name: string; kind: string; file: string; line: number; code: string } | null {
    const s = this.model.symbols.find((x) => x.name === name);
    if (!s) {
      this.record("find_symbol", { name }, false, `no symbol named ${name}`);
      return null;
    }
    const code = this.model.files.get(s.file)![s.line - 1].trim();
    this.record("find_symbol", { name }, true, `${s.kind} ${s.name} at ${s.file}:${s.line}`);
    return { name: s.name, kind: s.kind, file: s.file, line: s.line, code };
  }

  findCallers(name: string): CallSite[] {
    const sites = this.model.callers.get(name) ?? [];
    this.record("find_callers", { name }, true, `${sites.length} caller(s) of ${name}`);
    return sites;
  }

  findCallees(name: string): { name: string; file: string; line: number; code: string }[] {
    const list = this.model.callees.get(name) ?? [];
    this.record("find_callees", { name }, true, `${list.length} callee(s) of ${name}`);
    return list;
  }

  findClassMethods(className: string): { name: string; file: string; line: number }[] {
    const methods = this.model.symbols
      .filter((s) => s.kind === "method" && s.className === className)
      .map((s) => ({ name: s.name, file: s.file, line: s.line }));
    this.record("find_class_methods", { className }, true, `${methods.length} method(s) in ${className}`);
    return methods;
  }

  readLines(file: string, start: number, end: number): { file: string; start: number; end: number; lines: string[] } | null {
    const lines = this.model.files.get(file);
    if (!lines || start < 1 || end > lines.length || start > end) {
      this.record("read_lines", { file, start, end }, false, `range ${start}-${end} not in ${file}`);
      return null;
    }
    const slice = lines.slice(start - 1, end);
    this.record("read_lines", { file, start, end }, true, `read ${slice.length} line(s) from ${file}`);
    return { file, start, end, lines: slice };
  }

  searchCode(text: string, limit = 8): { file: string; line: number; code: string }[] {
    const needle = text.toLowerCase();
    const out: { file: string; line: number; code: string }[] = [];
    for (const [file, lines] of this.model.files) {
      for (let i = 0; i < lines.length && out.length < limit; i++) {
        if (lines[i].toLowerCase().includes(needle)) out.push({ file, line: i + 1, code: lines[i].trim() });
      }
    }
    this.record("search_code", { text }, true, `${out.length} line(s) contain ${JSON.stringify(text)}`);
    return out;
  }

  lookupProcedureRule(code: string): ProcedureRule | null {
    const rule = this.model.procedureRules.find((r) => r.code === code) ?? null;
    this.record("lookup_procedure_rule", { code }, rule !== null, rule ? `${rule.code} ${rule.description} excluded=${rule.excluded} priorAuth=${rule.priorAuth}` : `no rule row for ${code}`);
    return rule;
  }

  lookupFee(code: string, region = "NATIONAL"): FeeRow | null {
    const fee = this.model.fees.find((r) => r.code === code && r.region === region) ?? null;
    this.record("lookup_fee", { code, region }, fee !== null, fee ? `${fee.code} ${fee.region} ${fee.feeCents} cents` : `no fee row for ${code} in ${region}`);
    return fee;
  }
}
