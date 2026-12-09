import ts from "typescript";
import { CONSUMERS } from "./consumers.js";

export type CompileError = { team: string; line: number; source: string; message: string };

const options: ts.CompilerOptions = {
  strict: true,
  noEmit: true,
  target: ts.ScriptTarget.ES2022,
  module: ts.ModuleKind.ESNext,
  moduleResolution: ts.ModuleResolutionKind.Bundler,
  lib: ["lib.es2022.d.ts"],
  types: [],
};
const libs = new Map<string, ts.SourceFile | undefined>();

/** Type-checks every consumer against a generated client with the real compiler. Nothing is executed. */
export function compileConsumers(clientSource: string): CompileError[] {
  const files = new Map<string, string>([["/v/client.ts", clientSource], ...CONSUMERS.map((c): [string, string] => [`/v/${c.file}`, c.code])]);
  const host = ts.createCompilerHost(options);
  const fromDisk = host.getSourceFile.bind(host);
  const exists = host.fileExists.bind(host);
  const read = host.readFile.bind(host);
  host.fileExists = (f) => files.has(f) || exists(f);
  host.readFile = (f) => files.get(f) ?? read(f);
  host.getSourceFile = (f, v) => {
    const own = files.get(f);
    if (own !== undefined) return ts.createSourceFile(f, own, v, true);
    if (!libs.has(f)) libs.set(f, fromDisk(f, v));
    return libs.get(f);
  };
  host.directoryExists = (d) => d === "/v" || ts.sys.directoryExists(d);
  const program = ts.createProgram([...files.keys()], options, host);
  return ts.getPreEmitDiagnostics(program).map((d) => {
    const file = d.file?.fileName.replace("/v/", "") ?? "";
    const team = CONSUMERS.find((c) => c.file === file)?.team ?? "generated-client";
    const line = d.file && d.start !== undefined ? d.file.getLineAndCharacterOfPosition(d.start).line : 0;
    return {
      team,
      line: line + 1,
      source: d.file?.text.split("\n")[line]?.trim() ?? "",
      message: ts.flattenDiagnosticMessageText(d.messageText, "\n").split("\n")[0].slice(0, 300),
    };
  });
}
