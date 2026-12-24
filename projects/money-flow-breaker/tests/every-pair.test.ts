import { execFile } from 'node:child_process';
import { availableParallelism } from 'node:os';
import type { Exploration } from 'money-flow-breaker';
import { expect, test } from 'vitest';

const PARTS = Math.min(4, availableParallelism());

const part = (i: number) =>
  new Promise<{ code: number; result: Exploration }>((resolve, reject) => {
    execFile('npx', ['breaker', 'packages/flows/src/gift.safe.ts', '--pairs', '--part', `${i}/${PARTS}`, '--json'], { maxBuffer: 2 ** 26 }, (error, stdout, stderr) => {
      if (!stdout) return reject(new Error(stderr));
      resolve({ code: typeof error?.code === 'number' ? error.code : 0, result: JSON.parse(stdout) as Exploration });
    });
  });

test('safe version: every break and every pair of breaks keeps every rule', { timeout: 780_000 }, async () => {
  const parts = await Promise.all(Array.from({ length: PARTS }, (_, i) => part(i + 1)));
  const pairs = parts.reduce((n, p) => n + p.result.pairs!.cases, 0);
  const seconds = Math.max(...parts.map((p) => p.result.ms)) / 1000;
  console.log(`${parts[0]!.result.cases.length} single breaks and ${pairs} pairs in ${seconds.toFixed(0)} s`);
  expect(parts.flatMap((p) => p.result.smallest)).toEqual([]);
  expect(parts.map((p) => p.code)).toEqual(parts.map(() => 0));
  expect(pairs).toBeGreaterThan(1000);
});
