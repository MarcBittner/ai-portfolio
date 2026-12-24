import { readStryker } from "../core/stryker.ts";
import { compileProject } from "../engine/compile.ts";
import type { Files } from "../engine/types.ts";

export type CompileRequest = { id: number } & ({ type: "compile"; files: Files; only?: string[] } | { type: "stryker"; text: string });

self.onmessage = ({ data }: MessageEvent<CompileRequest>) => {
  try {
    const value = data.type === "compile" ? compileProject(data.files, data.only) : readStryker(data.text);
    self.postMessage({ id: data.id, value });
  } catch (error) {
    self.postMessage({ id: data.id, error: error instanceof Error ? error.message : String(error) });
  }
};
