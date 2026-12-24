import { draftProblem, plainDraft } from "./core/draft";
import type { Reply, Run, RunOptions } from "./core/dryrun";
import type { FromWorker, ToWorker } from "./run.worker";

const SILENCE_MS = 4000;
/** The server sleeps when nobody visits, so the first load of the runner may be slow. */
const LOAD_MS = 25_000;
const MODEL_MS = 35_000;
const PROMPT_LIMIT = 8000;

export async function modelReply(prompt: string): Promise<Reply> {
  const plain = (why: string): Reply => ({ text: plainDraft(prompt), source: `Plain draft made by rules (${why})` });
  if (prompt.length > PROMPT_LIMIT) return plain("the prompt is too long for the test model");
  try {
    const res = await fetch("/api/draft", { method: "POST", headers: { "content-type": "application/json" }, body: JSON.stringify({ prompt }), signal: AbortSignal.timeout(MODEL_MS) });
    const body = await res.json();
    if (!res.ok || !body.text) return plain(typeof body.reason === "string" ? body.reason : "the test model did not answer");
    const problem = draftProblem(body.text, prompt);
    return problem ? plain(`the model's draft was set aside: ${problem}`) : { text: body.text, source: `Written by a language model (${body.label})` };
  } catch {
    return plain("the test model could not be reached");
  }
}

export const plainReply = async (prompt: string): Promise<Reply> => ({ text: plainDraft(prompt), source: "Plain draft made by rules (the model is asked when you run a test yourself)" });

/** Runs the workflow in a worker, so that code in a pasted workflow cannot reach the page or the network. */
export function runTest(options: Omit<RunOptions, "ask">, ask: (prompt: string) => Promise<Reply>, signal: AbortSignal): Promise<Run> {
  return new Promise((resolve, reject) => {
    const worker = new Worker(new URL("./run.worker.ts", import.meta.url), { type: "module" });
    let timer = 0;
    const stop = (then: () => void) => {
      clearTimeout(timer);
      worker.terminate();
      then();
    };
    const watch = () => {
      clearTimeout(timer);
      timer = window.setTimeout(() => stop(() => reject(new Error("The code in this workflow did not come to an end, so the test was stopped."))), SILENCE_MS);
    };
    const post = (m: ToWorker) => worker.postMessage(m);
    signal.addEventListener("abort", () => stop(() => reject(new DOMException("replaced", "AbortError"))));
    const notLoaded = () => stop(() => reject(new Error("The test could not start, because the server did not answer. Press Run the test again.")));
    worker.onerror = notLoaded;
    worker.onmessage = async (e: MessageEvent<FromWorker>) => {
      const m = e.data;
      if (m.type === "ready") {
        watch();
        return post({ type: "start", options });
      }
      if (m.type === "done") return stop(() => resolve(m.run));
      if (m.type === "error") return stop(() => reject(new Error(m.message)));
      clearTimeout(timer);
      const reply = await ask(m.prompt);
      if (signal.aborted) return;
      watch();
      post({ type: "reply", reply });
    };
    timer = window.setTimeout(notLoaded, LOAD_MS);
  });
}
