import { readFileSync } from "node:fs";
import { join } from "node:path";
import type { Lesson } from "../proof/types.ts";
import { ROOT } from "./db.ts";

export type Child = { child: number; id: string; core: string; grade: number; skill: string; theme: string; tz: string; start: string };
export type Texts = Record<string, string>;

const cache = new Map<string, unknown>();
function file<T>(path: string): T {
  if (!cache.has(path)) cache.set(path, JSON.parse(readFileSync(join(ROOT, path), "utf8")));
  return structuredClone(cache.get(path)) as T;
}
const safe = (id: string) => { if (!/^[a-z0-9-]+$/.test(id)) throw new Error("unknown id"); return id; };

export const children = () => file<Child[]>("data/children.json");
export const reserveLesson = (core: string) => file<Lesson>(`reserve/${safe(core)}.json`);
export const storedCore = (core: string) => file<Lesson>(`data/writer/cores/${safe(core)}.json`);
export const storedTheme = (id: string) => file<{ theme: string; lines: Texts }>(`data/writer/themes/${safe(id)}.json`);
export const storedRepair = (subject: string, tryNo: number): Texts => file<Record<string, Texts[]>>("data/writer/repairs.json")[subject]?.[tryNo - 1] ?? {};
