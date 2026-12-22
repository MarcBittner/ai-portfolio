import type { IncomingMessage, ServerResponse } from "node:http";
import type { Change, FlagStore } from "./flags";

export const MAX_STREAMS = 200;

export function createStream(store: () => FlagStore, heartbeatMs = 15000) {
  let open = 0;
  return function handle(req: IncomingMessage, res: ServerResponse): void {
    if (open >= MAX_STREAMS) {
      res.writeHead(503, { "retry-after": "5" }).end();
      return;
    }
    open++;
    const s = store();
    res.writeHead(200, {
      "content-type": "text/event-stream",
      "cache-control": "no-cache, no-transform",
      "x-accel-buffering": "no",
    });
    const send = (event: string, version: number, data: unknown) =>
      res.write(`id: ${s.epoch}:${version}\nevent: ${event}\ndata: ${JSON.stringify(data)}\n\n`);
    res.write("retry: 1000\n\n");
    const missed = s.since(req.headers["last-event-id"] as string | undefined);
    if (missed) for (const c of missed) send("change", c.version, { ...c, replay: true });
    else send("snapshot", s.version, { version: s.version, flags: s.list() });
    const unsubscribe = s.subscribe((c: Change) => send("change", c.version, { ...c, replay: false }));
    const beat = setInterval(() => res.write(": ping\n\n"), heartbeatMs);
    res.on("close", () => {
      open--;
      clearInterval(beat);
      unsubscribe();
    });
  };
}
