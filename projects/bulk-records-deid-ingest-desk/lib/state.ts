import { Platform, expectedStored } from "./pipeline";

const expectedCache = new Map<number, ReturnType<typeof expectedStored>>();
const expectedFor = (n: number) => {
  if (!expectedCache.has(n)) expectedCache.set(n, expectedStored(n));
  return expectedCache.get(n)!;
};

const g = globalThis as unknown as { __platform?: Platform };
export const platform = (): Platform => (g.__platform ??= new Platform());

export function snapshot(p: Platform) {
  const run = p.run;
  if (!run) return { run: null, audit: { ...p.audit.verify(), entries: p.audit.entries.length } };
  const stored = run.clean.size;
  const done = run.status === "complete" || run.status === "blocked";
  const expected = done ? expectedFor(run.totalRows) : null;
  return {
    run: {
      id: run.id, status: run.status, totalRows: run.totalRows, chunks: run.chunks, committedChunks: run.committed.length,
      stored, quarantined: run.quarantine.length, quarantineSample: run.quarantine.slice(0, 5),
      duplicates: run.committed.reduce((a, c) => a + c.duplicates, 0),
      hits: run.hits, leaks: run.leaks, leakedRows: run.leakedRows, disabled: run.disabled,
      attempts: run.attempts, released: run.released,
      chunkManifest: run.committed.slice(0, 6), manifestRows: run.committed.length,
      matchesIndependentCount: expected ? expected.stored === stored && expected.quarantined === run.quarantine.length : null,
    },
    audit: { ...p.audit.verify(), entries: p.audit.entries.length },
  };
}
