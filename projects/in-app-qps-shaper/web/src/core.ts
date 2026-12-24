const worker = new Worker(new URL("./worker.ts", import.meta.url), { type: "module" });
const waiting = new Map<number, (a: { answer: string; ms: number }) => void>();
let next = 0;

worker.onmessage = (e: MessageEvent<{ id: number; answer: string; ms: number }>) => {
  waiting.get(e.data.id)?.(e.data);
  waiting.delete(e.data.id);
};
worker.onerror = () => {
  for (const done of waiting.values()) done({ answer: '{"error":"The shaper stopped. Reload the page to start it again."}', ms: 0 });
  waiting.clear();
};

/** Calls the Go code in the worker. It answers in order, one call at a time. */
export async function call<T>(op: string, input: unknown): Promise<{ data: T; ms: number }> {
  const id = ++next;
  const { answer, ms } = await new Promise<{ answer: string; ms: number }>((done) => {
    waiting.set(id, done);
    worker.postMessage({ id, op, input: JSON.stringify(input) });
  });
  const data = JSON.parse(answer) as T & { error?: string };
  if (data.error) throw new Error(data.error);
  return { data, ms };
}
