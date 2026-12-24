import { readdirSync, readFileSync } from "node:fs";
import { join, relative } from "node:path";
import { fileURLToPath } from "node:url";

export const phpRoot = fileURLToPath(new URL("../../php", import.meta.url));

/** The PHP the browser needs: the harness and the GraphQL library, by path. */
export function phpFiles() {
  const files = {};
  for (const dir of ["src", "vendor/webonyx/graphql-php/src"]) {
    for (const entry of readdirSync(join(phpRoot, dir), { recursive: true, withFileTypes: true })) {
      if (!entry.isFile()) continue;
      const path = join(entry.parentPath, entry.name);
      files[relative(phpRoot, path)] = readFileSync(path, "utf8");
    }
  }
  return files;
}
