import { measure, type Measurement, type OneRun, runTests, type WorkerPort } from "../engine/measure.ts";
import type { Files, Program, Reply } from "../engine/types.ts";
import type { CompileRequest } from "./compile-worker.ts";
import CompileWorker from "./compile-worker.ts?worker";
import RunWorker from "./run-worker.ts?worker";

let compiler: Worker | null = null;
let last = 0;
const waiting = new Map<number, { resolve: (value: never) => void; reject: (error: Error) => void }>();

type Ask = CompileRequest extends infer R ? (R extends { id: number } ? Omit<R, "id"> : never) : never;

function askCompiler<T>(request: Ask): Promise<T> {
  if (!compiler) {
    compiler = new CompileWorker();
    compiler.onmessage = ({ data }: MessageEvent<{ id: number; value?: never; error?: string }>) => {
      const one = waiting.get(data.id);
      waiting.delete(data.id);
      if (data.error !== undefined) one?.reject(new Error(data.error));
      else one?.resolve(data.value as never);
    };
    compiler.onerror = () => {
      for (const one of waiting.values()) one.reject(new Error("The compiler could not be loaded. Check your connection and try again."));
      waiting.clear();
      compiler = null;
    };
  }
  const id = ++last;
  return new Promise<T>((resolve, reject) => {
    waiting.set(id, { resolve: resolve as never, reject });
    compiler!.postMessage({ ...request, id });
  });
}

function spawn(): WorkerPort {
  const worker = new RunWorker();
  return {
    post: (request) => worker.postMessage(request),
    listen: (receive) => {
      worker.onmessage = ({ data }: MessageEvent<Reply>) => receive(data);
      worker.onerror = () => receive(null);
    },
    stop: () => worker.terminate(),
  };
}

const compile = (files: Files, only?: string[]) => askCompiler<Program>({ type: "compile", files, ...(only ? { only } : {}) });
const basics = { spawn, compile, limitMs: 1_000 };

export const measureHere = (files: Files, only?: string[], onProgress?: (done: number, total: number) => void): Promise<Measurement> =>
  measure(files, { ...basics, workers: Math.min(4, Math.max(2, (navigator.hardwareConcurrency || 2) - 1)), ...(only ? { only } : {}), ...(onProgress ? { onProgress } : {}) });

export const runHere = (files: Files, changeKey: string | null, testFile?: string): Promise<OneRun> => runTests(files, basics, changeKey, testFile);

export const readReport = (text: string): Promise<Measurement> => askCompiler<Measurement>({ type: "stryker", text });
