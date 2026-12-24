import { PGlite } from "@electric-sql/pglite";
import { extensions } from "../src/extensions.ts";
import { defaults } from "../src/core/job.ts";
import { review } from "../src/core/review.ts";
import type { Files, Options, Result } from "../src/core/types.ts";
import { readApp } from "../src/node-files.ts";

export const sample = () => readApp("sample/grooming-app");
export const fixedSample = () => readApp("sample/grooming-app", "sample/grooming-app-fixed");
export const hangingSample = () => readApp("sample/hanging-schema");

export async function check(files: Files, options: Partial<Options> = {}): Promise<Result> {
  const db = await PGlite.create({ extensions });
  try {
    return await review({ app: "test", files, options: { ...defaults(), ...options } }, db);
  } finally {
    await db.close();
  }
}

export const cell = (result: Result, name: string, key: string) => {
  const found = result.objects.find((object) => object.name === name)?.cells[key];
  if (!found) throw new Error(`no cell ${name} ${key}`);
  return found;
};
export const state = (result: Result, name: string, key: string) => cell(result, name, key).state;
