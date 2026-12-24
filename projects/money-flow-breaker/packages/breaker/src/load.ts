import { resolve } from 'node:path';
import { pathToFileURL } from 'node:url';
import { tsImport } from 'tsx/esm/api';
import { z } from 'zod';
import type { Flow } from './types.js';

const FlowShape = z.object({ name: z.string(), open: z.custom<Flow['open']>((f) => typeof f === 'function') });

export async function loadFlow(file: string): Promise<Flow> {
  const module = (await tsImport(pathToFileURL(resolve(file)).href, import.meta.url)) as { default?: unknown };
  // In a CommonJS package the default export arrives one level deeper.
  const flow = [module.default, (module.default as { default?: unknown } | undefined)?.default].find((f) => FlowShape.safeParse(f).success);
  if (!flow) throw new Error(`${file} has no default export made with defineFlow().`);
  return flow as Flow;
}
