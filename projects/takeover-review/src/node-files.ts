import fs from "node:fs";
import path from "node:path";
import type { Files } from "./core/types.ts";
import { isRelevant } from "./core/load.ts";

export function readApp(...folders: string[]): Files {
  const files: Files = {};
  for (const folder of folders) {
    const walk = (dir: string): void => {
      for (const entry of fs.readdirSync(dir, { withFileTypes: true })) {
        const full = path.join(dir, entry.name);
        const name = path.relative(folder, full).split(path.sep).join("/");
        if (entry.isDirectory()) { if (isRelevant(`${name}/x.ts`)) walk(full); }
        else if (entry.isFile() && isRelevant(name)) files[name] = fs.readFileSync(full, "utf8");
      }
    };
    walk(folder);
  }
  return files;
}
