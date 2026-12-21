export interface Span {
  name: string;
  startMs: number;
  durMs: number;
  server?: string;
}

const spans: Span[] = [];
const listeners = new Set<() => void>();

export function record(name: string, startMs: number, durMs: number, server?: string) {
  spans.push({ name, startMs: Math.round(startMs), durMs: +durMs.toFixed(1), server });
  if (spans.length > 40) spans.shift();
  try {
    performance.measure(name, { start: startMs, duration: durMs });
  } catch {
    /* measure is best effort */
  }
  listeners.forEach((l) => l());
}

export async function tracedFetch(name: string, url: string, init?: RequestInit) {
  const start = performance.now();
  const res = await fetch(url, init);
  record(name, start, performance.now() - start, res.headers.get("server-timing") ?? undefined);
  return res;
}

export const getSpans = () => spans.slice().reverse();
export function subscribe(fn: () => void) {
  listeners.add(fn);
  return () => void listeners.delete(fn);
}
