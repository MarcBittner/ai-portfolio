export interface Ctx {
  method: string;
  path: string;
  headers: Record<string, string | undefined>;
  tenant?: string;
  keyId?: string;
  plan?: string;
  policy?: import("./auth.ts").Statement[];
  trace: { step: string; outcome: string; ms: number }[];
  res?: { status: number; body: unknown; headers: Record<string, string> };
}

export type Middleware = { name: string; run: (ctx: Ctx, next: () => Promise<void>) => Promise<string | void> };

/** Runs middlewares in order; each step records its own outcome and its own time (downstream excluded). */
export function compose(chain: Middleware[]): (ctx: Ctx) => Promise<void> {
  return async (ctx) => {
    const run = async (i: number): Promise<void> => {
      const m = chain[i];
      if (!m) return;
      let called = false;
      let downstream = 0;
      const t0 = performance.now();
      const out = await m.run(ctx, async () => {
        called = true;
        const d0 = performance.now();
        await run(i + 1);
        downstream = performance.now() - d0;
      });
      const ms = Math.round((performance.now() - t0 - downstream) * 100) / 100;
      ctx.trace.push({ step: m.name, outcome: out ?? (called ? "passed" : "stopped"), ms });
    };
    await run(0);
    ctx.trace.reverse();
  };
}

export function reply(ctx: Ctx, status: number, body: unknown, headers: Record<string, string> = {}) {
  ctx.res = { status, body, headers: { ...(ctx.res?.headers ?? {}), ...headers } };
}
