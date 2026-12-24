import { loadPHPRuntime, PHP } from "@php-wasm/universal";
import * as loader from "php-loader";
import type { Stopped } from "../lib/types";

export interface Job { code: string; tests: string; payload: object }
export type JobResult = Record<string, unknown> & { stopped?: Stopped };

/** PHP 8.3 compiled to WebAssembly, holding the same files the PHP command line runs. */
export async function startPhp(wasm: WebAssembly.Module, files: Record<string, string>) {
  const runtime = await loadPHPRuntime(
    { ...loader, init: (_name: string, options: Record<string, unknown>) => loader.init("WORKER", options) } as never,
    {
      instantiateWasm(imports: WebAssembly.Imports, done: (i: WebAssembly.Instance, m: WebAssembly.Module) => void) {
        void WebAssembly.instantiate(wasm, imports).then((instance) => done(instance, wasm));
        return {};
      },
    } as never,
  );
  const php = new PHP(runtime);
  for (const [path, text] of Object.entries(files)) {
    php.mkdir(`/app/${path.slice(0, path.lastIndexOf("/"))}`);
    php.writeFile(`/app/${path}`, text);
  }
  php.mkdir("/work");

  return async ({ code, tests, payload }: Job): Promise<JobResult> => {
    php.writeFile("/work/OrderHistory.php", code);
    php.writeFile("/work/OrderHistoryTest.php", tests);
    php.writeFile("/work/job.json", JSON.stringify(payload));
    if (php.fileExists("/work/result.json")) php.unlink("/work/result.json");
    let problem = "The change ended the PHP process.";
    try {
      await php.run({ scriptPath: "/app/src/run.php" });
    } catch (e) {
      problem = e instanceof Error ? e.message : String(e);
    }
    if (!php.fileExists("/work/result.json")) throw new Error(problem);
    return JSON.parse(php.readFileAsText("/work/result.json")) as JobResult;
  };
}
