import { runCheck, SqlError, type RunInput } from "./run";

self.onmessage = async (e: MessageEvent<{ id: number; input: RunInput }>) => {
  const { id, input } = e.data;
  const start = performance.now();
  try {
    const result = await runCheck(input);
    self.postMessage({ id, result, ms: performance.now() - start });
  } catch (err) {
    const problem = err instanceof SqlError
      ? { where: err.where, line: err.line, message: err.message, statement: err.statement }
      : { where: "check", line: 0, message: err instanceof Error ? err.message : String(err), statement: "" };
    self.postMessage({ id, problem });
  }
};
