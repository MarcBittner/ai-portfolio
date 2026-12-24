import { existsSync } from "node:fs";
import { dirname, join } from "node:path";
import { fileURLToPath } from "node:url";

/** The project folder, from the sources and from dist alike. */
function root(): string {
  let at = dirname(fileURLToPath(import.meta.url));
  while (!existsSync(join(at, "schema", "exchange.schema.json"))) {
    const up = dirname(at);
    if (up === at) throw new Error("schema/exchange.schema.json not found");
    at = up;
  }
  return at;
}
export const ROOT = root();
