import { dryRun, type Reply, type RunOptions } from "./core/dryrun";

export type ToWorker = { type: "start"; options: Omit<RunOptions, "ask"> } | { type: "reply"; reply: Reply };
export type FromWorker = { type: "ready" } | { type: "ask"; prompt: string; node: string } | { type: "done"; run: Awaited<ReturnType<typeof dryRun>> } | { type: "error"; message: string };

const send = (m: FromWorker) => postMessage(m);
let answer: ((reply: Reply) => void) | null = null;

addEventListener("message", (e: MessageEvent<ToWorker>) => {
  if (e.data.type === "reply") return answer?.(e.data.reply);
  const ask = (prompt: string, node: string) =>
    new Promise<Reply>((resolve) => {
      answer = resolve;
      send({ type: "ask", prompt, node });
    });
  dryRun({ ...e.data.options, ask }).then(
    // Code steps may return things that cannot be copied to the page, such as functions.
    (run) => send({ type: "done", run: JSON.parse(JSON.stringify(run)) }),
    (err) => send({ type: "error", message: err instanceof Error ? err.message : String(err) }),
  );
});
send({ type: "ready" });
