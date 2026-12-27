import { afterEach, expect, test, vi } from "vitest";
import { Pool } from "./pool";
import type { Ask } from "./worker";

afterEach(() => { vi.useRealTimers(); vi.unstubAllGlobals(); });

test("a calculation without an end is stopped with a sentence, and the next one runs", async () => {
  vi.useFakeTimers();
  let made = 0, ended = 0;
  vi.stubGlobal("Worker", class {
    onmessage?: (e: unknown) => void;
    private slow = made++ === 0;
    postMessage() { if (!this.slow) setTimeout(() => this.onmessage?.({ data: { reply: "done" } }), 10); }
    terminate() { ended++; }
  });
  const pool = new Pool(1), ask = { kind: "cell" } as Extract<Ask, { kind: "cell" }>;
  const first = expect(pool.run(ask)).rejects.toThrow("takes too long");
  const second = expect(pool.run(ask)).resolves.toBe("done");
  await vi.advanceTimersByTimeAsync(91_000);
  await first;
  await second;
  expect([made, ended]).toEqual([2, 1]);
});
