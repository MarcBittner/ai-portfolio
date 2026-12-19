export interface SSEEvent {
  event: string;
  data: any; // eslint-disable-line @typescript-eslint/no-explicit-any
}

export function parseSSE(buffer: string): { events: SSEEvent[]; rest: string } {
  const events: SSEEvent[] = [];
  let rest = buffer;
  for (;;) {
    const i = rest.indexOf("\n\n");
    if (i < 0) break;
    const block = rest.slice(0, i);
    rest = rest.slice(i + 2);
    let event = "message";
    const data: string[] = [];
    for (const line of block.split("\n")) {
      if (line.startsWith("event:")) event = line.slice(6).trim();
      else if (line.startsWith("data:")) data.push(line.slice(5).trimStart());
    }
    if (data.length) events.push({ event, data: JSON.parse(data.join("\n")) });
  }
  return { events, rest };
}

export class StreamError extends Error {
  constructor(
    message: string,
    readonly status: number,
  ) {
    super(message);
  }
}

export async function streamSSE(url: string, body: unknown, signal: AbortSignal, onEvent: (e: SSEEvent) => void): Promise<void> {
  const res = await fetch(url, {
    method: "POST",
    headers: { "Content-Type": "application/json", Accept: "text/event-stream" },
    body: body === undefined ? undefined : JSON.stringify(body),
    signal,
  });
  if (!res.ok || !res.body) {
    let detail = `The request failed (${res.status}).`;
    try {
      const j = await res.json();
      if (typeof j.detail === "string") detail = j.detail;
    } catch {
      /* body was not JSON */
    }
    throw new StreamError(detail, res.status);
  }
  const reader = res.body.getReader();
  const dec = new TextDecoder();
  let buf = "";
  for (;;) {
    const { done, value } = await reader.read();
    if (done) break;
    buf += dec.decode(value, { stream: true });
    const { events, rest } = parseSSE(buf);
    buf = rest;
    events.forEach(onEvent);
  }
}

/** Collects tokens and hands them over once per animation frame, so a fast stream costs one render per frame. */
export function createBatcher(flush: (text: string) => void) {
  let pending = "";
  let scheduled = false;
  const schedule: (cb: () => void) => void = typeof requestAnimationFrame === "function" ? (cb) => requestAnimationFrame(() => cb()) : (cb) => setTimeout(cb, 16);
  const run = () => {
    scheduled = false;
    if (pending) {
      const t = pending;
      pending = "";
      flush(t);
    }
  };
  return {
    push(t: string) {
      pending += t;
      if (!scheduled) {
        scheduled = true;
        schedule(run);
      }
    },
    flushNow() {
      run();
    },
  };
}
