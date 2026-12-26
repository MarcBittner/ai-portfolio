let worker: Worker | null = null;
let next = 0;
const waiting = new Map<number, (answer: { ok?: unknown; error?: string }) => void>();

function open(): Worker {
  const w = new Worker(new URL("./worker.ts", import.meta.url), { type: "module" });
  w.onmessage = (m: MessageEvent<{ id: number; answer: { ok?: unknown; error?: string } }>) => {
    waiting.get(m.data.id)?.(m.data.answer);
    waiting.delete(m.data.id);
  };
  w.onerror = () => {
    for (const done of waiting.values()) done({ error: "The engine could not start in this browser" });
    waiting.clear();
    worker = null;
  };
  return w;
}

export function ask<T>(request: object): Promise<T> {
  worker ??= open();
  const id = next++;
  const answer = new Promise<T>((resolve, reject) => {
    waiting.set(id, (a) => (a.error === undefined ? resolve(a.ok as T) : reject(new Error(a.error))));
  });
  worker.postMessage({ id, request });
  return answer;
}
